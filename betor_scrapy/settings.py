from betor.settings import (
    flaresolverr_settings,
    influx_db_stats_collector_settings,
    otel_stats_collector_settings,
)


def resolve_stats_class(otel_enabled: bool, influx_enabled: bool) -> str:
    if otel_enabled:
        return "betor_scrapy.stats.OpenTelemetryStatsCollector"
    if influx_enabled:
        return "betor_scrapy.stats.InfluxDBStatsCollector"
    return "scrapy.statscollectors.MemoryStatsCollector"


BOT_NAME = "betor_scrapy"
SPIDER_MODULES = ["betor_scrapy.spiders"]
NEWSPIDER_MODULE = "betor_scrapy.spiders"
ROBOTSTXT_OBEY = False
DOWNLOAD_DELAY = 1
FEED_EXPORT_ENCODING = "utf-8"
DOWNLOADER_MIDDLEWARES = {
    "scrapy.downloadermiddlewares.httpcache.HttpCacheMiddleware": 100,
    "betor_scrapy.middlewares.UARotatorMiddleware": 400,
    "betor_scrapy.middlewares.CloudflareDownloaderMiddleware": 551,
    "betor_scrapy.middlewares.CloudflareDownloaderResponseMiddleware": 552,
}
CONCURRENT_REQUESTS = 2
FLARESOLVERR_BASE_URL = flaresolverr_settings.base_url
FLARESOLVERR_SESSION_PREFIX = flaresolverr_settings.session_prefix
FLARESOLVERR_REDIS_CF_CLEARANCE_KEY = flaresolverr_settings.redis_cf_clearance_key
FLARESOLVERR_MAX_SESSIONS = flaresolverr_settings.max_sessions
FLARESOLVERR_SESSION_CREATE_TIMEOUT = flaresolverr_settings.session_create_timeout
FLARESOLVERR_SESSION_LIST_TIMEOUT = flaresolverr_settings.session_list_timeout
FLARESOLVERR_SESSION_CREATE_ATTEMPTS = flaresolverr_settings.session_create_attempts
FLARESOLVERR_SESSION_CREATE_RETRY_DELAY = (
    flaresolverr_settings.session_create_retry_delay
)
ITEM_PIPELINES = {
    "betor_scrapy.pipelines.RawItemsPipeline": 300,
    "betor_scrapy.pipelines.JobMonitorResultsPipeline": 301,
}
HTTPCACHE_ENABLED = True
HTTPCACHE_EXPIRATION_SECS = 14400
HTTPCACHE_STORAGE = "betor_scrapy.httpcache.RedisCacheStorage"
HTTPCACHE_POLICY = "betor_scrapy.httpcache.BetorHTTPCachePolicy"
HTTPCACHE_IGNORE_HTTP_CODES = [500]
EXTENSIONS = {
    "betor_scrapy.extensions.FlareSolverrExtension": 500,
    "betor_scrapy.extensions.UnlockBludvGateExtension": 501,
}
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/108.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/108.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/108.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.1 Safari/605.1.15",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 13_1) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.1 Safari/605.1.15",
]
STATS_CLASS = resolve_stats_class(
    otel_stats_collector_settings.enabled,
    influx_db_stats_collector_settings.enabled,
)
INFLUXDB_HOST = influx_db_stats_collector_settings.host
INFLUXDB_ORG = influx_db_stats_collector_settings.org
INFLUXDB_DATABASE = influx_db_stats_collector_settings.database
INFLUXDB_TOKEN = influx_db_stats_collector_settings.token
INFLUXDB_MEASUREMENT_NAME = influx_db_stats_collector_settings.measurement_name
OTEL_STATS_COLLECTOR_METRICS_ENDPOINT = otel_stats_collector_settings.metrics_endpoint
OTEL_STATS_COLLECTOR_HEADERS = otel_stats_collector_settings.headers
OTEL_STATS_COLLECTOR_SERVICE_NAME = otel_stats_collector_settings.service_name
OTEL_STATS_COLLECTOR_TIMEOUT = otel_stats_collector_settings.timeout
OTEL_STATS_COLLECTOR_FLUSH_TIMEOUT_MILLIS = (
    otel_stats_collector_settings.flush_timeout_millis
)
