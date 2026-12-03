from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class FlareSolverrSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_prefix="flaresolverr_", extra="allow"
    )

    base_url: Optional[str] = None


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


class LibtorrentSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_prefix="libtorrent_", extra="allow"
    )

    listen_interfaces: str = "0.0.0.0:6881"
    metadata_timeout: int = 5 * 60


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

    save_url: Optional[str] = None
    public_download_base_url: Optional[str] = None

    @property
    def enabled(self) -> bool:
        return self.save_url is not None


class ITorrentSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_prefix="itorrent_", extra="allow"
    )

    upload_enabled: bool = True
    download_enabled: bool = True
    autoupload_url: str = "https://itorrents.net/upload.php"
    public_download_base_url: str = "https://itorrents.net/torrent"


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


class DownloadItemsCacheSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_prefix="download_items_cache_", extra="allow"
    )

    cache_key: str = "admin:download_items:cache"
    ttl_seconds: int = 3600
    stale_key: str = "admin:download_items:cache:stale"
    stale_ttl_seconds: int = 7 * 24 * 3600
    lock_key: str = "admin:download_items:lock"
    lock_ttl_seconds: int = 30 * 60
    refresh_check_minutes: int = 5


flaresolverr_settings = FlareSolverrSettings()
database_mongodb_settings = DatabaseMongoDBSettings()
database_redis_settings = DatabaseRedisSettings()
celery_settings = CelerySettings()
scrapyd_settings = ScrapydSettings()
libtorrent_settings = LibtorrentSettings()
search_job_monitor_settings = SearchJobMonitorSettings()
itmdb_api_settings = ITMDBApiSettings()
store_torrent_file_settings = StoreTorrentFileSettings()
itorrent_settings = ITorrentSettings()
influx_db_stats_collector_settings = InfluxDBStatsCollectorSettings()
download_items_store_settings = DownloadItemsStoreSettings()
download_items_cache_settings = DownloadItemsCacheSettings()
