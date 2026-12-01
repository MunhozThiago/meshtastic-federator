from .codec import inspect_payload, payload_hash
from .model import PacketInfo, PeerConfig


class Policy:
    def __init__(self, gateway_id: str, max_payload: int, dedup_ttl: float, default_ttl: int, store):
        self.gateway_id = gateway_id
        self.max_payload = max_payload
        self.dedup_ttl = dedup_ttl
        self.default_ttl = default_ttl
        self.store = store

    def evaluate(self, peer: PeerConfig, topic: str, payload: bytes) -> PacketInfo:
        meta = inspect_payload(payload)
        packet = PacketInfo(peer=peer.name, topic=topic, payload=payload,
                            packet_id=meta["packet_id"], payload_hash=payload_hash(payload),
                            channel_id=meta["channel_id"], gateway_id=meta["gateway_id"],
                            portnum=meta["portnum"], ttl=self.default_ttl, metadata=meta)
        self.store.record_observation(peer=peer.name, topic=topic, packet_id=packet.packet_id,
                                      metadata=meta, portnum=packet.portnum)
        if len(payload) > self.max_payload:
            return self._finish(packet, "drop", "payload_too_large")
        if self.store.seen_recently(packet.packet_id, packet.payload_hash, self.dedup_ttl):
            return self._finish(packet, "drop", "duplicate")
        if peer.allow_channels and packet.channel_id not in peer.allow_channels:
            return self._finish(packet, "drop", "channel_not_allowed")
        if peer.allow_portnums and packet.portnum not in peer.allow_portnums:
            return self._finish(packet, "drop", "portnum_not_allowed")
        return self._finish(packet, "accept", "accepted")

    def _finish(self, packet: PacketInfo, decision: str, reason: str) -> PacketInfo:
        packet.decision, packet.reason = decision, reason
        self.store.record_topic_decision(packet.topic, decision)
        self.store.record(peer=packet.peer, topic=packet.topic, packet_id=packet.packet_id,
                          digest=packet.payload_hash, channel_id=packet.channel_id,
                          portnum=packet.portnum, decision=decision, reason=reason,
                          path=[self.gateway_id], ttl=packet.ttl, payload_size=len(packet.payload))
        return packet
