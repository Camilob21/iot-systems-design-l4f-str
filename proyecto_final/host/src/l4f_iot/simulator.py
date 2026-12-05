"""Synthetic traffic on its own MQTT namespace."""

import asyncio
from time import monotonic

from .mqtt import Mqtt
from .telemetry import NODES, SIMULATED, envelope, stamp

SCENARIOS = ("normal", "silent", "invalid", "battery", "rssi", "reboot", "malformed")


def frames(scenario, cycle, elapsed):
    def frame(node, resource, fields):
        return f"{SIMULATED}/{node}/{resource}", envelope(fields, "simulated"), resource == "status"

    invalid = scenario == "invalid"
    for node in NODES:
        silent = node == "c" and scenario == "silent"
        sensor = "not_present" if node == "c" else ("open_thermocouple" if invalid else "ok")
        status = {"node_state": "offline" if silent else "online", "sensor": sensor}
        if node == "s":
            status["sensor_valid"] = int(not invalid)
        if not silent:
            health = {
                "batt": 2950 if scenario == "battery" else 3300, "batt_sim": 1,
                "rssi": -127 if scenario == "rssi" else -60,
                "rssi_valid": int(scenario != "rssi"), "up": int(elapsed),
                "role": "router", "sensor": sensor, "ver": "simulated",
            }
            if node == "s":
                health["read_fail"] = 3 if invalid else 0
                if scenario == "reboot":
                    health["up"] = int(elapsed) % 15
            yield frame(node, "health", health)
            status.update(health_age_s=0, last_health_at=stamp())
        yield frame(node, "status", status)
    if not invalid:
        wave = (24.25, 30.75, 31.0, 30.5, 27.75)
        yield frame("s", "env", {
            "t": wave[cycle % len(wave)], "sample_seq": cycle, "sample_age_s": 0,
        })


async def simulate(scenario, interval):
    with Mqtt() as mqtt:
        for _ in range(100):
            if mqtt.connected.is_set():
                break
            await asyncio.sleep(0.1)
        else:
            raise ValueError("Simulador sin conexión a MQTT")
        started = monotonic()
        cycle = 0
        while True:
            if scenario == "malformed":
                mqtt.publish_raw(f"{SIMULATED}/s/env", b'{"source":"simulated","t":')
            else:
                for topic, fields, retain in frames(scenario, cycle, monotonic() - started):
                    mqtt.publish(topic, fields, retain=retain)
            cycle += 1
            await asyncio.sleep(interval)
