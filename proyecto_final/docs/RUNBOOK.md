# Runbook · SoilSense L4F

## Retomar la integración

1. Conecta BR a un puerto directo del Mac y C, S y RCP al hub, como en el montaje verificado. Alimenta el RCP primero y confirma Spinel con `ot rcp version` desde la consola del BR. [Montaje e inventario](HARDWARE.md)
2. Si el BR se apagó o reinició, recupera la red `SoilSense-L4F` desde el respaldo privado del BR y arranca Thread manualmente. Comprueba el mismo `Partition ID` en BR, C y S. Usa el [procedimiento de incorporación](#incorporación-privada-a-thread) si un nodo quedó fuera de la malla.
3. Conecta el Mac y el BR al mismo hotspot o router. Comprueba las OMR de S y C y actualiza `config/nodes.local.yaml` si cambiaron. Los puertos USB también se cotejan antes de usar `config/ports.local.yaml`.
4. Abre Docker Desktop y, desde la Terminal del Mac, recupera el stack con los volúmenes locales.

```bash
cd /Users/nicocasper/iot-systems-design-l4f/proyecto_final
docker compose --env-file .env -f infra/compose.yaml up -d --wait
docker compose --env-file .env -f infra/compose.yaml ps
```

5. Ejecuta las comprobaciones CoAP y levanta el bridge desde [Camino real y Telegram](#camino-real-y-telegram). En Grafana, abre **SoilSense · Flota**, selecciona la fuente `real` y confirma una muestra reciente de S y el estado en línea de ambos nodos.
6. En otra terminal desde `proyecto_final`, inicia `.venv/bin/l4f-iot bot`. Si sigue abierto el proceso anterior, detenlo con Ctrl+C en su terminal antes de volver a ejecutarlo. Usa el chat privado para `/temperatura` y `/estado` y registra la hora de envío y respuesta. La respuesta directa de temperatura tiene el formato `S · … °C · recibido …`.

## Host Python

El host se verificó con Python 3.12.12 y las dependencias registradas en [requirements.lock](../host/requirements.lock). Ejecuta los comandos en la Terminal del Mac con acceso a PyPI para recrear el entorno.

```bash
cd /Users/nicocasper/iot-systems-design-l4f/proyecto_final
test -x .venv/bin/python || python3.12 -m venv .venv
.venv/bin/python --version
.venv/bin/python -m pip install -c host/requirements.lock -e './host[dev]'
.venv/bin/python -m pip check
PATH="$PWD/.venv/bin:$PATH" make test
.venv/bin/ruff check --no-cache --select E4,E7,E9,F host/src tests
make validate
```

## Docker y ensayo simulado

Nicolás verificó Docker Desktop 4.101.0, Engine 29.10.1 y Compose v5.8.1 en el Mac. `docker version` reportó servidor `linux/arm64`. Los cuatro servicios y el recorrido simulado se verificaron en el Mac. El stack deriva del Lab 7, con puertos enlazados a `127.0.0.1` y volúmenes persistentes. [Instalación de Docker Desktop en Mac](https://docs.docker.com/desktop/setup/install/mac-install/)

Si aún no existe `.env`, créalo localmente con `cp -n .env.example .env`. Define `INFLUX_ADMIN_PASSWORD`, `INFLUX_TOKEN` y `GRAFANA_ADMIN_PASSWORD` con tus valores. El stack de laboratorio usa el mismo token local de inicialización para Telegraf y Grafana. Mosquitto admite acceso anónimo en el loopback del host y en la red privada de Compose. Mantén `MQTT_USERNAME` y `MQTT_PASSWORD` vacíos con esta configuración.

```bash
docker version
docker compose version
docker compose --env-file .env -f infra/compose.yaml config --quiet
docker compose --env-file .env -f infra/compose.yaml pull
docker compose --env-file .env -f infra/compose.yaml up -d --wait
docker compose --env-file .env -f infra/compose.yaml ps
docker compose --env-file .env -f infra/compose.yaml images
.venv/bin/l4f-iot simulate --scenario normal
```

Desde otra terminal en la misma carpeta:

```bash
docker compose --env-file .env -f infra/compose.yaml exec -T mosquitto \
  mosquitto_sub -h 127.0.0.1 -t 'soilsense-sim/#' -C 5 -W 15 -v
docker compose --env-file .env -f infra/compose.yaml logs --tail 50 telegraf
```

Abre Grafana en `http://127.0.0.1:3000` con la cuenta local. En **SoilSense · Flota**, selecciona `simulated`. Comprueba que llegan temperatura de S y salud y estado de S y C. En Explore, ejecuta lo siguiente y verifica los tres nombres de medición:

```flux
from(bucket: v.defaultBucket)
  |> range(start: -5m)
  |> filter(fn: (r) => r.source == "simulated" and r.namespace == "soilsense-sim" and r._field == "schema_version")
  |> group(columns: ["_measurement", "node"])
  |> count()
```

Prueba también `silent`, `invalid`, `battery`, `rssi`, `reboot` y `malformed` con una sola instancia del simulador a la vez. Detén el simulador con Ctrl+C. El panel de fuente `real` usa un espacio MQTT distinto y queda disponible para la integración con las placas.

## Incorporación privada a Thread

Con las cuatro placas conectadas, cierra los monitores seriales del BR, C y S. Ejecuta desde `proyecto_final` en la Terminal del Mac:

```bash
/Users/nicocasper/IoT_Development_Systems/.venv/bin/python -B scripts/join_thread.py
```

El programa usa el dataset activo del BR `SoilSense-L4F`. Guarda copias locales privadas de los tres datasets antes de configurar C y S, en `.host-data/thread/`. Mantiene abiertas las tres consolas durante la puesta en marcha. Comprueba los tres roles, el mismo `Partition ID` y un ping de C a S. La salida muestra solo los resultados de la prueba y la ML-EID de S.

Reabrir la consola USB puede reiniciar el BR. Sus ajustes Thread se guardan en RAM. Si pierde el dataset activo, restaura el respaldo privado del BR en una consola local con `ot dataset set active <HEX_BR_PRIVADO>`, seguido de `ot ifconfig up` y `ot thread start`. Mantén el dataset fuera de los logs y las capturas. El script necesita que el BR ya tenga el dataset de `SoilSense-L4F`.

## Camino real y Telegram

Tras verificar Spinel, partición única y ruta IPv6 desde el Mac, crea `config/nodes.local.yaml` desde `config/nodes.example.yaml` y completa las OMR actuales de ambos nodos. Usa el puerto de C que coincida con su perfil. Antes de iniciar el bridge, comprueba CoAP por separado:

```bash
.venv/bin/l4f-iot coap get --node s --path /env/temp --count 10
.venv/bin/l4f-iot coap get --node s --path /sys/health
.venv/bin/l4f-iot coap get --node c --path /sys/health
.venv/bin/l4f-iot bridge
```

Crea el bot con BotFather, fija el token en `.env` e inicia el chat privado con `/start`. Para obtener el ID localmente cuando corresponda, con el bot detenido, ejecuta el siguiente comando en tu Mac. Lee las actualizaciones del chat y muestra los ID privados en tu terminal.

```bash
.venv/bin/python - <<'PY'
import asyncio
from dotenv import dotenv_values
from telegram import Bot

async def main():
    token = dotenv_values(".env").get("TELEGRAM_BOT_TOKEN")
    if not token:
        raise SystemExit("Completa TELEGRAM_BOT_TOKEN en el .env local")
    async with Bot(token) as bot:
        updates = await bot.get_updates(allowed_updates=["message"])
        for chat_id in sorted({u.effective_chat.id for u in updates
                               if u.effective_chat and u.effective_chat.type == "private"}):
            print(chat_id)

asyncio.run(main())
PY
```

Coloca en `TELEGRAM_ALLOWED_CHAT_IDS` los ID privados autorizados, separados por comas. La lista de usuarios es opcional. Activa `TELEGRAM_ENABLED=true` y ejecuta `.venv/bin/l4f-iot bot` en otra terminal. Usa una instancia del bot por token. Las alertas térmicas reales ya se observaron. La verificación de consultas con telemetría real sigue pendiente. [Pruebas](PRUEBAS.md) Telegram usa HTTPS y CoAP se mantiene dentro de la red de laboratorio. [API de Telegram para long polling](https://docs.python-telegram-bot.org/en/stable/telegram.ext.application.html)

## Firmware

La hoja de build reúne los boards, perfiles, overlays y resultados verificados de los cuatro firmwares. Para volver a grabar, coteja el rol y el puerto físico de la placa conectada. [Hoja de build](BUILD_PENDIENTE.md) · [Hardware](HARDWARE.md) · [Pruebas](PRUEBAS.md)
