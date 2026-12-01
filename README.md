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
- A three-community local lab profile for star-topology testing

Current federation boundary:

The current service is safe for a single bridge gateway connecting multiple
brokers. It is not yet a safe multi-gateway global federation protocol: raw
`msh/...` packets do not carry a federation path or TTL between independent
gateways. Do not connect multiple independent federators bidirectionally until
the `fed/` metadata transport and signed peering policy described in
`docs/global-federation-roadmap.md` are implemented.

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

## Local live federation lab

Docker Desktop is enough to run two isolated Mosquitto brokers, two simulated
Meshtastic communities, the federator, and a browser dashboard:

```powershell
docker compose up --build
Start-Process http://localhost:8088
```

The dashboard shows the packet trace and a topology view. The simulators publish
valid Meshtastic `ServiceEnvelope` protobufs into separate local brokers. The
three-community profile forwards accepted packets from one gateway to the other
brokers and drops returning copies as duplicates. This exercises the current
single-gateway behavior without transmitting anything over LoRa or publishing
to community infrastructure.

Stop it with:

```powershell
docker compose down
```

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

## Production deployment

Use `docker-compose.production.yml` with a private `.env` file and a reviewed
`config.yaml`. Bootstrap from the templates with:

```powershell
Copy-Item .env.example .env
Copy-Item config.example.yaml config.yaml
docker compose -f docker-compose.production.yml config --quiet
docker compose -f docker-compose.production.yml up -d --build
```

Replace every `.env` placeholder before starting. The image runs as a non-root user, stores state in a named
volume, exposes health and readiness endpoints, and binds its management ports
to loopback by default. Put HTTPS authentication and external access in a
reverse proxy. Keep `mode: observe` until the peer operators approve a written
public-channel policy.

For gateway-to-gateway federation, set a peer's `transport` to `federation`.
That uses the `fed/v1/forward/<event-id>` envelope with origin, path, payload
hash identity, and a decreasing TTL. Raw `msh/...` forwarding is intended only
for a single approved bridge gateway.
