"""Deterministic fake peers for local federation tests; never touches RF hardware."""
from dataclasses import dataclass, field


@dataclass
class FakePeer:
    name: str
    received: list[tuple[str, bytes]] = field(default_factory=list)

    def publish(self, topic: str, payload: bytes) -> None:
        self.received.append((topic, payload))


class FakeBrokerNetwork:
    def __init__(self, peers: list[FakePeer]):
        self.peers = {peer.name: peer for peer in peers}

    def relay(self, source: str, topic: str, payload: bytes, allowed: set[str]) -> None:
        for name, peer in self.peers.items():
            if name != source and name in allowed:
                peer.publish(topic, payload)
