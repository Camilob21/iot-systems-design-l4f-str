"""Independent CoAP pollers and MQTT publication for the real Thread network."""

import asyncio
import logging
from dataclasses import dataclass
from time import monotonic

import aiocoap

from .coap_client import CoapClient, CoapFailure
from .models import UINT32_MAX
from .mqtt import Mqtt
from .telemetry import BRIDGE_TOPIC, NODES, REAL, envelope, stamp

LOG = logging.getLogger(__name__)
SAMPLE_WINDOW = 30
WILL = {"source": "real", "schema_version": 1, "service_state": "offline"}


@dataclass
class NodeState:
    health_at: float | None = None
    health_stamp: str | None = None
    uptime: int | None = None
    sensor: str = "unknown"


class PollBridge:
    def __init__(self, publish, settings, clock=monotonic):
        self.publish = publish
        self.settings = settings
        self.clock = clock
        self.started = clock()
        self.nodes = {node: NodeState() for node in NODES}
        self.sample_key = None
        self.sample_expires = self.started

    def temperature(self, reading):
        fields = reading.fields
        remaining = reading.max_age
        if remaining is not None and remaining <= 0:
            self.invalidate_temperature()
            return False
        key = (fields.get("bid"), fields["seq"])
        if self.sample_key is not None and key[0] == self.sample_key[0]:
            delta = (key[1] - self.sample_key[1]) & UINT32_MAX
            if not 0 < delta <= UINT32_MAX // 2:
                return False
        self.sample_key = key
        stale_after = self.settings.stale_after
        self.sample_expires = self.clock() + (
            stale_after if remaining is None else min(remaining, stale_after)
        )
        sample = {"t": float(fields["t"]), "sample_seq": key[1]}
        if key[0] is not None:
            sample["boot_id"] = key[0]
        if remaining is not None:
            sample["sample_age_s"] = max(0, SAMPLE_WINDOW - remaining)
        self.publish(f"{REAL}/s/env", envelope(sample, "real"))
        return True

    def invalidate_temperature(self):
        self.sample_expires = self.clock()

    def health(self, node, fields):
        current = self.nodes[node]
        if node == "s" and current.uptime is not None and fields["up"] < current.uptime:
            self.sample_key = None
            self.invalidate_temperature()
        current.uptime = fields["up"]
        current.sensor = fields["sensor"]
        current.health_at = self.clock()
        current.health_stamp = stamp()
        valid = {
            key: fields[key]
            for key in ("batt", "batt_sim", "rssi", "rssi_valid", "up", "role", "sensor", "ver", "read_fail")
            if key in fields
        }
        self.publish(f"{REAL}/{node}/health", envelope(valid, "real"))

    def status(self, node):
        now = self.clock()
        current = self.nodes[node]
        age = now - (self.started if current.health_at is None else current.health_at)
        state = "offline" if age >= self.settings.offline_after else (
            "unknown" if current.health_at is None else "online"
        )
        sensor = current.sensor
        fields = {"node_state": state}
        if node == "s":
            fresh = now < self.sample_expires
            fields["sensor_valid"] = int(fresh and state != "offline")
            if fresh:
                sensor = "ok"
            elif sensor in ("ok", "unknown") and (self.sample_key is not None or sensor == "ok"):
                sensor = "stale"
        else:
            sensor = "not_present"
        fields["sensor"] = sensor
        if current.health_at is not None:
            fields.update(health_age_s=int(age), last_health_at=current.health_stamp)
        return envelope(fields, "real")

    def publish_status(self):
        self.publish(BRIDGE_TOPIC, envelope({"service_state": "online"}, "real"), retain=True)
        for node in NODES:
            self.publish(f"{REAL}/{node}/status", self.status(node), retain=True)


async def poll_once(client, bridge, node, resource):
    try:
        result = await client.get(node, resource)
    except CoapFailure as exc:
        LOG.info("node=%s resource=%s coap_code=%s", node["id"], resource, exc)
        if resource == "env/temp" and exc.code == aiocoap.SERVICE_UNAVAILABLE:
            bridge.invalidate_temperature()
            bridge.publish(f"{REAL}/s/status", bridge.status("s"), retain=True)
        return False
    if resource == "env/temp":
        bridge.temperature(result)
    else:
        bridge.health(node["id"], result.fields)
    return True


async def _poll(client, bridge, node, resource, interval):
    while True:
        started = monotonic()
        await poll_once(client, bridge, node, resource)
        await asyncio.sleep(max(0, interval - (monotonic() - started)))


async def _status_loop(bridge, mqtt):
    while True:
        bridge.publish_status()
        if mqtt.dropped:
            LOG.info("MQTT descartó %s publicaciones", mqtt.dropped)
            mqtt.dropped = 0
        await asyncio.sleep(5)


async def run_bridge(nodes, settings):
    context = await aiocoap.Context.create_client_context()
    try:
        with Mqtt(will=(BRIDGE_TOPIC, WILL)) as mqtt:
            bridge = PollBridge(mqtt.publish, settings)
            client = CoapClient(context)
            try:
                async with asyncio.TaskGroup() as tasks:
                    tasks.create_task(_poll(client, bridge, nodes["s"], "env/temp", settings.env_interval))
                    for node in nodes.values():
                        tasks.create_task(_poll(client, bridge, node, "sys/health", settings.health_interval))
                    tasks.create_task(_status_loop(bridge, mqtt))
            finally:
                await mqtt.publish_shutdown(BRIDGE_TOPIC, WILL)
    finally:
        await context.shutdown()
