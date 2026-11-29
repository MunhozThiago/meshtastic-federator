import hashlib
from typing import Any

try:
    from meshtastic.protobuf import mqtt_pb2
    from meshtastic.protobuf import mesh_pb2
except ImportError:  # pragma: no cover
    mqtt_pb2 = None
    mesh_pb2 = None


PORTNUM_NAMES = {
    1: "TEXT_MESSAGE_APP",
    4: "POSITION_APP",
    8: "NODEINFO_APP",
    67: "TELEMETRY_APP",
}


def inspect_payload(payload: bytes) -> dict[str, Any]:
    """Decode only routing metadata; return raw bytes unchanged to callers."""
    info: dict[str, Any] = {"packet_id": None, "channel_id": None, "gateway_id": None, "portnum": None}
    if mqtt_pb2 is None:
        return info
    envelope = mqtt_pb2.ServiceEnvelope()
    try:
        envelope.ParseFromString(payload)
    except Exception:
        return info
    if not envelope.HasField("packet"):
        return info
    packet = envelope.packet
    info["packet_id"] = int(packet.id) if packet.id else None
    info["channel_id"] = envelope.channel_id or None
    info["gateway_id"] = envelope.gateway_id or None
    if packet.HasField("decoded"):
        value = int(packet.decoded.portnum)
        info["portnum"] = PORTNUM_NAMES.get(value, str(value))
    return info


def payload_hash(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()
