import pytest

from betor.settings import (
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
