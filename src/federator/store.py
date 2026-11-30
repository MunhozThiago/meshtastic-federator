import sqlite3
import threading
import time
from pathlib import Path


class Store:
    def __init__(self, path: str):
        self._lock = threading.Lock()
        self.db = sqlite3.connect(Path(path), check_same_thread=False)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("""CREATE TABLE IF NOT EXISTS packets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            seen_at REAL NOT NULL, peer TEXT NOT NULL, topic TEXT NOT NULL,
            packet_id INTEGER, payload_hash TEXT NOT NULL, channel_id TEXT,
            portnum TEXT, decision TEXT NOT NULL, reason TEXT NOT NULL,
            path TEXT NOT NULL, ttl INTEGER NOT NULL, payload_size INTEGER NOT NULL
        )""")
        self.db.execute("CREATE INDEX IF NOT EXISTS packets_dedup ON packets(packet_id, payload_hash, seen_at)")
        self.db.commit()

    def seen_recently(self, packet_id: int | None, digest: str, ttl: float) -> bool:
        cutoff = time.time() - ttl
        with self._lock:
            row = self.db.execute(
                "SELECT 1 FROM packets WHERE seen_at >= ? AND payload_hash = ? AND (? IS NULL OR packet_id = ?)",
                (cutoff, digest, packet_id, packet_id),
            ).fetchone()
        return row is not None

    def record(self, *, peer: str, topic: str, packet_id: int | None, digest: str,
               channel_id: str | None, portnum: str | None, decision: str,
               reason: str, path: list[str], ttl: int, payload_size: int) -> None:
        with self._lock:
            self.db.execute(
                "INSERT INTO packets(seen_at,peer,topic,packet_id,payload_hash,channel_id,portnum,decision,reason,path,ttl,payload_size) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                (time.time(), peer, topic, packet_id, digest, channel_id, portnum, decision, reason,
                 ",".join(path), ttl, payload_size),
            )
            self.db.commit()

    def recent(self, limit: int = 100):
        with self._lock:
            rows = self.db.execute(
                "SELECT seen_at,peer,topic,packet_id,payload_hash,channel_id,portnum,decision,reason,path,ttl,payload_size FROM packets ORDER BY id DESC LIMIT ?",
                (max(1, min(limit, 500)),),
            ).fetchall()
        fields = ("seen_at", "peer", "topic", "packet_id", "payload_hash", "channel_id",
                  "portnum", "decision", "reason", "path", "ttl", "payload_size")
        return [dict(zip(fields, row)) for row in rows]

    def close(self):
        with self._lock:
            self.db.close()
