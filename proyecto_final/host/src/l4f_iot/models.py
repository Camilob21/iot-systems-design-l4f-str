"""Validation for CBOR responses at the firmware boundary."""

from io import BytesIO

import cbor2

UINT32_MAX = 2**32 - 1
THREAD_ROLES = ("disabled", "detached", "child", "router", "leader")
SENSOR_STATES = ("warming_up", "ok", "open_thermocouple", "spi_error", "stale", "not_configured")


def _decode_map(payload: bytes) -> dict:
    stream = BytesIO(payload)
    try:
        decoded = cbor2.load(stream)
    except (cbor2.CBORDecodeError, ValueError) as exc:
        raise ValueError("CBOR inválido") from exc
    if not isinstance(decoded, dict) or stream.read(1):
        raise ValueError("Se esperaba un único mapa CBOR")
    return decoded


def _int_field(fields: dict, name: str, minimum: int, maximum: int) -> int:
    value = fields.get(name)
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError(f"Campo inválido: {name}")
    return value


def decode_temperature(payload: bytes) -> dict:
    fields = _decode_map(payload)
    temperature = fields.get("t")
    if type(temperature) not in (int, float) or not 0 <= temperature <= 1023.75:
        raise ValueError("Temperatura fuera del contrato MAX6675")
    _int_field(fields, "seq", 0, UINT32_MAX)
    if "bid" in fields:
        _int_field(fields, "bid", 0, 65535)
    return fields


def decode_led(payload: bytes) -> int:
    fields = _decode_map(payload)
    return _int_field(fields, "v", 0, 1)


def decode_health(payload: bytes, node_id: str) -> dict:
    fields = _decode_map(payload)
    if node_id not in ("s", "c"):
        raise ValueError("Nodo fuera del contrato")
    _int_field(fields, "batt", 0, UINT32_MAX)
    _int_field(fields, "batt_sim", 1, 1)
    rssi = _int_field(fields, "rssi", -128, 127)
    valid = _int_field(fields, "rssi_valid", 0, 1)
    if bool(valid) != (rssi != -127):
        raise ValueError("RSSI inconsistente con rssi_valid")
    _int_field(fields, "up", 0, UINT32_MAX)
    if fields.get("role") not in THREAD_ROLES:
        raise ValueError("Rol Thread inválido")
    states = SENSOR_STATES if node_id == "s" else ("not_present",)
    if fields.get("sensor") not in states:
        raise ValueError("Estado del sensor inválido para el rol")
    if node_id == "s":
        _int_field(fields, "read_fail", 0, UINT32_MAX)
    elif "read_fail" in fields:
        raise ValueError("C no reporta fallos de un sensor")
    version = fields.get("ver")
    if not isinstance(version, str) or not version:
        raise ValueError("Falta versión del nodo")
    return fields
