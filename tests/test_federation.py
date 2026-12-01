import pytest

from federator.federation import FederationEvent


def test_federation_event_round_trip_and_path_ttl():
    event = FederationEvent.create("gw-a", "msh/EU_868/2/e/Test/!a1b2c3d4", b"payload", 3)
    decoded = FederationEvent.decode(event.encode())
    next_event = decoded.next("gw-b")
    assert next_event is not None
    assert next_event.path == ("gw-a", "gw-b")
    assert next_event.ttl == 2
    assert next_event.next("gw-a") is None
    assert next_event.next("gw-b") is None


def test_federation_event_rejects_bad_schema():
    with pytest.raises(ValueError):
        FederationEvent.decode(b'{"schema":"wrong"}')
