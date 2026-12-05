from pathlib import Path

import cbor2
import pytest

from l4f_iot.config import load_nodes
from l4f_iot.models import decode_health, decode_led, decode_temperature

PROJECT = Path(__file__).resolve().parents[1]
C_HEALTH = {
    "batt": 3300, "batt_sim": 1, "rssi": -127, "rssi_valid": 0,
    "up": 30, "role": "router", "sensor": "not_present", "ver": "0.1.0",
}


@pytest.mark.parametrize("value", [0, 24.25, 1023.75])
def test_temperature_and_seq(value):
    sample = {"t": value, "seq": 42}
    assert decode_temperature(cbor2.dumps(sample)) == sample


@pytest.mark.parametrize("sample", [
    {"t": float("nan"), "seq": 0},
    {"t": 1024.0, "seq": 0},
    {"t": -1.0, "seq": 0},
    {"t": 24, "seq": True},
    {"t": 24, "seq": 2**32},
    {"t": 24},
])
def test_rejects_invalid_sample(sample):
    with pytest.raises(ValueError):
        decode_temperature(cbor2.dumps(sample))


def test_rejects_second_cbor_object():
    with pytest.raises(ValueError):
        decode_temperature(cbor2.dumps({"t": 40, "seq": 1}) + cbor2.dumps(0))


@pytest.mark.parametrize("value", [0, 1])
def test_led_state(value):
    assert decode_led(cbor2.dumps({"v": value})) == value


def test_health_sensor_and_simulated_battery():
    assert decode_health(cbor2.dumps(C_HEALTH), "c")["batt_sim"] == 1
    server = dict(C_HEALTH, sensor="open_thermocouple", read_fail=3)
    assert decode_health(cbor2.dumps(server), "s")["read_fail"] == 3
    with pytest.raises(ValueError):
        decode_health(cbor2.dumps(dict(C_HEALTH, rssi_valid=1)), "c")
    with pytest.raises(ValueError):
        decode_health(cbor2.dumps(server), "c")


def test_template_is_valid_but_not_selected_for_real_mode():
    template = PROJECT / "config/nodes.example.yaml"
    assert load_nodes(template, allow_unassigned=True)["c"]["port"] == 5690
    with pytest.raises(ValueError, match="OMR"):
        load_nodes(template)
