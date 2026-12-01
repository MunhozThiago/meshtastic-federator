from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class PeerConfig:
    name: str
    url: str
    username: str = ""
    password: str = ""
    topics: tuple[str, ...] = ()
    direction: str = "subscribe_only"
    tls: bool = False
    allow_channels: tuple[str, ...] = ()
    allow_portnums: tuple[str, ...] = ()
    max_hops: int = 4
    allow_downlink: bool = False
    client_id: str = ""
    transport: str = "raw"
    federation_topic: str = "fed/v1/forward"


@dataclass
class PacketInfo:
    peer: str
    topic: str
    payload: bytes
    packet_id: int | None
    payload_hash: str
    channel_id: str | None = None
    gateway_id: str | None = None
    portnum: str | None = None
    origin: str = "mqtt_original"
    path: list[str] = field(default_factory=list)
    ttl: int = 4
    decision: str = "pending"
    reason: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)
