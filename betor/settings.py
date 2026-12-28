from typing import Annotated, Any, Dict, Optional

from pydantic import BeforeValidator, computed_field
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


def parse_headers(value: Any) -> Optional[Dict[str, str]]:
    if value is None or isinstance(value, dict):
        return value
    headers = {}
    for item in str(value).split(","):
        if not item.strip():
            continue
        key, _, header_value = item.partition("=")
        if key.strip():
            headers[key.strip()] = header_value.strip()
    return headers or None


OtelHeaders = Annotated[
    Optional[Dict[str, str]], NoDecode, BeforeValidator(parse_headers)
]


class FlareSolverrSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_prefix="flaresolverr_", extra="allow"
    )

    base_url: Optional[str] = None
    session_prefix: str = "flaresolverr-extension:"
    redis_cf_clearance_key: str = "flaresolverr:cf_clearance:{domain}"
    max_sessions: int = 3
    session_create_timeout: int = 60
    session_list_timeout: int = 15
    session_create_attempts: int = 3
    session_create_retry_delay: int = 2


class DatabaseMongoDBSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_prefix="database_mongo_db_", extra="allow"
    )

    connection_uri: str = "mongodb://betor:betor@localhost:27017"
    betor_database: str = "betor"


class DatabaseRedisSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_prefix="database_redis_", extra="allow"
    )

    url: str = "redis://localhost:6379/0"


class CelerySettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_prefix="betor_celery_", extra="allow"
    )

    backend_url: str = "redis://localhost:6379/1"
    broker_url: str = "redis://localhost:6379/1"


class ScrapydSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_prefix="scrapyd_", extra="allow"
    )

    base_url: str = "http://localhost:6800"


class SearchJobMonitorSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_prefix="search_job_monitor_", extra="allow"
    )

    ttl: int = 30 * 60


class ITMDBApiSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_prefix="it_mdb_api_", extra="allow"
    )

    url: str = "https://it-mdb-api.dgls.me"
    timeout: int = 30


class StoreTorrentFileSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_prefix="store_torrent_file_", extra="allow"
    )

    public_download_base_url: Optional[str] = None


class TorrentStatsSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_prefix="torrent_stats_", extra="allow"
    )

    base_url: str = "https://torrent-stats.dgls.me"
    timeout: int = 30
    record_hit: bool = True
    send_magnet_trackers: bool = True
    max_trackers: Optional[int] = None
    sync_max_attempts: int = 10
    sync_retry_delay_seconds: int = 30


class DownloadItemsStoreSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_prefix="download_items_store_", extra="allow"
    )

    save_url: Optional[str] = None
    public_download_base_url: Optional[str] = None

    @property
    def enabled(self) -> bool:
        return self.save_url is not None


class InfluxDBStatsCollectorSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_prefix="influxdb_stats_collector_", extra="allow"
    )

    host: Optional[str] = None
    org: Optional[str] = None
    database: str = "betor_stats"
    token: Optional[str] = None
    measurement_name: str = "scrapy_stats"

    @computed_field  # type: ignore[prop-decorator]
    @property
    def enabled(self) -> bool:
        return bool(self.host)


class OtelStatsCollectorSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_prefix="otel_stats_collector_", extra="allow"
    )

    metrics_endpoint: Optional[str] = None
    headers: OtelHeaders = None
    service_name: str = "betor-scrapy"
    timeout: int = 30
    flush_timeout_millis: int = 3000

    @computed_field  # type: ignore[prop-decorator]
    @property
    def enabled(self) -> bool:
        return bool(self.metrics_endpoint)


class DownloadItemsCacheSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_prefix="download_items_cache_", extra="allow"
    )

    cache_key: str = "admin:download_items:cache"
    ttl_seconds: int = 3600


flaresolverr_settings = FlareSolverrSettings()
database_mongodb_settings = DatabaseMongoDBSettings()
database_redis_settings = DatabaseRedisSettings()
celery_settings = CelerySettings()
scrapyd_settings = ScrapydSettings()
search_job_monitor_settings = SearchJobMonitorSettings()
itmdb_api_settings = ITMDBApiSettings()
store_torrent_file_settings = StoreTorrentFileSettings()
torrent_stats_settings = TorrentStatsSettings()
influx_db_stats_collector_settings = InfluxDBStatsCollectorSettings()
otel_stats_collector_settings = OtelStatsCollectorSettings()
download_items_store_settings = DownloadItemsStoreSettings()
download_items_cache_settings = DownloadItemsCacheSettings()
