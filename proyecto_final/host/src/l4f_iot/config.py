"""Validation for the user-provided IPv6 nodes file."""

from dataclasses import dataclass
from ipaddress import IPv6Address
from math import isfinite
from pathlib import Path

import yaml

_EXPECTED = {
    "s": ("sensor_server", {"env/temp", "act/valve", "sys/health"}),
    "c": ("mesh_client", {"sys/health"}),
}


def load_nodes(path: Path, *, allow_unassigned: bool = False) -> dict:
    document = yaml.safe_load(path.read_text(encoding="utf-8"))
    nodes = document.get("nodes") if isinstance(document, dict) else None
    if not isinstance(nodes, list):
        raise ValueError("Falta la lista nodes")
    by_id = {}
    for node in nodes:
        if not isinstance(node, dict):
            raise ValueError("Se esperaba un mapa por nodo")
        node_id = node.get("id")
        if not isinstance(node_id, str) or node_id not in _EXPECTED or node_id in by_id:
            raise ValueError("Identificador repetido o desconocido")
        role, expected_resources = _EXPECTED[node_id]
        if node.get("role") != role:
            raise ValueError(f"Rol inválido para {node_id}")
        resources = node.get("resources")
        if (
            not isinstance(resources, list)
            or any(not isinstance(resource, str) for resource in resources)
            or len(resources) != len(expected_resources)
            or set(resources) != expected_resources
        ):
            raise ValueError(f"Recursos inválidos para {node_id}")
        port = node.get("port")
        if type(port) is not int or not 1024 <= port <= 65535:
            raise ValueError(f"Puerto inválido para {node_id}")
        if (node_id == "s" and port != 5683) or (node_id == "c" and port in range(5683, 5685)):
            raise ValueError(f"Puerto incompatible con el rol {node_id}")
        address = node.get("host")
        if address is not None or not allow_unassigned:
            _validate_host(address, node_id)
        by_id[node_id] = node
    if by_id.keys() != _EXPECTED.keys():
        raise ValueError("Se requieren los nodos S y C")
    return by_id


def _validate_host(value: str, node_id: str) -> None:
    if not isinstance(value, str) or "%" in value:
        raise ValueError(f"Falta la OMR actual de {node_id}")
    try:
        address = IPv6Address(value)
    except ValueError as exc:
        raise ValueError(f"Dirección IPv6 inválida para {node_id}") from exc
    if address.is_link_local or address.is_multicast or address.is_unspecified or address.is_loopback:
        raise ValueError(f"Se requiere una OMR enrutable para {node_id}")

@dataclass(frozen=True)
class Settings:
    env_interval: float
    health_interval: float
    stale_after: float
    offline_after: float
    high: float
    clear: float
    consecutive: int


def load_settings(path: Path) -> Settings:
    document = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(document, dict):
        raise ValueError("Se esperaba un mapa de umbrales")
    try:
        poll = document["polling"]
        temperature = document["temperature"]
        health = document["health"]
        if poll["mode"] != "poll":
            raise ValueError("Esta entrega admite modo poll")
        settings = Settings(
            poll["env_s"], poll["health_s"], poll["poll_stale_after_s"],
            health["offline_after_s"], temperature["high_c"], temperature["clear_c"],
            temperature["consecutive_samples"],
        )
    except (KeyError, TypeError) as exc:
        raise ValueError("Falta configuración de intervalos o umbrales") from exc
    numbers = (
        settings.env_interval, settings.health_interval, settings.stale_after,
        settings.offline_after, settings.high, settings.clear,
    )
    if any(type(value) not in (int, float) or not isfinite(value) for value in numbers):
        raise ValueError("Los intervalos y umbrales deben ser números finitos")
    if not 0 < settings.env_interval < settings.stale_after:
        raise ValueError("Intervalo de temperatura incompatible con su frescura")
    if not 0 < settings.health_interval < settings.offline_after:
        raise ValueError("Intervalo de salud incompatible con su vencimiento")
    if not 0 <= settings.clear < settings.high <= 1023.75:
        raise ValueError("Umbrales térmicos inválidos")
    if type(settings.consecutive) is not int or settings.consecutive < 2:
        raise ValueError("Se requieren al menos dos muestras distintas")
    return settings
