"""Private Telegram commands and alert delivery, with an injectable transport."""

import asyncio
import logging
from datetime import timedelta
from os import environ
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .event_engine import EventEngine
from .mqtt import Mqtt
from .telemetry import BRIDGE_TOPIC, NODES, REAL, decode

LOG = logging.getLogger(__name__)
COMMANDS = ("start", "ayuda", "estado", "temperatura")
TOPICS = (BRIDGE_TOPIC, f"{REAL}/+/status", f"{REAL}/s/env", f"{REAL}/s/health")
HELP = "SoilSense · /temperatura muestra la última lectura. /estado muestra el bridge y los nodos S y C."


class RetryDelivery(Exception):
    def __init__(self, delay):
        self.delay = delay


class BotService:
    def __init__(self, engine, send, chats, users=(), timezone="America/Bogota"):
        self.engine = engine
        self.send = send
        self.chats = frozenset(chats)
        self.users = frozenset(users)
        self.timezone = ZoneInfo(timezone)
        self.pending = asyncio.Queue(maxsize=16)

    def mqtt_packet(self, topic, payload, retained):
        try:
            fields = decode(payload)
        except (ValueError, OverflowError):
            LOG.info("Mensaje MQTT inválido descartado")
            return
        for event in self.engine.ingest(topic, fields, retained):
            LOG.info("evento=%s nodo=%s", event.kind, event.node)
            if self.pending.full():
                self.pending.get_nowait()
                LOG.warning("Cola Telegram llena, se descartó la alerta más antigua")
            self.pending.put_nowait(event)

    def _local_time(self, date):
        return date.astimezone(self.timezone).strftime("%d/%m %H:%M:%S %Z")

    async def command(self, command, chat_id, user_id, *, private, sleep=asyncio.sleep):
        if not private or chat_id not in self.chats or (self.users and user_id not in self.users):
            return
        if command not in COMMANDS:
            return

        started = self.engine.clock()
        sent = await self._send_with_retry(
            chat_id, lambda: self._answer(command),
            lambda: 15 - (self.engine.clock() - started), sleep=sleep,
        )
        if sent:
            LOG.info("Telegram aceptó la respuesta a /%s en %.2f s", command, self.engine.clock() - started)

    def _answer(self, command):
        if command in ("start", "ayuda"):
            answer = HELP
        elif command == "temperatura":
            sample = self.engine.latest_temperature()
            answer = (
                f"S · {sample.temperature:.2f} °C · recibido {self._local_time(sample.at)}"
                if sample else "S · aún sin temperatura válida y reciente."
            )
        else:
            lines = ["Bridge conectado" if self.engine.available() else "Bridge sin telemetría reciente"]
            labels = {"online": "en línea", "offline": "desconectado", "unknown": "desconocido"}
            for node in NODES:
                status = self.engine.node_status(node)
                label = labels[status.state] if status else labels["unknown"]
                if status and status.health_age is not None:
                    seconds = max(0, int((self.engine.wall() - status.at).total_seconds()))
                    label += f" · última salud hace {status.health_age + seconds} s"
                lines.append(f"{node.upper()} · {label}")
            answer = "\n".join(lines)
        return answer

    def _text(self, event):
        at = self._local_time(event.at)
        if event.kind == "temperature_high":
            return f"SoilSense · temperatura alta en S · {event.temperature:.2f} °C · {at}"
        if event.kind == "temperature_clear":
            return f"SoilSense · temperatura normal en S · {event.temperature:.2f} °C · {at}"
        state = "desconectado" if event.kind == "node_offline" else "de nuevo en línea"
        return f"SoilSense · nodo {event.node.upper()} {state} · {at}"

    async def _send_with_retry(self, chat, text, remaining, *, sleep):
        for attempt in range(1, 4):
            seconds = remaining()
            if seconds <= 0:
                break
            try:
                async with asyncio.timeout(seconds):
                    await self.send(chat, text())
            except RetryDelivery as exc:
                error = type(exc.__cause__ or exc).__name__
                delay = max(0.1, exc.delay)
                if attempt == 3 or delay >= remaining():
                    LOG.warning("Telegram: se agotaron los reintentos de envío (%s)", error)
                    break
                LOG.info("Telegram: reintento de envío en %.1f s (%s)", delay, error)
                await sleep(delay)
            except Exception as exc:
                LOG.warning("Telegram: envío fallido (%s)", type(exc).__name__)
                break
            else:
                return True
        return False

    async def deliver(self, event, *, sleep=asyncio.sleep):
        def remaining():
            if not self.engine.available():
                return 0
            return 60 - (self.engine.wall() - event.at).total_seconds()

        for chat in sorted(self.chats):
            if self.users and chat not in self.users:
                continue
            if await self._send_with_retry(chat, lambda: self._text(event), remaining, sleep=sleep):
                LOG.info("Telegram aceptó la alerta %s", event.kind)

    async def notify(self):
        while True:
            await self.deliver(await self.pending.get())


def _ids(name):
    try:
        values = {int(part) for part in environ.get(name, "").replace(",", " ").split()}
    except ValueError as exc:
        raise ValueError(f"{name} debe contener identificadores numéricos de chats privados") from exc
    if any(value <= 0 for value in values):
        raise ValueError(f"{name} solo admite identificadores positivos")
    return values


async def run_bot(settings):
    token = environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if environ.get("TELEGRAM_ENABLED", "false").lower() != "true" or not token:
        LOG.info("Telegram deshabilitado. Completa la configuración local para activarlo.")
        return 0
    chats = _ids("TELEGRAM_ALLOWED_CHAT_IDS")
    users = _ids("TELEGRAM_ALLOWED_USER_IDS")
    if not chats or (users and not chats & users):
        raise ValueError("Configura al menos un chat privado autorizado y un usuario compatible")
    try:
        timezone = environ.get("APP_TIMEZONE", "America/Bogota")
        ZoneInfo(timezone)
    except ZoneInfoNotFoundError as exc:
        raise ValueError("APP_TIMEZONE debe ser una zona IANA válida") from exc

    from telegram.error import BadRequest, NetworkError, RetryAfter
    from telegram.ext import Application, CommandHandler, filters

    for name in ("httpx", "httpcore", "telegram"):
        logging.getLogger(name).setLevel(logging.CRITICAL)

    try:
        app = Application.builder().token(token).build()
    except Exception as exc:
        LOG.error("No se pudo crear Telegram (%s)", type(exc).__name__)
        return 2
    engine = EventEngine(settings)

    async def send(chat, text):
        try:
            await app.bot.send_message(chat_id=chat, text=text)
        except RetryAfter as exc:
            wait = exc.retry_after
            raise RetryDelivery(wait.total_seconds() if isinstance(wait, timedelta) else float(wait)) from exc
        except BadRequest:
            raise
        except NetworkError as exc:
            raise RetryDelivery(3) from exc

    service = BotService(engine, send, chats, users, timezone)

    def handler(command):
        async def reply(update, _context):
            chat, user = update.effective_chat, update.effective_user
            if chat and user:
                await service.command(command, chat.id, user.id, private=chat.type == "private")
        return CommandHandler(command, reply, filters=filters.ChatType.PRIVATE)

    async def on_error(_update, context):
        LOG.warning("Telegram: operación fallida (%s)", type(context.error).__name__)

    app.add_error_handler(on_error)
    for command in COMMANDS:
        app.add_handler(handler(command))

    try:
        async with app:
            with Mqtt(topics=TOPICS, on_message=service.mqtt_packet, on_connection=engine.mqtt_connection):
                await app.start()
                try:
                    await app.updater.start_polling(allowed_updates=["message"], drop_pending_updates=True)
                    await service.notify()
                finally:
                    if app.updater.running:
                        await app.updater.stop()
                    await app.stop()
    except Exception as exc:
        LOG.error("Telegram o MQTT no disponible (%s)", type(exc).__name__)
        return 2
    return 0
