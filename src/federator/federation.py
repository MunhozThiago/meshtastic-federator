from __future__ import annotations

import base64
import hashlib
import json
from dataclasses import dataclass


SCHEMA = "meshtastic-federation/1"


@dataclass(frozen=True)
class FederationEvent:
    event_id: str
    origin_gateway: str
    origin_topic: str
    payload: bytes
    path: tuple[str, ...]
    ttl: int
    rf_observed: bool = False

    @classmethod
    def create(cls, gateway: str, topic: str, payload: bytes, ttl: int):
        digest = hashlib.sha256(payload).hexdigest()
        event_id = hashlib.sha256(f"{gateway}|{topic}|{digest}".encode()).hexdigest()
        return cls(event_id, gateway, topic, payload, (gateway,), ttl)

    def next(self, gateway: str) -> "FederationEvent | None":
        if self.ttl <= 1 or gateway in self.path:
            return None
        return FederationEvent(self.event_id, self.origin_gateway, self.origin_topic,
                               self.payload, self.path + (gateway,), self.ttl - 1,
                               self.rf_observed)

    def encode(self) -> bytes:
        return json.dumps({"schema": SCHEMA, "event_id": self.event_id,
                           "origin_gateway": self.origin_gateway,
                           "origin_topic": self.origin_topic,
                           "payload": base64.b64encode(self.payload).decode("ascii"),
                           "path": list(self.path), "ttl": self.ttl,
                           "rf_observed": self.rf_observed}, separators=(",", ":")).encode()

    @classmethod
    def decode(cls, raw: bytes) -> "FederationEvent":
        item = json.loads(raw)
        if item.get("schema") != SCHEMA:
            raise ValueError("unsupported federation schema")
        path = tuple(str(x) for x in item["path"])
        ttl = int(item["ttl"])
        if not path or len(path) > 16 or ttl < 0 or ttl > 16:
            raise ValueError("invalid federation path or ttl")
        return cls(str(item["event_id"]), str(item["origin_gateway"]),
                   str(item["origin_topic"]), base64.b64decode(item["payload"], validate=True),
                   path, ttl, bool(item.get("rf_observed", False)))
