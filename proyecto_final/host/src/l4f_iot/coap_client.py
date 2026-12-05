"""CoAP GET and diagnostics shared by the bridge and CLI."""

import asyncio
from dataclasses import dataclass
from time import perf_counter

import aiocoap
import aiocoap.error
from aiocoap.numbers.contentformat import ContentFormat

from .models import decode_health, decode_led, decode_temperature

CBOR = ContentFormat.CBOR


class CoapFailure(Exception):
    def __init__(self, message, *, code=None):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class Reading:
    fields: dict
    max_age: int | None
    rtt_ms: float


class CoapClient:
    def __init__(self, context, timeout=4):
        self.context = context
        self.timeout = timeout

    async def get(self, node, resource):
        if resource not in node["resources"]:
            raise ValueError("El nodo no ofrece ese recurso")
        uri = f'coap://[{node["host"]}]:{node["port"]}/{resource}'
        query = aiocoap.Message(code=aiocoap.GET, uri=uri, accept=CBOR)
        started = perf_counter()
        try:
            response = await asyncio.wait_for(self.context.request(query).response, self.timeout)
        except (TimeoutError, aiocoap.error.Error, OSError) as exc:
            raise CoapFailure(f"Sin respuesta CoAP ({type(exc).__name__})") from exc
        if response.code != aiocoap.CONTENT:
            raise CoapFailure(f"Respuesta CoAP {response.code}", code=response.code)
        if response.opt.content_format != CBOR:
            raise CoapFailure("Se esperaba un mapa CBOR con Content-Format 60")
        try:
            if resource == "env/temp":
                fields = decode_temperature(response.payload)
            elif resource == "sys/health":
                fields = decode_health(response.payload, node["id"])
            else:
                fields = {"v": decode_led(response.payload)}
        except ValueError as exc:
            raise CoapFailure(str(exc)) from exc
        return Reading(fields, response.opt.max_age, (perf_counter() - started) * 1000)
