from types import SimpleNamespace
from typing import Any, List

import scrapy
from scrapy.statscollectors import MemoryStatsCollector

from betor_scrapy.middlewares.cloudflare_downloader_middleware import (
    CloudflareDownloaderMiddleware,
)


class FakeLogger:
    def __init__(self) -> None:
        self.warnings: List[str] = []

    def warning(self, message: str, *args: Any, **kwargs: Any) -> None:
        self.warnings.append(message % args if args else message)

    def info(self, message: str, *args: Any, **kwargs: Any) -> None:
        return None

    def error(self, message: str, *args: Any, **kwargs: Any) -> None:
        return None

    def debug(self, message: str, *args: Any, **kwargs: Any) -> None:
        return None


class FakeExtension:
    def __init__(self, sessions: Any) -> None:
        self.sessions = sessions

    def get_available_sessions(self) -> Any:
        return self.sessions

    def get_cf_clearance_session(self, domain: str) -> None:
        return None


def build_spider(flaresolverr: Any) -> Any:
    from scrapy.settings import Settings

    crawler = SimpleNamespace(
        settings=Settings({"FLARESOLVERR_BASE_URL": "http://flaresolverr:8191"}),
        stats=None,
    )
    crawler.stats = MemoryStatsCollector(crawler)  # type: ignore[arg-type]
    spider = SimpleNamespace(
        crawler=crawler, logger=FakeLogger(), flaresolverr=flaresolverr
    )
    crawler.spider = spider
    return spider


def build_middleware(spider: Any) -> CloudflareDownloaderMiddleware:
    return CloudflareDownloaderMiddleware(spider.crawler)


def test_no_session_skips_flaresolverr_with_a_warning() -> None:
    spider = build_spider(FakeExtension(set()))
    middleware = build_middleware(spider)
    request = scrapy.Request("https://example.com/")

    result = middleware.solves_cloudflare(request)

    assert result is None
    assert spider.logger.warnings
    assert (
        spider.crawler.stats.get_value("cf_downloader/solves_with_flaresolverr") is None
    )


def test_a_session_is_used_when_available() -> None:
    spider = build_spider(FakeExtension({"flaresolverr-extension:a"}))
    middleware = build_middleware(spider)
    request = scrapy.Request("https://example.com/")

    result = middleware.solves_cloudflare(request)

    assert result is not None
    assert result.meta["download_slot"] == "flaresolverr-extension:a"
    assert spider.crawler.stats.get_value("cf_downloader/solves_with_flaresolverr") == 1
