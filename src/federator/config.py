from __future__ import annotations

from urllib.parse import urlparse


class ConfigError(ValueError):
    pass


def validate(config: dict) -> dict:
    if not isinstance(config, dict):
        raise ConfigError("configuration must be a mapping")
    if not str(config.get("gateway_id", "")).strip():
        raise ConfigError("gateway_id is required")
    mode = config.get("mode", "observe")
    if mode not in {"observe", "bridge"}:
        raise ConfigError("mode must be observe or bridge")
    peers = config.get("peers") or {}
    if not peers:
        raise ConfigError("at least one peer is required")
    if len(peers) > 1 and mode == "bridge" and config.get("topology", "single_gateway") != "single_gateway":
        raise ConfigError("multi-gateway federation requires a metadata transport")
    for name, peer in peers.items():
        if not isinstance(peer, dict):
            raise ConfigError(f"peer {name} must be a mapping")
        parsed = urlparse(str(peer.get("url", "")))
        if parsed.scheme not in {"mqtt", "mqtts"} or not parsed.hostname:
            raise ConfigError(f"peer {name} has invalid MQTT URL")
        if peer.get("direction", "subscribe_only") not in {"subscribe_only", "publish_only", "bidirectional"}:
            raise ConfigError(f"peer {name} has invalid direction")
        if not peer.get("topics"):
            raise ConfigError(f"peer {name} must declare a topic allowlist")
        if mode == "bridge" and peer.get("allow_downlink", False):
            raise ConfigError("RF downlink is not implemented by this gateway")
    return config
