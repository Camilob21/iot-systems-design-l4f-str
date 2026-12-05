"""Pure state and decisions for thermal and node availability alerts."""

from dataclasses import dataclass
from datetime import UTC, datetime
from time import monotonic

from .models import UINT32_MAX
from .telemetry import BRIDGE_TOPIC, NODES, REAL

STATUS_LEASE = 20
NODE_STATES = {"unknown", "online", "offline"}


@dataclass(frozen=True)
class Event:
    kind: str
    node: str
    at: datetime
    temperature: float | None = None


@dataclass(frozen=True)
class Sample:
    key: tuple
    at: datetime
    temperature: float
    expires: float


@dataclass(frozen=True)
class Status:
    state: str
    at: datetime
    expires: float
    health_age: int | None
    sensor: str


class EventEngine:
    def __init__(self, settings, *, clock=monotonic, wall=lambda: datetime.now(UTC)):
        self.settings = settings
        self.clock = clock
        self.wall = wall
        self.connected = False
        self.bridge_until = 0
        self.nodes = {}
        self.reported_states = {}
        self.last_temperature_at = None
        self.last_health_at = None
        self.last_sample_key = None
        self.uptime = None
        self.sample = None
        self.high_count = 0
        self.hot = False

    def available(self):
        return self.connected and self.clock() < self.bridge_until

    def mqtt_connection(self, connected):
        if connected != self.connected:
            self.connected = connected
            self._clear_telemetry()

    def _clear_telemetry(self):
        self.bridge_until = 0
        self.nodes.clear()
        self.sample = None
        self.high_count = 0

    def latest_temperature(self):
        if self.available() and self.sample and self.clock() < self.sample.expires:
            return self.sample
        return None

    def node_status(self, node):
        status = self.nodes.get(node)
        if self.available() and status and self.clock() < status.expires:
            return status
        return None

    def ingest(self, topic, data, retained=False):
        if not self.connected or data.get("source") != "real":
            return []
        if type(data.get("schema_version")) is not int or data["schema_version"] != 1:
            return []
        if topic == BRIDGE_TOPIC and data.get("service_state") == "offline":
            self._clear_telemetry()
            return []
        if retained:
            return []

        now = self.wall()
        try:
            at = datetime.fromisoformat(data["received_at"])
            if at.utcoffset() is None:
                return []
            age = max(0.0, (now - at).total_seconds())
            if (at - now).total_seconds() > 2:
                return []
        except (KeyError, ValueError, TypeError):
            return []
        tick = self.clock()
        if topic == BRIDGE_TOPIC:
            if data.get("service_state") == "online" and age < STATUS_LEASE:
                if not self.available():
                    self._clear_telemetry()
                self.bridge_until = max(self.bridge_until, tick + STATUS_LEASE - age)
            return []
        if not self.available():
            return []
        parts = topic.split("/")
        if len(parts) != 3 or parts[0] != REAL or parts[1] not in NODES:
            return []
        _, node, kind = parts
        if kind == "status" and age < STATUS_LEASE:
            return self._status(node, data, at, tick + STATUS_LEASE - age)
        if node != "s":
            return []
        if kind == "health" and age < self.settings.offline_after:
            self._health(data, at)
        if kind == "env":
            return self._temperature(data, at, age)
        return []

    def _status(self, node, data, at, expires):
        state = data.get("node_state")
        sensor = data.get("sensor")
        if state not in NODE_STATES or not isinstance(sensor, str):
            return []
        age = data.get("health_age_s")
        if age is not None and (type(age) is not int or age < 0):
            return []
        previous = self.nodes.get(node)
        if previous is not None and at <= previous.at:
            return []
        self.nodes[node] = Status(state, at, expires, age, sensor)
        if node == "s" and (state == "offline" or data.get("sensor_valid") == 0):
            if self.sample is None or self.sample.at <= at:
                self.sample = None
                self.high_count = 0
        reported = self.reported_states.get(node)
        if state != "unknown":
            self.reported_states[node] = state
        if state == "offline" and reported != "offline":
            return [Event("node_offline", node, at)]
        if state == "online" and reported == "offline":
            return [Event("node_online", node, at)]
        return []

    def _health(self, data, at):
        uptime = data.get("up")
        if type(uptime) is not int or not 0 <= uptime <= UINT32_MAX:
            return
        if self.last_health_at is not None and at <= self.last_health_at:
            return
        if self.uptime is not None and uptime < self.uptime:
            self.last_sample_key = None
            self.sample = None
            self.high_count = 0
        self.uptime = uptime
        self.last_health_at = at

    def _temperature(self, data, at, arrival_age):
        value = data.get("t")
        seq, boot = data.get("sample_seq"), data.get("boot_id")
        if (
            type(value) not in (int, float) or not 0 <= value <= 1023.75
            or type(seq) is not int or not 0 <= seq <= UINT32_MAX
            or ("boot_id" in data and (type(boot) is not int or not 0 <= boot <= 65535))
        ):
            return []
        age_at_receive = data.get("sample_age_s", 0)
        if type(age_at_receive) is not int or not 0 <= age_at_receive <= 30:
            return []
        remaining = min(self.settings.stale_after, 30) - age_at_receive - arrival_age
        key = (boot, seq)
        if remaining <= 0:
            return []
        if self.last_temperature_at is not None and at <= self.last_temperature_at:
            return []
        if key == self.last_sample_key:
            return []
        status = self.node_status("s")
        if status and status.state == "offline":
            return []
        if not self.latest_temperature() or (self.last_sample_key and boot != self.last_sample_key[0]):
            self.high_count = 0
        self.sample = Sample(key, at, float(value), self.clock() + remaining)
        self.last_sample_key = key
        self.last_temperature_at = at
        if self.hot:
            if value <= self.settings.clear:
                self.hot = False
                self.high_count = 0
                return [Event("temperature_clear", "s", at, float(value))]
            return []
        self.high_count = self.high_count + 1 if value >= self.settings.high else 0
        if self.high_count >= self.settings.consecutive:
            self.hot = True
            return [Event("temperature_high", "s", at, float(value))]
        return []
