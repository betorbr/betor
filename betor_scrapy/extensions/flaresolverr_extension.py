import functools
import time
from typing import Dict, List, Optional, Self, Set, TypedDict, cast
from uuid import uuid4

import httpx
import requests
import scrapy.crawler
import scrapy.exceptions
import scrapy.signals

from betor.databases.redis import get_redis_client

SESSION_CREATE_COUNT_STAT = "flaresolverr/session_create/count"
SESSION_CREATE_FAILED_STAT = "flaresolverr/session_create/failed_count"
SESSION_CREATE_TIMEOUT_STAT = "flaresolverr/session_create/timeout_count"
SESSION_AVAILABLE_STAT = "flaresolverr/session_available"
SESSION_CREATE_TIME_STAT = "flaresolverr/session_create_time_seconds"


class FlareSolverrSessionsCreateResponse(TypedDict):
    session: str


class FlareSolverrListSessionsResponse(TypedDict):
    sessions: List[str]


class FlareSolverrSessionsExceeded(Exception):
    pass


def is_retryable(error: Exception) -> bool:
    if isinstance(error, httpx.HTTPStatusError):
        return error.response.status_code >= 500
    return isinstance(error, httpx.TransportError)


class FlareSolverrExtension:
    @classmethod
    def from_crawler(cls, crawler: scrapy.crawler.Crawler) -> Self:
        base_url = crawler.settings.get("FLARESOLVERR_BASE_URL")
        if not base_url:
            raise scrapy.exceptions.NotConfigured
        session_prefix = crawler.settings.get(
            "FLARESOLVERR_SESSION_PREFIX", "flaresolverr-extension:"
        )
        redis_cf_clearance_key = crawler.settings.get(
            "FLARESOLVERR_REDIS_CF_CLEARANCE_KEY", "flaresolverr:cf_clearance:{domain}"
        )
        max_sessions = crawler.settings.getint("FLARESOLVERR_MAX_SESSIONS", 3)
        session_create_timeout = crawler.settings.getint(
            "FLARESOLVERR_SESSION_CREATE_TIMEOUT", 60
        )
        session_list_timeout = crawler.settings.getint(
            "FLARESOLVERR_SESSION_LIST_TIMEOUT", 15
        )
        session_create_attempts = crawler.settings.getint(
            "FLARESOLVERR_SESSION_CREATE_ATTEMPTS", 3
        )
        session_create_retry_delay = crawler.settings.getint(
            "FLARESOLVERR_SESSION_CREATE_RETRY_DELAY", 2
        )
        obj = cls(
            base_url,
            session_prefix,
            redis_cf_clearance_key,
            max_sessions,
            session_create_timeout,
            session_list_timeout,
            session_create_attempts,
            session_create_retry_delay,
        )
        crawler.signals.connect(obj.spider_opened, signal=scrapy.signals.spider_opened)
        crawler.signals.connect(obj.spider_closed, signal=scrapy.signals.spider_closed)
        return obj

    def __init__(
        self,
        base_url: str,
        session_prefix: str,
        redis_cf_clearance_key: str,
        max_sessions: int,
        session_create_timeout: int,
        session_list_timeout: int = 15,
        session_create_attempts: int = 3,
        session_create_retry_delay: int = 2,
    ):
        self.redis_client = get_redis_client()
        self.base_url = base_url
        self.session_prefix = session_prefix
        self.redis_cf_clearance_key = redis_cf_clearance_key
        self.max_sessions = max_sessions
        self.session_create_timeout = session_create_timeout
        self.session_list_timeout = session_list_timeout
        self.session_create_attempts = session_create_attempts
        self.session_create_retry_delay = session_create_retry_delay

    def spider_opened(self, spider: scrapy.Spider) -> None:
        self.redis_client.ping()
        try:
            self.create_sessions(spider)
        except Exception as error:
            spider.logger.warning("Failed to create FlareSolverr sessions: %s", error)
        finally:
            spider.flaresolverr = self  # type: ignore[attr-defined]

    def spider_closed(self, spider: scrapy.Spider) -> None:
        try:
            self.destroy_excess_sessions(spider)
        except Exception as error:
            spider.logger.warning(
                "Failed to destroy excess FlareSolverr sessions: %s", error
            )
        self.redis_client.close()

    def get_stats(self, spider: Optional[scrapy.Spider] = None):
        crawler = getattr(spider, "crawler", None) if spider else None
        return getattr(crawler, "stats", None)

    def inc_stat(self, name: str, spider: Optional[scrapy.Spider] = None) -> None:
        stats = self.get_stats(spider)
        if stats:
            stats.inc_value(name)

    def set_stat(
        self, name: str, value: int, spider: Optional[scrapy.Spider] = None
    ) -> None:
        stats = self.get_stats(spider)
        if stats:
            stats.set_value(name, value)

    def max_stat(
        self, name: str, value: float, spider: Optional[scrapy.Spider] = None
    ) -> None:
        stats = self.get_stats(spider)
        if stats:
            stats.max_value(name, value)

    def get_available_sessions(self) -> Set[str]:
        response = httpx.post(
            f"{self.base_url}/v1",
            json={"cmd": "sessions.list"},
            timeout=self.session_list_timeout,
        )
        response.raise_for_status()
        data = cast(FlareSolverrListSessionsResponse, response.json())
        return set(
            [
                session
                for session in data["sessions"]
                if session.startswith(self.session_prefix)
            ]
        )

    def create_session(self, spider: Optional[scrapy.Spider] = None) -> str:
        available_sessions = self.get_available_sessions()
        if len(available_sessions) >= self.max_sessions:
            self.set_stat(SESSION_AVAILABLE_STAT, len(available_sessions), spider)
            raise FlareSolverrSessionsExceeded()
        session_name = f"{self.session_prefix}{uuid4()}"
        started_at = time.monotonic()
        last_error: Optional[Exception] = None
        for attempt in range(self.session_create_attempts):
            if attempt > 0:
                time.sleep(self.session_create_retry_delay * 2 ** (attempt - 1))
                try:
                    if session_name in self.get_available_sessions():
                        self.inc_stat(SESSION_CREATE_COUNT_STAT, spider)
                        self.max_stat(
                            SESSION_CREATE_TIME_STAT,
                            time.monotonic() - started_at,
                            spider,
                        )
                        return session_name
                except Exception as error:
                    if spider:
                        spider.logger.warning(
                            "Failed to list FlareSolverr sessions before retry: %s",
                            error,
                        )
            try:
                response = httpx.post(
                    f"{self.base_url}/v1",
                    json={"cmd": "sessions.create", "session": session_name},
                    timeout=self.session_create_timeout,
                )
                response.raise_for_status()
                cast(FlareSolverrSessionsCreateResponse, response.json())
                self.inc_stat(SESSION_CREATE_COUNT_STAT, spider)
                self.max_stat(
                    SESSION_CREATE_TIME_STAT, time.monotonic() - started_at, spider
                )
                return session_name
            except Exception as error:
                if isinstance(error, httpx.ReadTimeout):
                    self.inc_stat(SESSION_CREATE_TIMEOUT_STAT, spider)
                if not is_retryable(error):
                    self.inc_stat(SESSION_CREATE_FAILED_STAT, spider)
                    raise
                last_error = error
                if spider:
                    spider.logger.warning(
                        "FlareSolverr session creation failed on attempt %s: %s",
                        attempt + 1,
                        error,
                    )
        self.inc_stat(SESSION_CREATE_FAILED_STAT, spider)
        assert last_error is not None
        raise last_error

    def create_sessions(self, spider: Optional[scrapy.Spider] = None) -> None:
        available_sessions = self.get_available_sessions()
        while len(available_sessions) < self.max_sessions:
            try:
                available_sessions.add(self.create_session(spider))
            except FlareSolverrSessionsExceeded:
                return
            except Exception as error:
                if spider:
                    spider.logger.warning(
                        "Giving up on FlareSolverr session creation: %s", error
                    )
                break
        self.set_stat(SESSION_AVAILABLE_STAT, len(available_sessions), spider)

    def destroy_session(self, session: str) -> None:
        response = httpx.post(
            f"{self.base_url}/v1",
            json={"cmd": "sessions.destroy", "session": session},
            timeout=self.session_list_timeout,
        )
        response.raise_for_status()

    def destroy_excess_sessions(self, spider: scrapy.Spider) -> None:
        available_sessions = sorted(self.get_available_sessions())
        excess_sessions = available_sessions[self.max_sessions :]  # noqa: E203
        destroyed = 0
        for session in excess_sessions:
            try:
                self.destroy_session(session)
                destroyed += 1
            except Exception as error:
                spider.logger.warning(
                    "Failed to destroy FlareSolverr session %s: %s", session, error
                )
        self.set_stat(
            SESSION_AVAILABLE_STAT, len(available_sessions) - destroyed, spider
        )

    def build_redis_cf_clearance_key(self, domain: str):
        return self.redis_cf_clearance_key.format(domain=domain)

    def add_cf_clearance(
        self, domain: str, value: str, user_agent: str, expire_at: Optional[int] = None
    ):
        redis_key = self.build_redis_cf_clearance_key(domain)
        self.redis_client.hset(redis_key, value, user_agent)
        if expire_at:
            self.redis_client.hexpireat(redis_key, expire_at, value)

    def remove_cf_clearance(self, domain: str, value: str):
        redis_key = self.build_redis_cf_clearance_key(domain)
        self.redis_client.hdel(redis_key, value)

    def cf_clearance_session_response_hook(
        self,
        response: requests.Response,
        domain: str,
        cf_clearance_value: str,
        **kwargs,
    ):
        if not response.ok:
            self.remove_cf_clearance(domain, cf_clearance_value)

    def get_cf_clearance_session(self, domain: str) -> Optional[requests.Session]:
        redis_key = self.build_redis_cf_clearance_key(domain)
        domain_values = cast(Dict[bytes, bytes], self.redis_client.hgetall(redis_key))
        for value, user_agent in domain_values.items():
            session = requests.Session()
            session.hooks["response"] = functools.partial(
                self.cf_clearance_session_response_hook,
                domain=domain,
                cf_clearance_value=value.decode(),
            )
            session.cookies.set("cf_clearance", value.decode())
            session.headers.update({"User-Agent": user_agent.decode()})
            return session
        return None
