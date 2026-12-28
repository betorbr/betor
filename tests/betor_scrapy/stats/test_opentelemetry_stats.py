from datetime import datetime
from types import SimpleNamespace
from typing import Any, Dict, List, Optional

import pytest
from opentelemetry.sdk.metrics.export import (
    MetricExporter,
    MetricExportResult,
    MetricsData,
)
from scrapy.settings import Settings

from betor_scrapy.stats import opentelemetry_stats
from betor_scrapy.stats.opentelemetry_stats import (
    DEFAULT_FLUSH_TIMEOUT_MILLIS,
    ELAPSED_TIME_BUCKETS,
    OpenTelemetryStatsCollector,
    parse_headers,
    resolve_metrics_endpoint,
)


class FakeExporter(MetricExporter):
    instances: List["FakeExporter"] = []

    def __init__(
        self,
        endpoint: Optional[str] = None,
        headers: Optional[Dict[str, str]] = None,
        **kwargs: Any,
    ) -> None:
        super().__init__()
        self.endpoint = endpoint
        self.headers = headers
        self.timeout = kwargs.get("timeout")
        self.exported: List[MetricsData] = []
        self.export_calls = 0
        self.error: Optional[Exception] = None
        FakeExporter.instances.append(self)

    def export(
        self,
        metrics_data: MetricsData,
        timeout_millis: float = 10_000,
        **kwargs: Any,
    ) -> MetricExportResult:
        self.export_calls += 1
        if self.error is not None:
            raise self.error
        self.exported.append(metrics_data)
        return MetricExportResult.SUCCESS

    def force_flush(self, timeout_millis: float = 30_000, **kwargs: Any) -> bool:
        return True

    def shutdown(self, timeout_millis: float = 30_000, **kwargs: Any) -> None:
        return None


@pytest.fixture
def exporters(monkeypatch: pytest.MonkeyPatch):
    FakeExporter.instances = []
    monkeypatch.setattr(opentelemetry_stats, "OTLPMetricExporter", FakeExporter)
    return FakeExporter


def build_collector(spider_name: Optional[str] = "sem-torrent", **settings: Any):
    crawler = SimpleNamespace(
        settings=Settings({"STATS_DUMP": False, **settings}),
        spider=SimpleNamespace(name=spider_name) if spider_name else None,
    )
    return OpenTelemetryStatsCollector(crawler)  # type: ignore[arg-type]


def persist(collector: OpenTelemetryStatsCollector, stats: Dict[str, Any]) -> None:
    collector.set_stats(stats)
    collector.close_spider()


def data_points(exporter: "FakeExporter") -> Dict[str, List[Any]]:
    collected: Dict[str, List[Any]] = {}
    for metrics_data in exporter.exported:
        for resource_metrics in metrics_data.resource_metrics:
            for scope_metrics in resource_metrics.scope_metrics:
                for metric in scope_metrics.metrics:
                    collected.setdefault(metric.name, []).extend(
                        metric.data.data_points
                    )
    return collected


def only_point(exporter: "FakeExporter", name: str) -> Any:
    points = data_points(exporter)[name]
    assert len(points) == 1
    return points[0]


def test_request_count_is_exported_with_the_spider_name(exporters: Any) -> None:
    collector = build_collector()
    persist(collector, {"downloader/request_count": 12})

    point = only_point(exporters.instances[0], "scrapy_stats_downloader_request_count")
    assert point.value == 12
    assert dict(point.attributes) == {"spider_name": "sem-torrent"}


def test_request_method_count_uses_the_method_label(exporters: Any) -> None:
    collector = build_collector()
    persist(
        collector,
        {
            "downloader/request_method_count/GET": 7,
            "downloader/request_method_count/POST": 2,
        },
    )

    points = data_points(exporters.instances[0])[
        "scrapy_stats_downloader_request_method_count"
    ]
    assert sorted(
        (dict(point.attributes)["method"], point.value) for point in points
    ) == [
        ("GET", 7),
        ("POST", 2),
    ]


def test_response_status_count_uses_a_string_status_label(exporters: Any) -> None:
    collector = build_collector()
    persist(
        collector,
        {
            "downloader/response_status_count/200": 5,
            "downloader/response_status_count/404": 1,
        },
    )

    points = data_points(exporters.instances[0])[
        "scrapy_stats_downloader_response_status_count"
    ]
    assert sorted(
        (dict(point.attributes)["status"], point.value) for point in points
    ) == [
        ("200", 5),
        ("404", 1),
    ]
    assert all(isinstance(dict(point.attributes)["status"], str) for point in points)


def test_elapsed_time_is_exported_as_a_histogram_in_seconds(exporters: Any) -> None:
    collector = build_collector()
    persist(collector, {"elapsed_time_seconds": 42.7})

    exporter = exporters.instances[0]
    point = only_point(exporter, "scrapy_stats_elapsed_time_seconds")
    assert point.sum == pytest.approx(42.7)
    assert point.count == 1
    assert point.explicit_bounds == tuple(ELAPSED_TIME_BUCKETS)
    assert dict(point.attributes) == {"spider_name": "sem-torrent"}
    metric = exporter.exported[0].resource_metrics[0].scope_metrics[0].metrics[0]
    assert metric.unit == "s"


def test_finish_reason_is_exported_as_an_info_gauge(exporters: Any) -> None:
    collector = build_collector()
    persist(collector, {"finish_reason": "closespider_itemcount"})

    point = only_point(exporters.instances[0], "scrapy_stats_finish_reason")
    assert point.value == 1
    assert dict(point.attributes) == {
        "spider_name": "sem-torrent",
        "finish_reason": "closespider_itemcount",
    }


def test_httpcache_and_item_stats_are_exported(exporters: Any) -> None:
    collector = build_collector()
    persist(
        collector,
        {
            "httpcache/firsthand": 3,
            "httpcache/hit": 2,
            "httpcache/miss": 1,
            "httpcache/store": 4,
            "item_scraped_count": 9,
            "downloader/response_count": 6,
        },
    )

    exported = data_points(exporters.instances[0])
    assert {
        "scrapy_stats_httpcache_firsthand": 3,
        "scrapy_stats_httpcache_hit": 2,
        "scrapy_stats_httpcache_miss": 1,
        "scrapy_stats_httpcache_store": 4,
        "scrapy_stats_item_scraped_count": 9,
        "scrapy_stats_downloader_response_count": 6,
    } == {name: points[0].value for name, points in exported.items()}


def test_absent_stat_does_not_produce_a_metric(exporters: Any) -> None:
    collector = build_collector()
    persist(collector, {"item_scraped_count": 1})

    exported = data_points(exporters.instances[0])
    assert "scrapy_stats_httpcache_hit" not in exported
    assert list(exported) == ["scrapy_stats_item_scraped_count"]


def test_stats_outside_the_mapping_are_not_exported(exporters: Any) -> None:
    unmapped_stats: List[Dict[str, Any]] = [
        {"scheduler/enqueued": 3},
        {"start_time": datetime(2026, 12, 27, 10, 0, 0)},
        {"log_count/ERROR": 1},
        {"robotstxt/robotstxt_good": True},
    ]

    for stats in unmapped_stats:
        collector = build_collector()
        persist(collector, stats)
        assert data_points(exporters.instances[-1]) == {}


def test_missing_spider_skips_persist(
    exporters: Any, caplog: pytest.LogCaptureFixture
) -> None:
    collector = build_collector(spider_name=None)

    with caplog.at_level("WARNING"):
        persist(collector, {"downloader/request_count": 1})

    assert exporters.instances[0].export_calls == 0
    assert "Skipping persist stats, spider not setted" in caplog.text


def test_non_numeric_value_is_skipped_and_the_rest_is_exported(
    exporters: Any, caplog: pytest.LogCaptureFixture
) -> None:
    collector = build_collector()

    with caplog.at_level("WARNING"):
        persist(collector, {"item_scraped_count": "3", "httpcache/hit": 2})

    exported = data_points(exporters.instances[0])
    assert "scrapy_stats_item_scraped_count" not in exported
    assert exported["scrapy_stats_httpcache_hit"][0].value == 2
    assert "item_scraped_count" in caplog.text


def test_zero_is_exported(exporters: Any) -> None:
    collector = build_collector()
    persist(collector, {"item_scraped_count": 0})

    assert (
        only_point(exporters.instances[0], "scrapy_stats_item_scraped_count").value == 0
    )


def test_close_spider_flushes_the_provider(
    exporters: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    collector = build_collector()
    flushes: List[Any] = []
    real_force_flush = collector.provider.force_flush

    def spy(timeout_millis: Any = None, *args: Any, **kwargs: Any) -> bool:
        flushes.append(timeout_millis)
        return real_force_flush(timeout_millis=timeout_millis)

    monkeypatch.setattr(collector.provider, "force_flush", spy)
    collector.set_stats({"downloader/request_count": 3})
    collector.close_spider()

    exporter = exporters.instances[0]
    assert flushes == [DEFAULT_FLUSH_TIMEOUT_MILLIS]
    assert only_point(exporter, "scrapy_stats_downloader_request_count").value == 3


def test_flush_timeout_comes_from_the_collector_settings(
    exporters: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    collector = build_collector(OTEL_STATS_COLLECTOR_FLUSH_TIMEOUT_MILLIS=750)
    flushes: List[Any] = []
    real_force_flush = collector.provider.force_flush

    def spy(timeout_millis: Any = None, *args: Any, **kwargs: Any) -> bool:
        flushes.append(timeout_millis)
        return real_force_flush(timeout_millis=timeout_millis)

    monkeypatch.setattr(collector.provider, "force_flush", spy)
    collector.set_stats({"downloader/request_count": 1})
    collector.close_spider()

    assert flushes == [750]


def test_exporter_failure_does_not_break_close_spider(exporters: Any) -> None:
    collector = build_collector()
    collector.set_stats({"downloader/request_count": 1})
    exporters.instances[0].error = RuntimeError("collector is down")
    exporters.instances[0].export_calls = 0

    collector.close_spider()

    assert exporters.instances[0].export_calls == 1
    exporters.instances[0].error = None


def test_service_name_comes_from_the_environment(exporters: Any) -> None:
    collector = build_collector(OTEL_STATS_COLLECTOR_SERVICE_NAME="betor-scrapy")
    persist(collector, {"downloader/request_count": 1})

    metrics_data = exporters.instances[0].exported[0]
    assert metrics_data.resource_metrics[0].resource.attributes["service.name"] == (
        "betor-scrapy"
    )


def test_two_spiders_do_not_mix_values(exporters: Any) -> None:
    first = build_collector(spider_name="sem-torrent")
    second = build_collector(spider_name="bludv")

    persist(first, {"downloader/request_count": 12})
    persist(second, {"downloader/request_count": 4})

    first_exporter, second_exporter = exporters.instances
    first_point = only_point(first_exporter, "scrapy_stats_downloader_request_count")
    second_point = only_point(second_exporter, "scrapy_stats_downloader_request_count")
    assert first_point.value == 12
    assert dict(first_point.attributes) == {"spider_name": "sem-torrent"}
    assert second_point.value == 4
    assert dict(second_point.attributes) == {"spider_name": "bludv"}


def test_metrics_endpoint_comes_from_the_collector_settings(exporters: Any) -> None:
    build_collector(
        OTEL_STATS_COLLECTOR_ENDPOINT="http://collector:4318",
        OTEL_STATS_COLLECTOR_METRICS_ENDPOINT="http://metrics:4318",
        OTEL_STATS_COLLECTOR_HEADERS="Authorization=Bearer token,X-Scope=betor",
    )

    exporter = exporters.instances[0]
    assert exporter.endpoint == "http://metrics:4318/v1/metrics"
    assert exporter.headers == {"Authorization": "Bearer token", "X-Scope": "betor"}
    assert exporter.timeout == 30


def test_resolve_metrics_endpoint() -> None:
    cases = [
        ("http://collector:4318", None, "http://collector:4318/v1/metrics"),
        (None, "http://metrics:4318", "http://metrics:4318/v1/metrics"),
        (None, None, "http://localhost:4318/v1/metrics"),
        (None, "http://metrics:4318/v1/metrics", "http://metrics:4318/v1/metrics"),
    ]

    for endpoint, metrics_endpoint, expected in cases:
        assert resolve_metrics_endpoint(endpoint, metrics_endpoint) == expected


def test_parse_headers() -> None:
    cases = [
        (None, None),
        ("", None),
        ("key=value", {"key": "value"}),
        ("k1=v1, k2=v2 ", {"k1": "v1", "k2": "v2"}),
    ]

    for raw_headers, expected in cases:
        assert parse_headers(raw_headers) == expected
