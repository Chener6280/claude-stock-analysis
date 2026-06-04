from __future__ import annotations

from contextlib import contextmanager
import os
from typing import Iterator, Optional

import requests

PROXY_ENV_VARS = (
    "HTTP_PROXY",
    "HTTPS_PROXY",
    "ALL_PROXY",
    "NO_PROXY",
    "http_proxy",
    "https_proxy",
    "all_proxy",
    "no_proxy",
)


def bool_from_env(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def int_from_env(name: str, default: int) -> int:
    value = os.getenv(name)
    if value is None:
        return default
    try:
        return int(value)
    except ValueError:
        return default


def use_system_proxy_default(override: Optional[bool] = None) -> bool:
    if override is not None:
        return override
    return bool_from_env("ASTOCK_USE_SYSTEM_PROXY", default=False)


def default_timeout(override: Optional[int] = None) -> int:
    if override is not None:
        return override
    return int_from_env("ASTOCK_HTTP_TIMEOUT", default=10)


def default_retries() -> int:
    return max(1, int_from_env("ASTOCK_HTTP_RETRIES", default=2))


def create_session(use_system_proxy: Optional[bool] = None) -> requests.Session:
    session = requests.Session()
    session.trust_env = use_system_proxy_default(use_system_proxy)
    proxy_url = os.getenv("ASTOCK_PROXY_URL")
    if session.trust_env and proxy_url:
        session.proxies.update({"http": proxy_url, "https": proxy_url})
    return session


def get(
    url: str,
    *,
    params: Optional[dict[str, object]] = None,
    timeout: Optional[int] = None,
    use_system_proxy: Optional[bool] = None,
) -> requests.Response:
    last_exc: Optional[Exception] = None
    for _ in range(default_retries()):
        try:
            response = create_session(use_system_proxy).get(
                url,
                params=params,
                timeout=default_timeout(timeout),
            )
            response.raise_for_status()
            return response
        except Exception as exc:
            last_exc = exc
    assert last_exc is not None
    raise last_exc


@contextmanager
def proxy_env(use_system_proxy: Optional[bool] = None) -> Iterator[None]:
    """Temporarily hide proxy env vars for libraries such as akshare.

    requests itself can disable env proxies with Session.trust_env=False, but
    third-party data libraries often call requests directly. This context makes
    their calls follow the same domestic-data default.
    """
    if use_system_proxy_default(use_system_proxy):
        yield
        return

    saved = {key: os.environ.get(key) for key in PROXY_ENV_VARS}
    original_merge_environment_settings = requests.sessions.Session.merge_environment_settings

    def merge_without_proxy(self, url, proxies, stream, verify, cert):  # type: ignore[no-untyped-def]
        settings = original_merge_environment_settings(self, url, {}, stream, verify, cert)
        settings["proxies"] = {}
        return settings

    for key in PROXY_ENV_VARS:
        os.environ.pop(key, None)
    requests.sessions.Session.merge_environment_settings = merge_without_proxy
    try:
        yield
    finally:
        requests.sessions.Session.merge_environment_settings = original_merge_environment_settings
        for key, value in saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
