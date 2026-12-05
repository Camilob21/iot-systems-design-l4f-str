import json
import tomllib
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
INFRA = ROOT / "infra"


def test_compose_static_config_ports_and_mounts():
    services = yaml.safe_load((INFRA / "compose.yaml").read_text())["services"]
    assert {key: value["image"] for key, value in services.items()} == {
        "mosquitto": "eclipse-mosquitto:2.0.20", "influxdb": "influxdb:2.7.11",
        "telegraf": "telegraf:1.33.0", "grafana": "grafana/grafana:11.4.0",
    }
    assert len([port for item in services.values() for port in item.get("ports", [])]) == 3
    for item in services.values():
        for port in item.get("ports", []):
            assert port.startswith("127.0.0.1:${")
        for volume in item.get("volumes", []):
            if volume.startswith("./"):
                assert (INFRA / volume.split(":", 1)[0]).exists()
    assert services["grafana"]["environment"]["GF_AUTH_ANONYMOUS_ENABLED"] == "false"


def test_dashboard_and_telegraf_use_same_source_and_fields():
    with (INFRA / "telegraf/telegraf.conf").open("rb") as file:
        telegraf = tomllib.load(file)
    consumer, = telegraf["inputs"]["mqtt_consumer"]
    assert set(consumer["topics"]) == {
        f"{namespace}/+/{kind}" for kind in ("env", "health", "status")
        for namespace in ("soilsense", "soilsense-sim")
    }
    assert consumer["json_time_key"] == "received_at"
    assert consumer["tag_keys"] == ["source"]
    assert {"role", "ver", "sensor", "node_state", "last_health_at"} <= set(consumer["json_string_fields"])
    assert consumer["topic_parsing"] == [{"topic": "+/+/+", "measurement": "_/_/measurement",
                                         "tags": "namespace/node/_"}]
    datasource, = yaml.safe_load((INFRA / "grafana/provisioning/datasources/influxdb.yml")
                                 .read_text())["datasources"]
    assert datasource["jsonData"]["version"] == "Flux"
    assert datasource["secureJsonData"]["token"] == "$INFLUX_TOKEN"
    dashboard = json.loads((INFRA / "grafana/dashboards/soilsense-fleet.json").read_text())
    assert dashboard["templating"]["list"][0]["current"]["value"] == "real"
    queries = []
    for panel in dashboard["panels"]:
        assert panel["datasource"]["uid"] == datasource["uid"]
        query = panel["targets"][0]["query"]
        assert 'r.source == "${source}"' in query
        assert "v.defaultBucket" in query
        assert "fill(" not in query
        queries.append(query)
    assert all(f'== "{kind}"' in "\n".join(queries) for kind in ("env", "health", "status"))
