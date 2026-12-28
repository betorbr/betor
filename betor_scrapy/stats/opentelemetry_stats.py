import logging
from typing import Any, Dict, Iterator, NamedTuple, Optional, Tuple

from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter
from opentelemetry.metrics import Meter
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.resources import SERVICE_NAME, Resource
from scrapy.crawler import Crawler
from scrapy.statscollectors import StatsCollector, StatsT

logger = logging.getLogger(__name__)

METRIC_PREFIX = "scrapy_stats"
EXPORT_INTERVAL_MILLIS = 60 * 1000
ELAPSED_TIME_BUCKETS = (5, 15, 30, 60, 120, 300, 600, 1800, 3600)

COUNTER = "counter"
GAUGE = "gauge"
HISTOGRAM = "histogram"


class StatSpec(NamedTuple):
    stat: str
    metric: str
    instrument: str
    unit: str = "1"
    label: Optional[str] = None
    label_from_value: bool = False


STAT_SPECS: Tuple[StatSpec, ...] = (
    StatSpec(
        "downloader/request_count",
        f"{METRIC_PREFIX}_downloader_request_count",
        COUNTER,
    ),
    StatSpec(
        "downloader/request_method_count/",
        f"{METRIC_PREFIX}_downloader_request_method_count",
        COUNTER,
        label="method",
    ),
    StatSpec(
        "downloader/response_count",
        f"{METRIC_PREFIX}_downloader_response_count",
        COUNTER,
    ),
    StatSpec(
        "downloader/response_status_count/",
        f"{METRIC_PREFIX}_downloader_response_status_count",
        COUNTER,
        label="status",
    ),
    StatSpec(
        "elapsed_time_seconds",
        f"{METRIC_PREFIX}_elapsed_time_seconds",
        HISTOGRAM,
        unit="s",
    ),
    StatSpec(
        "finish_reason",
        f"{METRIC_PREFIX}_finish_reason",
        GAUGE,
        label="finish_reason",
        label_from_value=True,
    ),
    StatSpec("httpcache/firsthand", f"{METRIC_PREFIX}_httpcache_firsthand", COUNTER),
    StatSpec("httpcache/hit", f"{METRIC_PREFIX}_httpcache_hit", COUNTER),
    StatSpec("httpcache/miss", f"{METRIC_PREFIX}_httpcache_miss", COUNTER),
    StatSpec("httpcache/store", f"{METRIC_PREFIX}_httpcache_store", COUNTER),
    StatSpec(
        "item_scraped_count",
        f"{METRIC_PREFIX}_item_scraped_count",
        COUNTER,
    ),
    StatSpec(
        "flaresolverr/session_create/count",
        f"{METRIC_PREFIX}_flaresolverr_session_create_count",
        COUNTER,
    ),
    StatSpec(
        "flaresolverr/session_create/failed_count",
        f"{METRIC_PREFIX}_flaresolverr_session_create_failed_count",
        COUNTER,
    ),
    StatSpec(
        "flaresolverr/session_create/timeout_count",
        f"{METRIC_PREFIX}_flaresolverr_session_create_timeout_count",
        COUNTER,
    ),
    StatSpec(
        "flaresolverr/session_available",
        f"{METRIC_PREFIX}_flaresolverr_session_available",
        GAUGE,
    ),
    StatSpec(
        "flaresolverr/session_create_time_seconds",
        f"{METRIC_PREFIX}_flaresolverr_session_create_time_seconds",
        GAUGE,
        unit="s",
    ),
)


def is_numeric(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


class OpenTelemetryStatsCollector(StatsCollector):
    def __init__(self, crawler: Crawler) -> None:
        super().__init__(crawler)
        self.spider = None
        settings = self._crawler.settings
        service_name = settings.get("OTEL_STATS_COLLECTOR_SERVICE_NAME")
        self.exporter = OTLPMetricExporter(
            endpoint=settings.get("OTEL_STATS_COLLECTOR_METRICS_ENDPOINT"),
            headers=settings.get("OTEL_STATS_COLLECTOR_HEADERS"),
            timeout=settings.getint("OTEL_STATS_COLLECTOR_TIMEOUT"),
        )
        self.reader = PeriodicExportingMetricReader(
            self.exporter, export_interval_millis=EXPORT_INTERVAL_MILLIS
        )
        self.provider = MeterProvider(
            metric_readers=[self.reader],
            resource=Resource.create({SERVICE_NAME: service_name}),
        )
        self.meter: Meter = self.provider.get_meter("betor_scrapy")
        self._instruments: Dict[str, Any] = {}

    def _get_instrument(self, spec: StatSpec) -> Any:
        instrument = self._instruments.get(spec.metric)
        if instrument is not None:
            return instrument
        if spec.instrument == COUNTER:
            instrument = self.meter.create_counter(spec.metric, unit=spec.unit)
        elif spec.instrument == GAUGE:
            instrument = self.meter.create_gauge(spec.metric, unit=spec.unit)
        else:
            instrument = self.meter.create_histogram(
                spec.metric,
                unit=spec.unit,
                explicit_bucket_boundaries_advisory=ELAPSED_TIME_BUCKETS,
            )
        self._instruments[spec.metric] = instrument
        return instrument

    def _iter_observations(
        self, stats: StatsT
    ) -> Iterator[Tuple[StatSpec, Any, Dict[str, str]]]:
        for spec in STAT_SPECS:
            if spec.label is None:
                if spec.stat not in stats:
                    continue
                value = stats[spec.stat]
                if not is_numeric(value):
                    logger.warning(
                        "Skipping stat %s: value %r is not numeric", spec.stat, value
                    )
                    continue
                yield spec, value, {}
                continue
            if spec.label_from_value:
                if spec.stat not in stats:
                    continue
                yield spec, 1, {spec.label: str(stats[spec.stat])}
                continue
            for key, value in stats.items():
                if not key.startswith(spec.stat):
                    continue
                label_value = key[len(spec.stat) :]  # noqa: E203
                if not label_value:
                    continue
                if not is_numeric(value):
                    logger.warning(
                        "Skipping stat %s: value %r is not numeric", key, value
                    )
                    continue
                yield spec, value, {spec.label: str(label_value)}

    def _record(self, spec: StatSpec, value: Any, labels: Dict[str, str]) -> None:
        instrument = self._get_instrument(spec)
        if spec.instrument == COUNTER:
            instrument.add(value, labels)
        elif spec.instrument == GAUGE:
            instrument.set(value, labels)
        else:
            instrument.record(value, labels)

    def _persist_stats(self, stats: StatsT) -> None:
        if not self._crawler.spider:
            logger.warning("Skipping persist stats, spider not setted...")
            return
        base_labels = {"spider_name": self._crawler.spider.name}
        for spec, value, labels in self._iter_observations(stats):
            self._record(spec, value, {**base_labels, **labels})
        try:
            self.provider.force_flush(
                timeout_millis=self._crawler.settings.getint(
                    "OTEL_STATS_COLLECTOR_FLUSH_TIMEOUT_MILLIS"
                )
            )
        except Exception:
            logger.exception("Failed to flush the OpenTelemetry metrics")
