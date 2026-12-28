from types import SimpleNamespace
from typing import Any, Dict, List, Optional

import httpx
import pytest
from scrapy.settings import Settings
from scrapy.statscollectors import MemoryStatsCollector

from betor_scrapy.extensions import flaresolverr_extension
from betor_scrapy.extensions.flaresolverr_extension import (
    FlareSolverrExtension,
    FlareSolverrSessionsExceeded,
)


class FakeRedis:
    def __init__(self) -> None:
        self.closed = False

    def ping(self) -> bool:
        return True

    def close(self) -> None:
        self.closed = True


class FakeLogger:
    def __init__(self) -> None:
        self.warnings: List[str] = []

    def warning(self, message: str, *args: Any, **kwargs: Any) -> None:
        self.warnings.append(message % args if args else message)


class FakeFlareSolverr:
    """Fake FlareSolverr with a scripted error per call of each command."""

    def __init__(self) -> None:
        self.sessions: List[str] = []
        self.calls: List[Dict[str, Any]] = []
        self.create_script: List[Optional[Exception]] = []
        self.list_script: List[Optional[Exception]] = []
        self.destroy_script: List[Optional[Exception]] = []
        self.create_registers_before_failing = False
        self.on_list: Optional[Any] = None

    def post(
        self,
        url: str,
        json: Dict[str, Any],
        timeout: Optional[float] = None,
        **kwargs: Any,
    ) -> httpx.Response:
        self.calls.append({"cmd": json["cmd"], "json": json, "timeout": timeout})
        if json["cmd"] == "sessions.list":
            self._raise(self.list_script)
            sessions = list(self.sessions)
            if self.on_list:
                callback, self.on_list = self.on_list, None
                callback(self)
                sessions = list(self.sessions)
            return self._response({"sessions": sessions})
        if json["cmd"] == "sessions.create":
            error = self._next(self.create_script)
            if error is not None:
                if self.create_registers_before_failing:
                    self.sessions.append(json["session"])
                raise error
            self.sessions.append(json["session"])
            return self._response({"session": json["session"]})
        if json["cmd"] == "sessions.destroy":
            self._raise(self.destroy_script)
            if json["session"] in self.sessions:
                self.sessions.remove(json["session"])
            return self._response({"sessions": []})
        raise AssertionError(f"unexpected cmd {json['cmd']}")

    def _next(self, script: List[Optional[Exception]]) -> Optional[Exception]:
        return script.pop(0) if script else None

    def _raise(self, script: List[Optional[Exception]]) -> None:
        error = self._next(script)
        if error is not None:
            raise error

    def _response(self, payload: Dict[str, Any]) -> httpx.Response:
        request = httpx.Request("POST", "http://flaresolverr:8191/v1")
        return httpx.Response(200, json=payload, request=request)

    def commands(self, cmd: str) -> List[Dict[str, Any]]:
        return [call for call in self.calls if call["cmd"] == cmd]


@pytest.fixture
def flaresolverr(monkeypatch: pytest.MonkeyPatch) -> FakeFlareSolverr:
    fake = FakeFlareSolverr()
    monkeypatch.setattr(flaresolverr_extension.httpx, "post", fake.post)
    monkeypatch.setattr(flaresolverr_extension, "get_redis_client", lambda: FakeRedis())
    monkeypatch.setattr(flaresolverr_extension.time, "sleep", lambda seconds: None)
    return fake


@pytest.fixture
def sleeps(monkeypatch: pytest.MonkeyPatch) -> List[float]:
    recorded: List[float] = []
    monkeypatch.setattr(
        flaresolverr_extension.time, "sleep", lambda seconds: recorded.append(seconds)
    )
    return recorded


def build(**settings: Any) -> Any:
    crawler = SimpleNamespace(
        settings=Settings(
            {
                "FLARESOLVERR_BASE_URL": "http://flaresolverr:8191",
                "FLARESOLVERR_MAX_SESSIONS": 3,
                "FLARESOLVERR_SESSION_CREATE_TIMEOUT": 60,
                "FLARESOLVERR_SESSION_LIST_TIMEOUT": 15,
                "FLARESOLVERR_SESSION_CREATE_ATTEMPTS": 3,
                "FLARESOLVERR_SESSION_CREATE_RETRY_DELAY": 2,
                **settings,
            }
        ),
        stats=None,
        signals=SimpleNamespace(connect=lambda *args, **kwargs: None),
    )
    crawler.stats = MemoryStatsCollector(crawler)  # type: ignore[arg-type]
    spider = SimpleNamespace(crawler=crawler, logger=FakeLogger())
    extension = FlareSolverrExtension.from_crawler(crawler)  # type: ignore[arg-type]
    return extension, spider


def stat(spider: Any, name: str, default: Any = None) -> Any:
    return spider.crawler.stats.get_value(name, default)


def test_session_created_despite_the_timeout_is_found_on_the_retry(
    flaresolverr: FakeFlareSolverr, sleeps: List[float]
) -> None:
    extension, spider = build()
    flaresolverr.create_script = [httpx.ReadTimeout("timed out")]
    flaresolverr.create_registers_before_failing = True

    session = extension.create_session(spider)

    assert session.startswith("flaresolverr-extension:")
    assert len(flaresolverr.commands("sessions.create")) == 1
    assert len(flaresolverr.commands("sessions.list")) == 2
    assert stat(spider, "flaresolverr/session_create/count") == 1
    assert stat(spider, "flaresolverr/session_create/timeout_count") == 1


def test_second_attempt_creates_the_session(
    flaresolverr: FakeFlareSolverr, sleeps: List[float]
) -> None:
    extension, spider = build()
    flaresolverr.create_script = [httpx.ReadTimeout("timed out")]

    session = extension.create_session(spider)

    assert session.startswith("flaresolverr-extension:")
    assert len(flaresolverr.commands("sessions.create")) == 2
    assert len(flaresolverr.commands("sessions.list")) == 2
    assert stat(spider, "flaresolverr/session_create/count") == 1


def test_all_attempts_fail_and_the_error_is_raised(
    flaresolverr: FakeFlareSolverr, sleeps: List[float]
) -> None:
    extension, spider = build()
    flaresolverr.create_script = [
        httpx.ReadTimeout("timed out"),
        httpx.ReadTimeout("timed out"),
        httpx.ReadTimeout("timed out"),
    ]

    with pytest.raises(httpx.ReadTimeout):
        extension.create_session(spider)

    assert len(flaresolverr.commands("sessions.create")) == 3
    assert stat(spider, "flaresolverr/session_create/timeout_count") == 3
    assert stat(spider, "flaresolverr/session_create/failed_count") == 1


def test_retry_waits_grow_exponentially(
    flaresolverr: FakeFlareSolverr, sleeps: List[float]
) -> None:
    extension, spider = build()
    flaresolverr.create_script = [
        httpx.ReadTimeout("timed out"),
        httpx.ReadTimeout("x"),
    ]

    extension.create_session(spider)

    assert sleeps == [2, 4]


def test_list_failure_before_the_retry_does_not_escape(
    flaresolverr: FakeFlareSolverr, sleeps: List[float]
) -> None:
    extension, spider = build()
    flaresolverr.create_script = [httpx.ReadTimeout("timed out")]
    flaresolverr.list_script = [None, httpx.ConnectError("connection refused")]

    session = extension.create_session(spider)

    assert session.startswith("flaresolverr-extension:")
    assert len(flaresolverr.commands("sessions.create")) == 2


def test_client_error_does_not_retry(
    flaresolverr: FakeFlareSolverr, sleeps: List[float]
) -> None:
    extension, spider = build()
    request = httpx.Request("POST", "http://flaresolverr:8191/v1")
    response = httpx.Response(400, request=request)
    flaresolverr.create_script = [
        httpx.HTTPStatusError("bad request", request=request, response=response)
    ]

    with pytest.raises(httpx.HTTPStatusError):
        extension.create_session(spider)

    assert len(flaresolverr.commands("sessions.create")) == 1
    assert stat(spider, "flaresolverr/session_create/failed_count") == 1


def test_timeouts_used_in_the_requests(
    flaresolverr: FakeFlareSolverr, sleeps: List[float]
) -> None:
    extension, spider = build()

    extension.get_available_sessions()
    extension.create_session(spider)

    assert flaresolverr.commands("sessions.list")[0]["timeout"] == 15
    assert flaresolverr.commands("sessions.create")[0]["timeout"] == 60


def test_spider_is_degraded_when_no_session_is_created(
    flaresolverr: FakeFlareSolverr, sleeps: List[float]
) -> None:
    extension, spider = build(FLARESOLVERR_SESSION_CREATE_ATTEMPTS=1)
    flaresolverr.create_script = [httpx.ReadTimeout("timed out")]

    extension.spider_opened(spider)

    assert spider.flaresolverr is extension
    assert stat(spider, "flaresolverr/session_available") == 0
    assert stat(spider, "flaresolverr/session_create/failed_count") == 1
    assert spider.logger.warnings


def test_list_failure_on_open_is_a_warning(
    flaresolverr: FakeFlareSolverr, sleeps: List[float]
) -> None:
    extension, spider = build()
    flaresolverr.list_script = [httpx.ConnectError("connection refused")]

    extension.spider_opened(spider)

    assert spider.flaresolverr is extension
    assert stat(spider, "flaresolverr/session_available") is None
    assert spider.logger.warnings


def test_created_sessions_are_counted(flaresolverr: FakeFlareSolverr) -> None:
    extension, spider = build(FLARESOLVERR_MAX_SESSIONS=2)

    extension.spider_opened(spider)

    assert len(flaresolverr.sessions) == 2
    assert stat(spider, "flaresolverr/session_create/count") == 2
    assert stat(spider, "flaresolverr/session_available") == 2
    assert stat(spider, "flaresolverr/session_create_time_seconds") >= 0


def test_no_creation_when_the_max_is_already_reached(
    flaresolverr: FakeFlareSolverr,
) -> None:
    extension, spider = build(FLARESOLVERR_MAX_SESSIONS=2)
    flaresolverr.sessions = ["flaresolverr-extension:a", "flaresolverr-extension:b"]

    extension.spider_opened(spider)

    assert flaresolverr.commands("sessions.create") == []
    assert stat(spider, "flaresolverr/session_create/count") is None
    assert stat(spider, "flaresolverr/session_available") == 2


def test_excess_sessions_are_destroyed_on_close(
    flaresolverr: FakeFlareSolverr,
) -> None:
    extension, spider = build(FLARESOLVERR_MAX_SESSIONS=2)
    flaresolverr.sessions = [
        "flaresolverr-extension:e",
        "flaresolverr-extension:c",
        "flaresolverr-extension:a",
        "flaresolverr-extension:d",
        "flaresolverr-extension:b",
    ]

    extension.spider_closed(spider)

    destroyed = [
        call["json"]["session"] for call in flaresolverr.commands("sessions.destroy")
    ]
    assert destroyed == [
        "flaresolverr-extension:c",
        "flaresolverr-extension:d",
        "flaresolverr-extension:e",
    ]
    assert sorted(flaresolverr.sessions) == [
        "flaresolverr-extension:a",
        "flaresolverr-extension:b",
    ]
    assert stat(spider, "flaresolverr/session_available") == 2


def test_nothing_is_destroyed_when_there_is_no_excess(
    flaresolverr: FakeFlareSolverr,
) -> None:
    extension, spider = build(FLARESOLVERR_MAX_SESSIONS=3)
    flaresolverr.sessions = ["flaresolverr-extension:a"]

    extension.spider_closed(spider)

    assert flaresolverr.commands("sessions.destroy") == []


def test_destroy_failure_is_a_warning(flaresolverr: FakeFlareSolverr) -> None:
    extension, spider = build(FLARESOLVERR_MAX_SESSIONS=1)
    flaresolverr.sessions = ["flaresolverr-extension:a", "flaresolverr-extension:b"]
    flaresolverr.destroy_script = [httpx.ReadTimeout("timed out")]

    extension.spider_closed(spider)

    assert spider.logger.warnings
    assert extension.redis_client.closed is True


def test_exceeded_session_records_the_available_count(
    flaresolverr: FakeFlareSolverr,
) -> None:
    extension, spider = build(FLARESOLVERR_MAX_SESSIONS=2)
    flaresolverr.sessions = ["flaresolverr-extension:a", "flaresolverr-extension:b"]

    with pytest.raises(FlareSolverrSessionsExceeded):
        extension.create_session(spider)

    assert stat(spider, "flaresolverr/session_available") == 2
    assert flaresolverr.commands("sessions.create") == []


def test_exceeded_inside_create_sessions_keeps_the_fresh_count(
    flaresolverr: FakeFlareSolverr,
) -> None:
    extension, spider = build(FLARESOLVERR_MAX_SESSIONS=1)

    def another_job_created_a_session(fake: FakeFlareSolverr) -> None:
        fake.sessions.append("flaresolverr-extension:other-job")

    flaresolverr.on_list = another_job_created_a_session

    extension.create_sessions(spider)

    assert stat(spider, "flaresolverr/session_available") == 1
    assert flaresolverr.commands("sessions.create") == []


def test_sessions_of_another_prefix_are_ignored(
    flaresolverr: FakeFlareSolverr,
) -> None:
    extension, spider = build(FLARESOLVERR_MAX_SESSIONS=1)
    flaresolverr.sessions = ["other-deploy:a", "flaresolverr-extension:b"]

    extension.spider_closed(spider)

    assert flaresolverr.commands("sessions.destroy") == []
