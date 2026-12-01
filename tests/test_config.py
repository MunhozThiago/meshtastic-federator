import pytest

from federator.config import ConfigError, validate


def base(mode="observe"):
    return {"gateway_id": "gw", "mode": mode, "peers": {
        "galicia": {"url": "mqtt://localhost:1883", "topics": ["msh/EU_868/2/e/+/+"]}
    }}


def test_config_requires_explicit_topic_allowlist():
    cfg = base()
    cfg["peers"]["galicia"]["topics"] = []
    with pytest.raises(ConfigError, match="topic allowlist"):
        validate(cfg)


def test_config_rejects_rf_downlink_until_adapter_exists():
    cfg = base("bridge")
    cfg["peers"]["galicia"]["allow_downlink"] = True
    with pytest.raises(ConfigError, match="downlink"):
        validate(cfg)


def test_config_accepts_tls_peer():
    cfg = base()
    cfg["peers"]["galicia"]["url"] = "mqtts://broker.example:8883"
    assert validate(cfg)["gateway_id"] == "gw"
