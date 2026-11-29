from federator.simulator import FakeBrokerNetwork, FakePeer


def test_fake_brokers_forward_only_to_selected_peers():
    galicia = FakePeer("galicia")
    portugal = FakePeer("portugal")
    network = FakeBrokerNetwork([galicia, portugal])
    network.relay("galicia", "msh/EU_868/2/e/Iberia/!a", b"packet", {"portugal"})
    assert portugal.received == [("msh/EU_868/2/e/Iberia/!a", b"packet")]
    assert galicia.received == []
