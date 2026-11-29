# Meshtastic Federator

Small, open, policy-aware MQTT federation gateway for Meshtastic communities.

This is an early functional release. It is intended for community operators and
lab testing, not unattended public-broker bridging without an explicit peer
agreement.

Current scope:

- Multiple MQTT peers
- Raw protobuf forwarding (no payload translation)
- Observe-only mode by default
- Channel/topic/port filtering
- Packet-ID and payload-hash deduplication
- Loop prevention through origin/path TTL state
- SQLite packet trace
- Prometheus-style metrics endpoint
- Reconnect handling

## Safety model

`mode: observe` and `direction: subscribe_only` never publish to a peer or inject RF. `mode: bridge` is required for forwarding, and each peer must explicitly use `publish_only` or `bidirectional`.

Private channels, direct messages, admin packets, and unknown payloads are denied by default. The first live test should remain observe-only.

## Run

```powershell
cd federator
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .
Copy-Item config.example.yaml config.yaml
python -m federator --config config.yaml
```

Metrics are available at `http://127.0.0.1:9108/metrics`.

## Live Galicia/Portugal test

1. Obtain explicit peering credentials/permission from both broker operators.
2. Put credentials in a local, uncommitted `config.yaml`.
3. Keep `mode: observe` and both peers `subscribe_only` first.
4. Confirm packet traces identify the source broker and do not publish.
5. Only then set `mode: bridge`, and use a dedicated approved federation channel.

The example config supports environment variables. In PowerShell:

```powershell
$env:GALICIA_MQTT_USERNAME = "..."
$env:GALICIA_MQTT_PASSWORD = "..."
$env:PORTUGAL_MQTT_USERNAME = "meshdev"
$env:PORTUGAL_MQTT_PASSWORD = "large4cats"
python -m federator --config config.yaml
```

The Portugal community currently publishes these public MQTT credentials in its [getting-started guide](https://meshtastic.pt/getstarted). Galicia credentials must come from the local broker configuration/operator.

The service does not alter Meshtastic `ServiceEnvelope` bytes. Cross-preset or cross-PSK RF bridging is not implemented by this package; it requires a second radio and a separate RF adapter.
