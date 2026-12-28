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
        extension(
            FLARESOLVERR_SESSION_CREATE_TIMEOUT=120
        ).flaresolverr_session_create_timeout
        == 120
    )


def test_session_create_timeout_falls_back_to_five_without_the_setting(
    extension: Any,
) -> None:
    assert extension().flaresolverr_session_create_timeout == 5
