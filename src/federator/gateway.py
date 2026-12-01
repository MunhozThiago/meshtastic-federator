import logging
import threading
from collections import Counter
from urllib.parse import urlparse

import paho.mqtt.client as mqtt

from .model import PeerConfig
from .policy import Policy

LOG = logging.getLogger("federator")


class Gateway:
    def __init__(self, config: dict, store):
        self.config = config
        self.gateway_id = config["gateway_id"]
        self.mode = config.get("mode", "observe")
        self.policy = Policy(self.gateway_id, int(config.get("max_payload_bytes", 8192)),
                             float(config.get("dedup_ttl_seconds", 600)),
                             int(config.get("default_ttl", 4)), store)
        self.peers: dict[str, PeerConfig] = {}
        self.clients: dict[str, mqtt.Client] = {}
        self.stats = Counter()
        self._stop = threading.Event()
        for name, raw in config.get("peers", {}).items():
            self.peers[name] = PeerConfig(name=name, url=raw["url"], username=raw.get("username", ""),
                                          password=raw.get("password", ""), topics=tuple(raw.get("topics", [])),
                                          direction=raw.get("direction", "subscribe_only"), tls=bool(raw.get("tls", False)),
                                          allow_channels=tuple(raw.get("allow_channels", [])),
                                          allow_portnums=tuple(raw.get("allow_portnums", [])),
                                          max_hops=int(raw.get("max_hops", config.get("default_ttl", 4))),
                                          allow_downlink=bool(raw.get("allow_downlink", False)),
                                          client_id=raw.get("client_id", ""))

    def _client(self, peer: PeerConfig) -> mqtt.Client:
        client_id = peer.client_id or f"fed-{self.gateway_id}-{peer.name}"
        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=client_id)
        if peer.username:
            client.username_pw_set(peer.username, peer.password)
        parsed = urlparse(peer.url)
        if peer.tls or parsed.scheme == "mqtts":
            client.tls_set()
        client.on_connect = lambda c, u, flags, reason, properties=None: self._on_connect(peer, c, reason)
        client.on_message = lambda c, u, msg: self._on_message(peer, msg)
        client.on_disconnect = lambda c, u, flags, reason, properties=None: LOG.warning("peer=%s disconnected: %s", peer.name, reason)
        return client

    def _on_connect(self, peer: PeerConfig, client: mqtt.Client, reason):
        LOG.info("peer=%s connected reason=%s", peer.name, reason)
        self.stats[f"connect_{peer.name}"] += 1
        if reason != 0:
            return
        for topic in peer.topics:
            client.subscribe(topic, qos=0)
            LOG.info("peer=%s subscribed topic=%s", peer.name, topic)

    def _on_message(self, source: PeerConfig, msg):
        self.stats["received"] += 1
        packet = self.policy.evaluate(source, msg.topic, bytes(msg.payload))
        self.stats[packet.decision] += 1
        LOG.info("peer=%s decision=%s reason=%s packet_id=%s topic=%s", source.name, packet.decision, packet.reason, packet.packet_id, msg.topic)
        if self.mode != "bridge" or packet.decision != "accept":
            return
        for name, peer in self.peers.items():
            if name == source.name or peer.direction not in ("publish_only", "bidirectional"):
                continue
            if packet.ttl <= 0 or peer.max_hops <= 0:
                self.stats["ttl_dropped"] += 1
                continue
            client = self.clients.get(name)
            if client:
                result = client.publish(msg.topic, msg.payload, qos=0, retain=False)
                if result.rc == mqtt.MQTT_ERR_SUCCESS:
                    self.stats["forwarded"] += 1
                else:
                    self.stats["forward_failed"] += 1

    def start(self):
        for name, peer in self.peers.items():
            parsed = urlparse(peer.url)
            client = self._client(peer)
            self.clients[name] = client
            client.connect_async(parsed.hostname, parsed.port or (8883 if peer.tls else 1883), keepalive=60)
            client.loop_start()
        LOG.info("gateway=%s mode=%s peers=%d", self.gateway_id, self.mode, len(self.peers))

    def stop(self):
        self._stop.set()
        for client in self.clients.values():
            client.disconnect()
            client.loop_stop()
