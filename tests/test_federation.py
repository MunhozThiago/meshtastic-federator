import pytest

from federator.federation import FederationEvent
from federator.gateway import Gateway
from federator.store import Store
import paho.mqtt.client as mqtt


class _Result:
    rc = mqtt.MQTT_ERR_SUCCESS


class _FakeClient:
    def __init__(self):
        self.published = []

    def publish(self, topic, payload, qos=0, retain=False):
        self.published.append((topic, bytes(payload), qos, retain))
        return _Result()


class _Message:
    def __init__(self, topic, payload):
        self.topic = topic
        self.payload = payload


def test_federation_event_round_trip_and_path_ttl():
    event = FederationEvent.create("gw-a", "msh/EU_868/2/e/Test/!a1b2c3d4", b"payload", 3)
    decoded = FederationEvent.decode(event.encode())
    next_event = decoded.next("gw-b")
    assert next_event is not None
    assert next_event.path == ("gw-a", "gw-b")
    assert next_event.ttl == 2
    assert next_event.next("gw-a") is None
    assert next_event.next("gw-b") is None


def test_federation_event_rejects_bad_schema():
    with pytest.raises(ValueError):
        FederationEvent.decode(b'{"schema":"wrong"}')


def test_two_gateways_forward_federation_event_without_raw_loop(tmp_path):
    """Exercise the wire contract between independent gateways."""
    source_payload = b"meshtastic-packet-fixture"
    gateway_a = Gateway({
        "gateway_id": "gw-galicia",
        "mode": "bridge",
        "peers": {
            "radio": {"url": "mqtt://radio", "direction": "subscribe_only"},
            "federation": {"url": "mqtt://pt", "direction": "publish_only",
                            "transport": "federation", "max_hops": 4},
        },
    }, Store(str(tmp_path / "a.db")))
    gateway_a.clients["federation"] = _FakeClient()
    gateway_a._on_message(gateway_a.peers["radio"], _Message("msh/EU_868/2/e/Iberia/!a1b2c3d4", source_payload))
    fed_topic, fed_payload, *_ = gateway_a.clients["federation"].published[0]
    event = FederationEvent.decode(fed_payload)
    assert fed_topic.startswith("fed/v1/forward/")
    assert event.path == ("gw-galicia",)

    gateway_b = Gateway({
        "gateway_id": "gw-portugal",
        "mode": "bridge",
        "peers": {
            "federation": {"url": "mqtt://galicia", "direction": "subscribe_only",
                            "transport": "federation"},
            "local": {"url": "mqtt://local", "direction": "publish_only"},
        },
    }, Store(str(tmp_path / "b.db")))
    gateway_b.clients["local"] = _FakeClient()
    gateway_b._on_message(gateway_b.peers["federation"], _Message(fed_topic, fed_payload))
    assert gateway_b.clients["local"].published == [(
        "msh/EU_868/2/e/Iberia/!a1b2c3d4", source_payload, 0, False)]
    assert gateway_b.stats["forwarded"] == 1
    gateway_a.policy.store.close()
    gateway_b.policy.store.close()
