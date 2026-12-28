from pathlib import Path

import pytest

from betor.settings import (
    FlareSolverrSettings,
    InfluxDBStatsCollectorSettings,
    OtelStatsCollectorSettings,
)


def test_otel_enabled_is_computed_from_the_metrics_endpoint() -> None:
    empty = OtelStatsCollectorSettings()
    with_endpoint = OtelStatsCollectorSettings(
        metrics_endpoint="http://collector:4318/v1/metrics"
    )

    assert empty.metrics_endpoint is None
    assert empty.enabled is False
    assert with_endpoint.enabled is True


def test_influx_enabled_is_computed_from_the_host() -> None:
    empty = InfluxDBStatsCollectorSettings()
    with_host = InfluxDBStatsCollectorSettings(host="http://influxdb:8181")

    assert empty.enabled is False
    assert with_host.enabled is True


def test_otel_headers_are_parsed_from_the_env(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(
        "OTEL_STATS_COLLECTOR_HEADERS", "Authorization=Bearer token,X-Scope=betor"
    )

    settings = OtelStatsCollectorSettings()

    assert settings.headers == {
        "Authorization": "Bearer token",
        "X-Scope": "betor",
    }


def test_otel_headers_parse(monkeypatch: pytest.MonkeyPatch) -> None:
    cases = [
        ("", None),
        ("key=value", {"key": "value"}),
        ("k1=v1, k2=v2 ", {"k1": "v1", "k2": "v2"}),
        ("k1=v1, , k2=v2", {"k1": "v1", "k2": "v2"}),
    ]

    for raw_headers, expected in cases:
        monkeypatch.setenv("OTEL_STATS_COLLECTOR_HEADERS", raw_headers)
        assert OtelStatsCollectorSettings().headers == expected


def test_flaresolverr_session_create_timeout_comes_from_the_env(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("FLARESOLVERR_SESSION_CREATE_TIMEOUT", "7")
    monkeypatch.chdir(tmp_path)

    settings = FlareSolverrSettings()

    assert settings.session_create_timeout == 7


def test_flaresolverr_session_create_timeout_defaults_to_sixty(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv("FLARESOLVERR_SESSION_CREATE_TIMEOUT", raising=False)
    monkeypatch.chdir(tmp_path)

    assert FlareSolverrSettings().session_create_timeout == 60


def test_flaresolverr_session_recovery_defaults(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    for name in (
        "FLARESOLVERR_SESSION_LIST_TIMEOUT",
        "FLARESOLVERR_SESSION_CREATE_ATTEMPTS",
        "FLARESOLVERR_SESSION_CREATE_RETRY_DELAY",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.chdir(tmp_path)

    settings = FlareSolverrSettings()

    assert settings.session_list_timeout == 15
    assert settings.session_create_attempts == 3
    assert settings.session_create_retry_delay == 2


def test_flaresolverr_defaults(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    for name in (
        "FLARESOLVERR_SESSION_PREFIX",
        "FLARESOLVERR_REDIS_CF_CLEARANCE_KEY",
        "FLARESOLVERR_MAX_SESSIONS",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.chdir(tmp_path)

    settings = FlareSolverrSettings()

    assert settings.session_prefix == "flaresolverr-extension:"
    assert settings.redis_cf_clearance_key == "flaresolverr:cf_clearance:{domain}"
    assert settings.max_sessions == 3


def test_flaresolverr_values_come_from_the_env(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("FLARESOLVERR_SESSION_PREFIX", "betor:")
    monkeypatch.setenv("FLARESOLVERR_REDIS_CF_CLEARANCE_KEY", "betor:cf:{domain}")
    monkeypatch.setenv("FLARESOLVERR_MAX_SESSIONS", "1")
    monkeypatch.chdir(tmp_path)

    settings = FlareSolverrSettings()

    assert settings.session_prefix == "betor:"
    assert settings.redis_cf_clearance_key == "betor:cf:{domain}"
    assert settings.max_sessions == 1
