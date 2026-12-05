import asyncio
from collections import deque
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import aiocoap
import cbor2
import pytest

from l4f_iot.bridge import PollBridge, poll_once
from l4f_iot.coap_client import CBOR, CoapClient, CoapFailure, Reading
from l4f_iot.config import load_settings
from l4f_iot.event_engine import EventEngine
from l4f_iot.simulator import SCENARIOS, frames
from l4f_iot.telegram_bot import BotService, RetryDelivery, run_bot
from l4f_iot.telemetry import BRIDGE_TOPIC, decode, encode, envelope

ROOT = Path(__file__).resolve().parents[1]
SETTINGS = load_settings(ROOT / "config/thresholds.example.yaml")
S = {"id": "s", "host": "fd00::10", "port": 5683, "resources": ["env/temp", "sys/health"]}
C = {"id": "c", "host": "fd00::11", "port": 5690, "resources": ["sys/health"]}
HEALTH = {"batt": 3300, "batt_sim": 1, "rssi": -60, "rssi_valid": 1,
          "up": 60, "role": "router", "sensor": "ok", "read_fail": 0, "ver": "fixture"}
C_HEALTH = {**{key: value for key, value in HEALTH.items() if key != "read_fail"},
            "sensor": "not_present"}


class Clock:
    tick = 0

    def monotonic(self):
        return self.tick

    def wall(self):
        return datetime(2026, 12, 4, 18, tzinfo=UTC) + timedelta(seconds=self.tick)


class FakeCoap:
    def __init__(self, *responses):
        self.responses = deque(responses)
        self.requests = []

    def request(self, message):
        self.requests.append(message)
        reply = asyncio.get_running_loop().create_future()
        response = self.responses.popleft()
        if isinstance(response, Exception):
            reply.set_exception(response)
        elif response is not None:
            reply.set_result(response)
        return SimpleNamespace(response=reply)


def coap_reply(fields, age=25):
    return aiocoap.Message(code=aiocoap.CONTENT, content_format=CBOR,
                           payload=cbor2.dumps(fields), max_age=age)


def sample(seq, value=30.5, bid=None, age=25):
    fields = {"t": value, "seq": seq}
    if bid is not None:
        fields["bid"] = bid
    return Reading(fields, age, 1.0)


def test_coap_validates_resources_ports_and_content_format():
    async def exercise():
        context = FakeCoap(coap_reply(C_HEALTH),
                           aiocoap.Message(code=aiocoap.CONTENT, payload=cbor2.dumps({"t": 27, "seq": 1})))
        client = CoapClient(context)
        reading = await client.get(C, "sys/health")
        assert reading.fields["sensor"] == "not_present"
        assert context.requests[0].get_request_uri() == "coap://[fd00::11]:5690/sys/health"
        assert context.requests[0].opt.accept == CBOR
        with pytest.raises(CoapFailure, match="Content-Format"):
            await client.get(S, "env/temp")
        with pytest.raises(ValueError, match="recurso"):
            await client.get(C, "env/temp")
    asyncio.run(exercise())


def test_independent_poll_recovers_after_unavailable_timeout_and_malformed_cbor():
    async def exercise():
        context = FakeCoap(
            coap_reply({"t": 31, "seq": 1}),
            aiocoap.Message(code=aiocoap.SERVICE_UNAVAILABLE),
            coap_reply(HEALTH),
            None,
            aiocoap.Message(code=aiocoap.CONTENT, content_format=CBOR, payload=b"\xff"),
            coap_reply({"t": 32, "seq": 2}),
        )
        messages = []
        bridge = PollBridge(lambda topic, data, **_kw: messages.append((topic, data)), SETTINGS, clock.monotonic)
        client = CoapClient(context, timeout=0.01)
        assert await poll_once(client, bridge, S, "env/temp")
        assert bridge.status("s")["sensor_valid"] == 1
        assert not await poll_once(client, bridge, S, "env/temp")
        assert bridge.status("s")["sensor_valid"] == 0
        assert await poll_once(client, bridge, S, "sys/health")
        assert bridge.status("s")["node_state"] == "online"
        assert not await poll_once(client, bridge, S, "env/temp")
        assert not await poll_once(client, bridge, S, "env/temp")
        assert await poll_once(client, bridge, S, "env/temp")
        assert [data["sample_seq"] for topic, data in messages if topic.endswith("/env")] == [1, 2]
        assert all(data["source"] == "real" for _, data in messages)

    clock = Clock()
    asyncio.run(exercise())


def test_bridge_only_publishes_new_samples_and_honors_age_and_uptime():
    clock = Clock()
    messages = []
    bridge = PollBridge(lambda topic, data: messages.append((topic, data)), SETTINGS, clock.monotonic)
    bridge.health("s", HEALTH)
    assert bridge.temperature(sample(12, age=5))
    assert messages[-1][1]["sample_age_s"] == 25
    clock.tick = 4
    assert not bridge.temperature(sample(12, age=20))
    assert not bridge.temperature(sample(11))
    clock.tick = 5
    assert bridge.status("s")["sensor_valid"] == 0
    bridge.health("s", dict(HEALTH, up=1))
    assert bridge.temperature(sample(1))
    assert bridge.temperature(sample(1, bid=9))
    assert not bridge.temperature(sample(1, bid=9))
    assert bridge.temperature(sample(1, bid=10))
    assert not bridge.temperature(sample(2, bid=10, age=0))
    assert [item[1]["sample_seq"] for item in messages if item[0].endswith("/env")] == [12, 1, 1, 1]
    assert "boot_id" not in messages[1][1]
    assert messages[-1][1]["boot_id"] == 10


def test_bridge_detects_offline_without_equating_invalid_sensor_to_offline():
    clock = Clock()
    bridge = PollBridge(lambda *_args: None, SETTINGS, clock.monotonic)
    assert bridge.status("c")["node_state"] == "unknown"
    clock.tick = 149
    bridge.health("s", dict(HEALTH, sensor="open_thermocouple"))
    assert bridge.status("s")["node_state"] == "online"
    assert bridge.status("s")["sensor_valid"] == 0
    clock.tick = 150
    assert bridge.status("c")["node_state"] == "offline"
    clock.tick = 299
    assert bridge.status("s")["node_state"] == "offline"
    bridge.health("c", C_HEALTH)
    assert bridge.status("c")["node_state"] == "online"
    assert bridge.status("c")["sensor"] == "not_present"


def engine_with_clock():
    clock = Clock()
    engine = EventEngine(SETTINGS, clock=clock.monotonic, wall=clock.wall)
    engine.mqtt_connection(True)
    return engine, clock


def report(engine, clock, topic, retained=False, source="real", **fields):
    return engine.ingest(topic, envelope(fields, source, clock.wall()), retained)


def test_engine_hysteresis_filtering_and_sample_expiry():
    engine, clock = engine_with_clock()
    report(engine, clock, BRIDGE_TOPIC, service_state="online", retained=True)
    assert not engine.available()
    report(engine, clock, BRIDGE_TOPIC, service_state="online")
    topic = "soilsense/s/env"
    assert not report(engine, clock, topic, t=32, sample_seq=1)
    clock.tick = 5
    assert not report(engine, clock, topic, t=32, sample_seq=1)
    assert not report(engine, clock, topic, t=32, sample_seq=2, source="simulated")
    assert not report(engine, clock, topic, t=32, sample_seq=2, retained=True)
    clock.tick = 10
    assert [event.kind for event in report(engine, clock, topic, t=32, sample_seq=2)] == [
        "temperature_high"
    ]
    clock.tick = 11
    assert not report(engine, clock, topic, t=29, sample_seq=3)
    clock.tick = 12
    assert [event.kind for event in report(engine, clock, topic, t=28, sample_seq=4)] == [
        "temperature_clear"
    ]
    clock.tick = 17
    report(engine, clock, BRIDGE_TOPIC, service_state="online")
    assert not report(engine, clock, topic, t=32, sample_seq=5, sample_age_s=29)
    assert engine.latest_temperature().key == (None, 5)
    clock.tick = 18
    assert engine.latest_temperature() is None
    assert not report(engine, clock, topic, t=32, sample_seq=5, sample_age_s=0)
    assert engine.latest_temperature() is None


def test_engine_resets_candidate_on_sensor_invalidation_and_boot_change():
    engine, clock = engine_with_clock()
    report(engine, clock, BRIDGE_TOPIC, service_state="online")
    temp = "soilsense/s/env"
    assert not report(engine, clock, temp, t=33, sample_seq=2, boot_id=1)
    clock.tick = 5
    assert not report(engine, clock, temp, t=33, sample_seq=2, boot_id=2)
    report(engine, clock, "soilsense/s/status", node_state="online", sensor="stale", sensor_valid=0)
    assert engine.latest_temperature() is None
    clock.tick = 10
    assert not report(engine, clock, temp, t=33, sample_seq=3, boot_id=2)
    clock.tick = 15
    assert report(engine, clock, temp, t=33, sample_seq=4, boot_id=2)[0].kind == "temperature_high"


def test_engine_holds_notifications_when_infrastructure_is_unavailable():
    engine, clock = engine_with_clock()
    report(engine, clock, BRIDGE_TOPIC, service_state="online")
    topic = "soilsense/c/status"
    fields = {"node_state": "offline", "sensor": "not_present"}
    assert not report(engine, clock, topic, retained=True, **fields)
    assert report(engine, clock, topic, **fields)[0].kind == "node_offline"
    clock.tick = 5
    assert not report(engine, clock, topic, **fields)
    engine.mqtt_connection(False)
    assert engine.node_status("c") is None
    assert not report(engine, clock, topic, **fields)
    engine.mqtt_connection(True)
    assert not report(engine, clock, topic, **fields)
    report(engine, clock, BRIDGE_TOPIC, service_state="online")
    assert not report(engine, clock, topic, **fields)
    clock.tick = 6
    assert report(engine, clock, topic, node_state="online", sensor="not_present")[0].kind == "node_online"
    clock.tick = 25
    assert not engine.available()
    assert engine.node_status("c") is None


def test_cbor_to_mqtt_to_fake_telegram():
    async def exercise():
        engine, clock = engine_with_clock()
        sent = []

        async def send(chat, text):
            sent.append((chat, text))

        bot = BotService(engine, send, chats={42})
        await bot.command("temperatura", 42, 42, private=True)
        assert "sin temperatura" in sent[-1][1]
        def publish(topic, fields, **_kw):
            # Forward the same JSON as MQTT. The bridge and bot share the test clock.
            bot.mqtt_packet(topic, encode(dict(fields, received_at=clock.wall().isoformat())), False)

        client = CoapClient(FakeCoap(coap_reply({"t": 31.0, "seq": 1}),
                                     coap_reply({"t": 31.0, "seq": 1}),
                                     coap_reply({"t": 31.25, "seq": 2}),
                                     coap_reply(C_HEALTH)))
        bridge = PollBridge(publish, SETTINGS, clock.monotonic)
        bridge.publish_status()
        await poll_once(client, bridge, S, "env/temp")
        clock.tick = 5
        await poll_once(client, bridge, S, "env/temp")
        assert bot.pending.empty()
        clock.tick = 10
        await poll_once(client, bridge, S, "env/temp")
        await poll_once(client, bridge, C, "sys/health")
        bridge.publish_status()
        await bot.deliver(bot.pending.get_nowait())
        for command in ("start", "ayuda", "temperatura", "estado"):
            await bot.command(command, 42, 42, private=True)
        assert len(sent) == 6
        assert "temperatura alta" in sent[1][1]
        assert "31.25" in sent[-2][1]
        assert "C · en línea" in sent[-1][1]
        await bot.command("estado", 7, 7, private=True)
        await bot.command("estado", 42, 42, private=False)
        assert len(sent) == 6

    asyncio.run(exercise())


def test_telegram_command_retries_with_fresh_temperature():
    async def exercise():
        engine, clock = engine_with_clock()
        report(engine, clock, BRIDGE_TOPIC, service_state="online")
        report(engine, clock, "soilsense/s/env", t=25, sample_seq=1)
        attempts = []

        async def send(chat, text):
            attempts.append((chat, text))
            if len(attempts) == 1:
                raise RetryDelivery(2)

        async def sleep(seconds):
            assert seconds == 2
            clock.tick += seconds
            report(engine, clock, "soilsense/s/env", t=25.25, sample_seq=2)

        bot = BotService(engine, send, chats={42}, users={42})
        await bot.command("temperatura", 42, 7, private=True, sleep=sleep)
        assert not attempts
        await bot.command("temperatura", 42, 42, private=True, sleep=sleep)
        assert len(attempts) == 2
        assert attempts[0][0] == attempts[1][0] == 42
        assert "25.00 °C" in attempts[0][1]
        assert "25.25 °C" in attempts[1][1]

    asyncio.run(exercise())


@pytest.mark.parametrize(("delay", "sleeps"), [(3, [3, 3]), (60, [])])
def test_telegram_command_stops_retrying(delay, sleeps):
    async def exercise():
        engine, clock = engine_with_clock()
        attempts = []
        waits = []

        async def send(chat, text):
            attempts.append(chat)
            raise RetryDelivery(delay)

        async def sleep(seconds):
            waits.append(seconds)
            clock.tick += seconds

        bot = BotService(engine, send, chats={42})
        await bot.command("estado", 42, 42, private=True, sleep=sleep)
        assert waits == sleeps
        assert attempts == [42] * (len(sleeps) + 1)

    asyncio.run(exercise())


def test_fake_telegram_retry_and_disabled(monkeypatch):
    async def exercise():
        engine, clock = engine_with_clock()
        report(engine, clock, BRIDGE_TOPIC, service_state="online")
        event = report(engine, clock, "soilsense/c/status", node_state="offline", sensor="not_present")[0]
        attempts = []
        waits = []

        async def send(chat, text):
            attempts.append((chat, text))
            if len(attempts) == 1:
                raise RetryDelivery(2)
            if len(attempts) == 2:
                raise OSError("fixture")

        async def sleep(seconds):
            waits.append(seconds)

        bot = BotService(engine, send, chats={11, 22})
        await bot.deliver(event, sleep=sleep)
        assert [chat for chat, _ in attempts] == [11, 11, 22]
        assert waits == [2]
        engine.mqtt_connection(False)
        await bot.deliver(event, sleep=sleep)
        assert len(attempts) == 3
        assert await run_bot(SETTINGS) == 0

    monkeypatch.setenv("TELEGRAM_ENABLED", "false")
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    asyncio.run(exercise())


@pytest.mark.parametrize("payload", [b"[]", b'{"t":NaN}', b'{"t":1e999}', b'{"t":[]}', b'{"t":'])
def test_invalid_json(payload):
    with pytest.raises(ValueError):
        decode(payload)


@pytest.mark.parametrize("scenario", [scenario for scenario in SCENARIOS if scenario != "malformed"])
def test_simulated_frames_segregated_and_tagged(scenario):
    data = list(frames(scenario, 3, 16))
    assert data
    assert all(topic.startswith("soilsense-sim/") and fields["source"] == "simulated"
               for topic, fields, _ in data)
    assert all(decode(encode(fields)) == fields for _, fields, _ in data)
    topic_fields = {topic: fields for topic, fields, _ in data}
    if scenario == "silent":
        assert "soilsense-sim/c/health" not in topic_fields
        assert topic_fields["soilsense-sim/c/status"]["node_state"] == "offline"
    if scenario == "invalid":
        assert "soilsense-sim/s/env" not in topic_fields
        assert topic_fields["soilsense-sim/s/status"]["sensor_valid"] == 0


def test_mqtt_adapter_bounds_inbox_and_drops_when_disconnected(monkeypatch):
    import sys
    from unittest.mock import Mock

    from l4f_iot.mqtt import Mqtt

    client = Mock()
    client.publish.return_value.rc = 0
    module = SimpleNamespace(CallbackAPIVersion=SimpleNamespace(VERSION2=2), Client=Mock(return_value=client))
    monkeypatch.setitem(sys.modules, "paho.mqtt", SimpleNamespace(client=module))

    async def exercise():
        changes = []
        received = []
        mqtt = Mqtt(topics=("soilsense/+/status",), on_message=lambda *packet: received.append(packet),
                    on_connection=changes.append, will=(BRIDGE_TOPIC, {"service_state": "offline"}))
        module.Client.assert_called_once_with(2)
        client.max_queued_messages_set.assert_called_once_with(32)
        client.will_set.assert_called_once()
        assert not mqtt.publish(BRIDGE_TOPIC, {"service_state": "online"})
        client.publish.assert_not_called()
        client.on_connect(client, None, None, SimpleNamespace(is_failure=False), None)
        client.subscribe.assert_called_once_with("soilsense/+/status", qos=1)
        assert mqtt.publish(BRIDGE_TOPIC, {"service_state": "online"}, retain=True)
        await asyncio.sleep(0)
        assert changes == [True]
        for _ in range(80):
            mqtt._offer(("soilsense/s/status", b"{}", False))
        assert mqtt.inbox.qsize() == 64
        await mqtt.publish_shutdown(BRIDGE_TOPIC, {"service_state": "offline"})
        client.publish.return_value.wait_for_publish.assert_called_once_with(1)
        client.on_disconnect(client, None, None, None, None)
        await asyncio.sleep(0)
        assert changes == [True, False]
        assert not mqtt.publish(BRIDGE_TOPIC, {"service_state": "offline"})
        assert mqtt.dropped == 2

    asyncio.run(exercise())
