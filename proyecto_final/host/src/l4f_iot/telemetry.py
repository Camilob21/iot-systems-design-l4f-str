"""Shared MQTT topics and JSON envelope."""

import json
from datetime import UTC, datetime
from math import isfinite

NODES = ("s", "c")
REAL = "soilsense"
SIMULATED = "soilsense-sim"
BRIDGE_TOPIC = f"{REAL}/service/bridge"


def stamp(now=None):
    return (now or datetime.now(UTC)).isoformat(timespec="microseconds").replace("+00:00", "Z")


def envelope(fields, source, now=None):
    return dict(fields, source=source, received_at=stamp(now), schema_version=1)


def encode(fields):
    return json.dumps(fields, allow_nan=False, separators=(",", ":")).encode()


def decode(payload):
    def reject(value):
        raise ValueError(f"Constante JSON inválida: {value}")

    message = json.loads(payload, parse_constant=reject)
    if not isinstance(message, dict) or any(
        type(value) not in (str, int, float)
        or (type(value) is float and not isfinite(value))
        for value in message.values()
    ):
        raise ValueError("Se esperaba un objeto JSON plano con números finitos")
    return message
