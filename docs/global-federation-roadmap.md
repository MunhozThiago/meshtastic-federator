# Global Federation Roadmap

## Purpose

Turn the Galicia ↔ Portugal MQTT bridge into an open federation of independent communities. Each community retains control of its broker, channels, credentials, and RF downlink. The network is a graph of approved peer edges, not an uncontrolled `msh/#` firehose.

## Safety contract

- New peers start in `observe-only` mode.
- Downlink to RF is disabled unless separately approved per radio, channel, port number, node, rate, and airtime budget.
- Private channels, DMs, admin/configuration packets, retained mesh packets, and unknown port numbers are denied by default.
- Transparent forwarding preserves the original Meshtastic bytes; translated traffic receives a new identity and is labelled as translated.
- MQTT visibility is never presented as RF reachability.

## Federation metadata

Every accepted event should be explainable with:

```json
{
  "schema": "meshtastic-federation/0.1",
  "event_id": "sha256:...",
  "packet_id": 123,
  "payload_hash": "sha256:...",
  "origin_community": "galicia",
  "origin_gateway": "galicia-gw-01",
  "path": ["galicia-gw-01", "iberia-gw-01"],
  "ttl": 3,
  "transport": "mqtt",
  "rf_observed": false,
  "policy_class": "public-federation"
}
```

Raw Meshtastic topics remain authoritative for compatible peers. A separate `fed/` namespace carries policy, health, peer, and audit events.

## Routing algorithm

1. Authenticate the peer and validate topic/payload size.
2. Decode `ServiceEnvelope` where possible.
3. Deduplicate using packet ID plus payload hash.
4. Reject a packet whose origin/path contains this gateway.
5. Decrement federation TTL; never increase it.
6. Apply channel, port, node, geographic, privacy, and rate policies.
7. Forward only to explicitly approved peers other than the source.
8. Record policy decision and delivery result.

## Phases

### A — observe

Run MeshMonitor with Galicia and Portugal as separate read-only MQTT sources and keep the federator in observe mode. Compare topic, packet, node, source-health, and RF/MQTT provenance data.

### B — public-channel bridge

Enable one written public federation policy, one direction at a time. Test byte preservation, deduplication, loop prevention, and peer failure.

### C — three-community graph

Test line, hub-and-spoke, and triangle topologies. A packet must arrive once per destination, loops must terminate, and local traffic must continue when a peer is unavailable. The Docker lab includes a third simulated community for this phase.

### D — signed peering manifests

Add versioned operator-approved manifests containing peer identity, endpoint, policy, key fingerprint, expiry, and revocation state. Expired, revoked, or modified manifests fail closed.

### E — directory and operations

Publish non-sensitive peer capabilities and health. Add Prometheus metrics, audit export, peer suspension, credential rotation, and MeshMonitor source-health integration.

### F — RF pilots

Use separate radios for incompatible presets. Start with RF downlink disabled and a single controlled public channel. Never claim cross-preset RF federation with one radio.

## Global pilot acceptance criteria

- Galicia and Portugal use explicit peer policies rather than broad wildcards.
- A third community can join from an approved manifest.
- Origin, path, transport, policy, and delivery result are visible for every event.
- Duplicate and loop storms are bounded and observable.
- Downlink remains fail-closed.
- MeshMonitor is the operator view.
- Stopping federation does not stop local LoRa operation.
