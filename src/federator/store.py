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
        self.db.execute("""CREATE TABLE IF NOT EXISTS nodes (
            node_id TEXT PRIMARY KEY, last_seen REAL NOT NULL, peer TEXT NOT NULL,
            topic TEXT NOT NULL, packet_id INTEGER, via_mqtt INTEGER, rx_snr REAL,
            rx_rssi INTEGER, hop_limit INTEGER, latitude REAL, longitude REAL,
            altitude INTEGER, portnum TEXT
        )""")
        self.db.execute("""CREATE TABLE IF NOT EXISTS topic_stats (
            topic TEXT PRIMARY KEY, packets INTEGER NOT NULL, accepted INTEGER NOT NULL,
            dropped INTEGER NOT NULL, last_seen REAL NOT NULL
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

    def record_observation(self, *, peer: str, topic: str, packet_id: int | None,
                           metadata: dict, portnum: str | None) -> None:
        now = time.time()
        node_id = metadata.get("from_id") or metadata.get("gateway_id")
        position = metadata.get("position") or {}
        with self._lock:
            if node_id:
                self.db.execute("""INSERT INTO nodes(node_id,last_seen,peer,topic,packet_id,via_mqtt,rx_snr,rx_rssi,hop_limit,latitude,longitude,altitude,portnum)
                    VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(node_id) DO UPDATE SET last_seen=excluded.last_seen,
                    peer=excluded.peer,topic=excluded.topic,packet_id=excluded.packet_id,via_mqtt=excluded.via_mqtt,
                    rx_snr=excluded.rx_snr,rx_rssi=excluded.rx_rssi,hop_limit=excluded.hop_limit,latitude=excluded.latitude,
                    longitude=excluded.longitude,altitude=excluded.altitude,portnum=excluded.portnum""",
                    (node_id, now, peer, topic, packet_id, int(bool(metadata.get("via_mqtt"))), metadata.get("rx_snr"),
                     metadata.get("rx_rssi"), metadata.get("hop_limit"), position.get("lat"), position.get("lon"),
                     position.get("alt"), portnum))
            self.db.execute("""INSERT INTO topic_stats(topic,packets,accepted,dropped,last_seen) VALUES(?,?,?, ?,?)
                ON CONFLICT(topic) DO UPDATE SET packets=packets+1,last_seen=excluded.last_seen""",
                (topic, 1, 0, 0, now))
            self.db.commit()

    def record_topic_decision(self, topic: str, decision: str) -> None:
        column = "accepted" if decision == "accept" else "dropped"
        with self._lock:
            self.db.execute(f"UPDATE topic_stats SET {column}={column}+1 WHERE topic=?", (topic,))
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

    def nodes(self, limit: int = 500):
        with self._lock:
            rows = self.db.execute("SELECT node_id,last_seen,peer,topic,packet_id,via_mqtt,rx_snr,rx_rssi,hop_limit,latitude,longitude,altitude,portnum FROM nodes ORDER BY last_seen DESC LIMIT ?", (limit,)).fetchall()
        fields = ("node_id", "last_seen", "peer", "topic", "packet_id", "via_mqtt", "rx_snr", "rx_rssi", "hop_limit", "latitude", "longitude", "altitude", "portnum")
        return [dict(zip(fields, row)) for row in rows]

    def topics(self):
        with self._lock:
            rows = self.db.execute("SELECT topic,packets,accepted,dropped,last_seen FROM topic_stats ORDER BY packets DESC").fetchall()
        return [dict(zip(("topic", "packets", "accepted", "dropped", "last_seen"), row)) for row in rows]

    def close(self):
        with self._lock:
            self.db.close()
