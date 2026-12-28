import pathlib
import subprocess
import time
from types import SimpleNamespace
from typing import Any, Iterator, Optional

import httpx
import pytest
from scrapy.settings import Settings

from betor_scrapy.stats.opentelemetry_stats import OpenTelemetryStatsCollector

ROOT = pathlib.Path(__file__).resolve().parents[1]
PROJECT = "betor-otel-acceptance"
PROMETHEUS_URL = "http://localhost:9090"
GRAFANA_URL = "http://localhost:3000"
COLLECTOR_ENDPOINT = "http://localhost:4318"


def compose(*args: str) -> None:
    subprocess.run(
        [
            "docker-compose",
            "-p",
            PROJECT,
            "-f",
            "docker-compose.otel.yml",
            *args,
        ],
        check=True,
        cwd=ROOT,
        capture_output=True,
    )


@pytest.fixture(scope="module")
def monitoring_stack() -> Iterator[None]:
    compose("up", "-d", "--wait", "otel-collector", "prometheus", "grafana")
    try:
        yield
    finally:
        compose("down", "-v")


def collect_stats(spider_name: str) -> None:
    crawler = SimpleNamespace(
        settings=Settings(
            {
                "STATS_DUMP": False,
                "OTEL_EXPORTER_OTLP_ENDPOINT": COLLECTOR_ENDPOINT,
                "OTEL_SERVICE_NAME": "betor-scrapy",
            }
        ),
        spider=SimpleNamespace(name=spider_name),
    )
    collector = OpenTelemetryStatsCollector(crawler)  # type: ignore[arg-type]
    collector.set_stats(
        {
            "downloader/request_count": 12,
            "downloader/response_status_count/200": 12,
            "httpcache/hit": 3,
            "item_scraped_count": 9,
            "finish_reason": "finished",
            "elapsed_time_seconds": 42.7,
        }
    )
    collector.close_spider()
    collector.provider.shutdown()


def query_prometheus(query: str) -> Any:
    response = httpx.get(
        f"{PROMETHEUS_URL}/api/v1/query", params={"query": query}, timeout=10
    )
    response.raise_for_status()
    return response.json()["data"]["result"]


def wait_for_metric(query: str, timeout: float = 120) -> Any:
    deadline = time.monotonic() + timeout
    last_error: Optional[Exception] = None
    while time.monotonic() < deadline:
        try:
            result = query_prometheus(query)
        except httpx.HTTPError as error:
            last_error = error
            time.sleep(3)
            continue
        if result:
            return result
        time.sleep(3)
    if last_error is not None:
        raise last_error
    return []


def test_otel_stack_receives_the_scrapy_stats(monitoring_stack: None) -> None:
    collect_stats("sem-torrent")

    result = wait_for_metric(
        'scrapy_stats_downloader_request_count_total{spider_name="sem-torrent"}'
    )

    assert result, "prometheus never scraped the metric from the collector"
    assert result[0]["metric"]["spider_name"] == "sem-torrent"
    assert result[0]["metric"]["job"] == "scrapy"
    assert result[0]["metric"]["exported_job"] == "betor-scrapy"
    assert float(result[0]["value"][1]) == 12


def test_otel_stack_exposes_every_mapped_metric(monitoring_stack: None) -> None:
    collect_stats("bludv")

    counts = wait_for_metric('scrapy_stats_httpcache_hit_total{spider_name="bludv"}')
    scraped = wait_for_metric(
        'scrapy_stats_item_scraped_count_total{spider_name="bludv"}'
    )
    statuses = wait_for_metric(
        'scrapy_stats_downloader_response_status_count_total{status="200",'
        'spider_name="bludv"}'
    )
    histogram = wait_for_metric(
        'scrapy_stats_elapsed_time_seconds_count{spider_name="bludv"}'
    )

    assert float(counts[0]["value"][1]) == 3
    assert float(scraped[0]["value"][1]) == 9
    assert float(statuses[0]["value"][1]) == 12
    assert float(histogram[0]["value"][1]) == 1


def test_grafana_serves_the_provisioned_prometheus_datasource(
    monitoring_stack: None,
) -> None:
    response = None
    for _ in range(20):
        try:
            response = httpx.get(
                f"{GRAFANA_URL}/api/datasources",
                auth=("admin", "betor"),
                timeout=10,
            )
            response.raise_for_status()
            break
        except httpx.HTTPError:
            time.sleep(3)
    assert response is not None

    datasources = response.json()

    assert [
        (datasource["name"], datasource["type"], datasource["url"])
        for datasource in datasources
    ] == [("Prometheus", "prometheus", "http://prometheus:9090")]
