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
    3: "POSITION_APP",
    4: "NODEINFO_APP",
    67: "TELEMETRY_APP",
    73: "MAP_REPORT_APP",
}


def inspect_payload(payload: bytes) -> dict[str, Any]:
    """Decode only routing metadata; return raw bytes unchanged to callers."""
    info: dict[str, Any] = {"packet_id": None, "channel_id": None, "gateway_id": None,
                            "portnum": None, "from_id": None, "to_id": None,
                            "via_mqtt": None, "rx_snr": None, "rx_rssi": None,
                            "hop_limit": None, "position": None}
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
    from_num = getattr(packet, "from")
    to_num = packet.to
    info["from_id"] = f"!{from_num:08x}" if from_num else None
    info["to_id"] = f"!{to_num:08x}" if to_num else None
    info["via_mqtt"] = bool(packet.via_mqtt)
    info["rx_snr"] = float(packet.rx_snr) if packet.rx_snr else None
    info["rx_rssi"] = int(packet.rx_rssi) if packet.rx_rssi else None
    info["hop_limit"] = int(packet.hop_limit) if packet.hop_limit else None
    if packet.HasField("decoded"):
        value = int(packet.decoded.portnum)
        info["portnum"] = PORTNUM_NAMES.get(value, str(value))
        if value == 3 and mesh_pb2 is not None:
            position = mesh_pb2.Position()
            try:
                position.ParseFromString(packet.decoded.payload)
                if position.latitude_i or position.longitude_i:
                    info["position"] = {"lat": position.latitude_i / 1e7, "lon": position.longitude_i / 1e7,
                                         "alt": position.altitude}
            except Exception:
                pass
        elif value == 73:
            try:
                report = mqtt_pb2.MapReport()
                report.ParseFromString(packet.decoded.payload)
                if report.latitude_i or report.longitude_i:
                    info["position"] = {"lat": report.latitude_i / 1e7,
                                         "lon": report.longitude_i / 1e7,
                                         "alt": report.altitude}
            except Exception:
                pass
    return info


def payload_hash(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()
