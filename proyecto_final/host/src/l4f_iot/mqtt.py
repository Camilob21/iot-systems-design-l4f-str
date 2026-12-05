"""MQTT transport with bounded outgoing messages and VERSION2 callbacks."""

import asyncio
import logging
from os import environ
from queue import Empty, Full, Queue
from threading import Event

from .telemetry import encode

LOG = logging.getLogger(__name__)


class Mqtt:
    def __init__(self, *, topics=(), on_message=None, on_connection=None, will=None):
        from paho.mqtt import client

        self.client = client.Client(client.CallbackAPIVersion.VERSION2)
        self.connected = Event()
        self.dropped = 0
        self.client.max_queued_messages_set(32)
        self.client.max_inflight_messages_set(8)
        self.client.reconnect_delay_set(min_delay=1, max_delay=30)
        self.host = environ.get("MQTT_HOST", "127.0.0.1")
        self.port = int(environ.get("MQTT_PORT", "1883"))
        if environ.get("MQTT_USERNAME"):
            self.client.username_pw_set(environ["MQTT_USERNAME"], environ.get("MQTT_PASSWORD"))
        if will:
            self.client.will_set(will[0], encode(will[1]), qos=1, retain=True)
        loop = asyncio.get_running_loop()
        self.inbox = Queue(maxsize=64)
        self.client.on_connect_fail = lambda _client, _data: LOG.info("MQTT aún no disponible")

        def connect(mqtt, _data, _flags, reason, _properties):
            if reason.is_failure:
                LOG.warning("MQTT rechazó la conexión (%s)", reason)
                return
            for topic in topics:
                mqtt.subscribe(topic, qos=1)
            self.connected.set()
            if on_connection:
                loop.call_soon_threadsafe(on_connection, True)

        def disconnect(_mqtt, _data, _flags, _reason, _properties):
            self.connected.clear()
            if on_connection:
                loop.call_soon_threadsafe(on_connection, False)

        def message(_mqtt, _data, packet):
            if len(packet.payload) <= 4096:
                self._offer((packet.topic, packet.payload, packet.retain))

        self.client.on_connect = connect
        self.client.on_disconnect = disconnect
        if on_message:
            self.client.on_message = message
        self.on_message = on_message

    def _offer(self, message):
        try:
            self.inbox.put_nowait(message)
        except Full:
            LOG.warning("Cola MQTT de entrada llena, se descartó un mensaje")

    async def _dispatch(self):
        while True:
            for _ in range(64):
                try:
                    packet = self.inbox.get_nowait()
                except Empty:
                    break
                self.on_message(*packet)
            await asyncio.sleep(0.1)

    def __enter__(self):
        self.client.connect_async(self.host, self.port, keepalive=15)
        self.client.loop_start()
        self.dispatch_task = asyncio.create_task(self._dispatch()) if self.on_message else None
        return self

    def __exit__(self, *_exc):
        if self.dispatch_task:
            self.dispatch_task.cancel()
        self.client.disconnect()
        self.client.loop_stop()

    def publish(self, topic, fields, *, retain=False):
        return self.publish_raw(topic, encode(fields), retain=retain)

    def publish_raw(self, topic, payload, *, retain=False):
        if self.connected.is_set():
            info = self.client.publish(topic, payload, qos=1, retain=retain)
            if info.rc == 0:
                return True
        self.dropped += 1
        return False

    async def publish_shutdown(self, topic, fields):
        if self.connected.is_set():
            info = self.client.publish(topic, encode(fields), qos=1, retain=True)
            if info.rc == 0:
                try:
                    await asyncio.to_thread(info.wait_for_publish, 1)
                except RuntimeError:
                    LOG.info("MQTT se desconectó durante el cierre")
