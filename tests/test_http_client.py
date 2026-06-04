import os

from astock_pipeline.http_client import create_session, proxy_env


def test_create_session_bypasses_system_proxy_by_default(monkeypatch):
    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:7890")
    monkeypatch.delenv("ASTOCK_USE_SYSTEM_PROXY", raising=False)

    session = create_session()

    assert session.trust_env is False


def test_create_session_can_use_system_proxy(monkeypatch):
    monkeypatch.setenv("ASTOCK_USE_SYSTEM_PROXY", "1")

    session = create_session()

    assert session.trust_env is True


def test_proxy_env_temporarily_removes_proxy_vars(monkeypatch):
    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:7890")
    monkeypatch.setenv("ALL_PROXY", "socks5://127.0.0.1:7891")

    with proxy_env(use_system_proxy=False):
        assert "HTTPS_PROXY" not in os.environ
        assert "ALL_PROXY" not in os.environ

    assert os.environ["HTTPS_PROXY"] == "http://127.0.0.1:7890"
    assert os.environ["ALL_PROXY"] == "socks5://127.0.0.1:7891"
