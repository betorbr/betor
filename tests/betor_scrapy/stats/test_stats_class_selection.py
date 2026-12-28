import importlib
from typing import Any, Iterator

import pytest

import betor.settings
import betor_scrapy.settings

ENV_VARS = (
    "OTEL_STATS_COLLECTOR_ENDPOINT",
    "OTEL_STATS_COLLECTOR_METRICS_ENDPOINT",
    "OTEL_STATS_COLLECTOR_SERVICE_NAME",
    "OTEL_STATS_COLLECTOR_TIMEOUT",
    "OTEL_STATS_COLLECTOR_FLUSH_TIMEOUT_MILLIS",
    "INFLUXDB_STATS_COLLECTOR_HOST",
)


def reload_with_env(monkeypatch: pytest.MonkeyPatch, **env: str) -> Any:
    for name in ENV_VARS:
        monkeypatch.delenv(name, raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    importlib.reload(betor.settings)
    return importlib.reload(betor_scrapy.settings)


@pytest.fixture(autouse=True)
def restore_settings(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    yield
    for name in ENV_VARS:
        monkeypatch.delenv(name, raising=False)
    importlib.reload(betor.settings)
    importlib.reload(betor_scrapy.settings)


@pytest.mark.parametrize(
    "env, expected",
    [
        (
            {"OTEL_STATS_COLLECTOR_ENDPOINT": "http://collector:4318"},
            "betor_scrapy.stats.OpenTelemetryStatsCollector",
        ),
        (
            {
                "OTEL_STATS_COLLECTOR_ENDPOINT": "http://collector:4318",
                "INFLUXDB_STATS_COLLECTOR_HOST": "http://influxdb:8181",
            },
            "betor_scrapy.stats.OpenTelemetryStatsCollector",
        ),
        (
            {"OTEL_STATS_COLLECTOR_METRICS_ENDPOINT": "http://metrics:4318"},
            "betor_scrapy.stats.OpenTelemetryStatsCollector",
        ),
        (
            {"INFLUXDB_STATS_COLLECTOR_HOST": "http://influxdb:8181"},
            "betor_scrapy.stats.InfluxDBStatsCollector",
        ),
        ({}, "scrapy.statscollectors.MemoryStatsCollector"),
    ],
)
def test_stats_class_respects_the_collector_precedence(
    monkeypatch: pytest.MonkeyPatch, env: Any, expected: str
) -> None:
    settings = reload_with_env(monkeypatch, **env)

    assert settings.STATS_CLASS == expected


def test_otel_settings_reach_the_scrapy_settings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = reload_with_env(
        monkeypatch,
        OTEL_STATS_COLLECTOR_ENDPOINT="http://collector:4318",
        OTEL_STATS_COLLECTOR_METRICS_ENDPOINT="http://metrics:4318",
        OTEL_STATS_COLLECTOR_SERVICE_NAME="betor-scrapy",
    )

    assert settings.OTEL_STATS_COLLECTOR_ENDPOINT == "http://collector:4318"
    assert settings.OTEL_STATS_COLLECTOR_METRICS_ENDPOINT == "http://metrics:4318"
    assert settings.OTEL_STATS_COLLECTOR_SERVICE_NAME == "betor-scrapy"
    assert settings.OTEL_STATS_COLLECTOR_TIMEOUT == 30
    assert settings.OTEL_STATS_COLLECTOR_FLUSH_TIMEOUT_MILLIS == 3000


def test_service_name_has_a_default(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = reload_with_env(monkeypatch)

    assert settings.OTEL_STATS_COLLECTOR_SERVICE_NAME == "betor-scrapy"
    assert settings.OTEL_STATS_COLLECTOR_ENDPOINT is None


def test_otel_enabled_is_computed_from_the_endpoints() -> None:
    from importlib import reload

    import betor.settings

    reload(betor.settings)
    settings_module = betor.settings

    empty = settings_module.OtelStatsCollectorSettings()
    only_endpoint = settings_module.OtelStatsCollectorSettings(
        endpoint="http://collector:4318"
    )
    only_metrics_endpoint = settings_module.OtelStatsCollectorSettings(
        metrics_endpoint="http://metrics:4318"
    )

    assert empty.enabled is False
    assert only_endpoint.enabled is True
    assert only_metrics_endpoint.enabled is True


def test_influx_enabled_is_computed_from_the_host() -> None:
    from importlib import reload

    import betor.settings

    reload(betor.settings)
    settings_module = betor.settings

    empty = settings_module.InfluxDBStatsCollectorSettings()
    with_host = settings_module.InfluxDBStatsCollectorSettings(
        host="http://influxdb:8181"
    )

    assert empty.enabled is False
    assert with_host.enabled is True
