from typing import Any

import pytest
from scrapy.settings import Settings

from betor_scrapy.extensions import flaresolverr_extension
from betor_scrapy.extensions.flaresolverr_extension import FlareSolverrExtension


class FakeRedis:
    def ping(self) -> bool:
        return True


@pytest.fixture
def extension(monkeypatch: pytest.MonkeyPatch) -> Any:
    monkeypatch.setattr(flaresolverr_extension, "get_redis_client", lambda: FakeRedis())

    def build(**settings: Any) -> FlareSolverrExtension:
        from types import SimpleNamespace

        crawler = SimpleNamespace(
            settings=Settings(
                {"FLARESOLVERR_BASE_URL": "http://flaresolverr:8191", **settings}
            ),
            signals=SimpleNamespace(connect=lambda *args, **kwargs: None),
        )
        return FlareSolverrExtension.from_crawler(crawler)  # type: ignore[arg-type]

    return build


def test_session_create_timeout_comes_from_the_scrapy_settings(
    extension: Any,
) -> None:
    assert (
        extension(FLARESOLVERR_SESSION_CREATE_TIMEOUT=120).session_create_timeout == 120
    )


def test_session_create_timeout_falls_back_to_sixty_without_the_setting(
    extension: Any,
) -> None:
    assert extension().session_create_timeout == 60


def test_session_list_timeout_comes_from_the_scrapy_settings(
    extension: Any,
) -> None:
    assert extension(FLARESOLVERR_SESSION_LIST_TIMEOUT=7).session_list_timeout == 7


def test_session_create_attempts_come_from_the_scrapy_settings(
    extension: Any,
) -> None:
    assert (
        extension(FLARESOLVERR_SESSION_CREATE_ATTEMPTS=5).session_create_attempts == 5
    )


def test_session_create_retry_delay_comes_from_the_scrapy_settings(
    extension: Any,
) -> None:
    assert (
        extension(FLARESOLVERR_SESSION_CREATE_RETRY_DELAY=9).session_create_retry_delay
        == 9
    )


def test_session_prefix_comes_from_the_scrapy_settings(extension: Any) -> None:
    assert extension(FLARESOLVERR_SESSION_PREFIX="betor:").session_prefix == "betor:"


def test_redis_cf_clearance_key_comes_from_the_scrapy_settings(
    extension: Any,
) -> None:
    assert (
        extension(
            FLARESOLVERR_REDIS_CF_CLEARANCE_KEY="betor:cf:{domain}"
        ).redis_cf_clearance_key
        == "betor:cf:{domain}"
    )


def test_max_sessions_comes_from_the_scrapy_settings(extension: Any) -> None:
    assert extension(FLARESOLVERR_MAX_SESSIONS=1).max_sessions == 1


def test_flaresolverr_settings_defaults_without_the_settings(
    extension: Any,
) -> None:
    built = extension()

    assert built.session_prefix == "flaresolverr-extension:"
    assert built.redis_cf_clearance_key == "flaresolverr:cf_clearance:{domain}"
    assert built.max_sessions == 3
