from pathlib import Path

from federator.policy import Policy
from federator.store import Store
from federator.model import PeerConfig
from meshtastic.protobuf import mqtt_pb2
from meshtastic.protobuf import mesh_pb2


def test_observe_accepts_allowed_channel_and_deduplicates(tmp_path: Path):
    store = Store(str(tmp_path / "test.db"))
    policy = Policy("test-gw", 8192, 600, 4, store)
    peer = PeerConfig("galicia", "mqtt://localhost", allow_channels=(), allow_portnums=())
    payload = b"fixture-not-a-protobuf"
    first = policy.evaluate(peer, "msh/EU_868/2/e/Iberia/!abcd", payload)
    second = policy.evaluate(peer, "msh/EU_868/2/e/Iberia/!abcd", payload)
    assert first.decision == "accept"
    assert second.decision == "drop"
    assert second.reason == "duplicate"
    store.close()


def test_channel_filter_rejects_unknown_channel(tmp_path: Path):
    store = Store(str(tmp_path / "test.db"))
    policy = Policy("test-gw", 8192, 600, 4, store)
    peer = PeerConfig("pt", "mqtt://localhost", allow_channels=("Iberia",))
    result = policy.evaluate(peer, "msh/EU_868/2/e/Other/!abcd", b"fixture")
    # Fixture cannot decode a channel name, so explicit allowlists fail closed.
    assert result.decision == "drop"
    assert result.reason == "channel_not_allowed"
    store.close()


def test_payload_limit(tmp_path: Path):
    store = Store(str(tmp_path / "test.db"))
    policy = Policy("test-gw", 4, 600, 4, store)
    peer = PeerConfig("pt", "mqtt://localhost")
    result = policy.evaluate(peer, "msh/test", b"12345")
    assert result.reason == "payload_too_large"
    store.close()


def test_service_envelope_metadata_is_decoded_without_changing_payload(tmp_path: Path):
    envelope = mqtt_pb2.ServiceEnvelope(channel_id="Iberia", gateway_id="!12345678")
    envelope.packet.id = 42
    envelope.packet.decoded.portnum = 1
    payload = envelope.SerializeToString()
    store = Store(str(tmp_path / "test.db"))
    policy = Policy("test-gw", 8192, 600, 4, store)
    peer = PeerConfig("pt", "mqtt://localhost", allow_channels=("Iberia",), allow_portnums=("TEXT_MESSAGE_APP",))
    result = policy.evaluate(peer, "msh/EU_868/2/e/Iberia/!12345678", payload)
    assert result.decision == "accept"
    assert result.packet_id == 42
    assert result.payload == payload
    store.close()


def test_position_app_populates_node_coordinates(tmp_path: Path):
    position = mesh_pb2.Position()
    position.latitude_i = 425000000
    position.longitude_i = -88000000
    position.altitude = 120
    envelope = mqtt_pb2.ServiceEnvelope(channel_id="Iberia", gateway_id="!12345678")
    envelope.packet.id = 43
    setattr(envelope.packet, "from", int("a1b2c3d4", 16))
    envelope.packet.decoded.portnum = 3
    envelope.packet.decoded.payload = position.SerializeToString()
    store = Store(str(tmp_path / "position.db"))
    policy = Policy("test-gw", 8192, 600, 4, store)
    peer = PeerConfig("pt", "mqtt://localhost")
    result = policy.evaluate(peer, "msh/EU_868/2/e/Iberia/!12345678", envelope.SerializeToString())
    assert result.portnum == "POSITION_APP"
    assert result.metadata["position"] == {"lat": 42.5, "lon": -8.8, "alt": 120}
    assert store.nodes()[0]["latitude"] == 42.5
    assert store.nodes()[0]["longitude"] == -8.8
    store.close()


def test_map_report_app_populates_node_coordinates(tmp_path: Path):
    report = mqtt_pb2.MapReport(latitude_i=425000000, longitude_i=-88000000, altitude=120)
    envelope = mqtt_pb2.ServiceEnvelope(channel_id="Iberia", gateway_id="!12345678")
    envelope.packet.id = 44
    setattr(envelope.packet, "from", int("b1b2c3d4", 16))
    envelope.packet.decoded.portnum = 73
    envelope.packet.decoded.payload = report.SerializeToString()
    store = Store(str(tmp_path / "map-report.db"))
    policy = Policy("test-gw", 8192, 600, 4, store)
    result = policy.evaluate(PeerConfig("pt", "mqtt://localhost"),
                             "msh/EU_868/2/e/Iberia/!12345678",
                             envelope.SerializeToString())
    assert result.portnum == "MAP_REPORT_APP"
    assert result.metadata["position"]["lat"] == 42.5
    assert result.metadata["position"]["lon"] == -8.8
    store.close()
