import importlib
from typing import Any, Iterator

import pytest

import betor.settings
import betor_scrapy.settings

ENV_VARS = (
    "OTEL_EXPORTER_OTLP_ENDPOINT",
    "OTEL_EXPORTER_OTLP_METRICS_ENDPOINT",
    "OTEL_SERVICE_NAME",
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
            {"OTEL_EXPORTER_OTLP_ENDPOINT": "http://collector:4318"},
            "betor_scrapy.stats.OpenTelemetryStatsCollector",
        ),
        (
            {
                "OTEL_EXPORTER_OTLP_ENDPOINT": "http://collector:4318",
                "INFLUXDB_STATS_COLLECTOR_HOST": "http://influxdb:8181",
            },
            "betor_scrapy.stats.OpenTelemetryStatsCollector",
        ),
        (
            {"OTEL_EXPORTER_OTLP_METRICS_ENDPOINT": "http://metrics:4318"},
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


def test_otel_variables_reach_the_scrapy_settings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = reload_with_env(
        monkeypatch,
        OTEL_EXPORTER_OTLP_ENDPOINT="http://collector:4318",
        OTEL_EXPORTER_OTLP_METRICS_ENDPOINT="http://metrics:4318",
        OTEL_SERVICE_NAME="betor-scrapy",
    )

    assert settings.OTEL_EXPORTER_OTLP_ENDPOINT == "http://collector:4318"
    assert settings.OTEL_EXPORTER_OTLP_METRICS_ENDPOINT == "http://metrics:4318"
    assert settings.OTEL_SERVICE_NAME == "betor-scrapy"


def test_service_name_has_a_default(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = reload_with_env(monkeypatch)

    assert settings.OTEL_SERVICE_NAME == "betor-scrapy"
    assert settings.OTEL_EXPORTER_OTLP_ENDPOINT is None
