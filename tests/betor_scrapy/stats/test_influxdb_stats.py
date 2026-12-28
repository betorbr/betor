from datetime import datetime
from types import SimpleNamespace
from typing import Any, List

import pytest
from scrapy.settings import Settings

from betor_scrapy.stats import influxdb_stats
from betor_scrapy.stats.influxdb_stats import InfluxDBStatsCollector


class FakeInfluxDBClient3:
    instances: List["FakeInfluxDBClient3"] = []

    def __init__(self, **kwargs: Any) -> None:
        self.kwargs = kwargs
        self.written: List[Any] = []
        FakeInfluxDBClient3.instances.append(self)

    def write(self, point: Any) -> None:
        self.written.append(point)


@pytest.fixture
def influx_client(monkeypatch: pytest.MonkeyPatch):
    FakeInfluxDBClient3.instances = []
    monkeypatch.setattr(influxdb_stats, "InfluxDBClient3", FakeInfluxDBClient3)
    return FakeInfluxDBClient3


def build_influx_collector(**settings: Any) -> InfluxDBStatsCollector:
    crawler = SimpleNamespace(
        settings=Settings(
            {
                "STATS_DUMP": False,
                "INFLUXDB_HOST": "http://influxdb:8181",
                "INFLUXDB_ORG": "betor",
                "INFLUXDB_DATABASE": "betor_stats",
                "INFLUXDB_TOKEN": "",
                "INFLUXDB_MEASUREMENT_NAME": "scrapy_stats",
                **settings,
            }
        ),
        spider=SimpleNamespace(name="sem-torrent"),
    )
    return InfluxDBStatsCollector(crawler)  # type: ignore[arg-type]


def test_influx_collector_writes_to_the_configured_host(influx_client: Any) -> None:
    collector = build_influx_collector()
    collector.set_stats({"downloader/request_count": 12})
    collector.close_spider()

    client = influx_client.instances[0]
    assert client.kwargs["host"] == "http://influxdb:8181"
    assert client.kwargs["database"] == "betor_stats"
    assert (
        client.written[0]
        .to_line_protocol()
        .startswith("scrapy_stats,spider_name=sem-torrent")
    )


def test_influx_collector_converts_datetime_fields_to_timestamps(
    influx_client: Any,
) -> None:
    collector = build_influx_collector()
    collector.set_stats(
        {
            "downloader/request_count": 12,
            "start_time": datetime(2026, 12, 27, 10, 0, 0),
        }
    )
    collector.close_spider()

    line = influx_client.instances[0].written[0].to_line_protocol()

    assert "downloader/request_count=12i" in line
    assert f"start_time={int(datetime(2026, 12, 27, 10, 0, 0).timestamp())}" in line
    assert "start_time=20" not in line


def test_influx_collector_skips_persist_without_spider(
    influx_client: Any, caplog: pytest.LogCaptureFixture
) -> None:
    collector = build_influx_collector()
    collector._crawler.spider = None

    with caplog.at_level("WARNING"):
        collector.set_stats({"downloader/request_count": 12})
        collector.close_spider()

    assert influx_client.instances[0].written == []
    assert "Skipping persist stats, spider not setted" in caplog.text
