from typing import List
from unittest import mock

import pytest

from betor.adapters.determines_strategies import ImdbSearchStrategy
from betor.entities import RawItem
from betor.external_apis import (
    IMDBIAmIdiotAreYouTooSearchAPI,
    IMDBIAmIdiotAreYouTooSearchAPIError,
)
from betor.types import StrategyResult


def build_description_item(title: str, imdb_id: str, year: int) -> dict:
    return {"#TITLE": title, "#YEAR": year, "#IMDB_ID": imdb_id}


@pytest.fixture
def imdb_search_api() -> mock.AsyncMock:
    return mock.AsyncMock(spec=IMDBIAmIdiotAreYouTooSearchAPI)


@pytest.fixture
def strategy(imdb_search_api: mock.AsyncMock) -> ImdbSearchStrategy:
    return ImdbSearchStrategy(imdb_search_api)


async def collect(
    strategy: ImdbSearchStrategy, raw_item: RawItem
) -> List[StrategyResult]:
    return [result async for result in strategy(raw_item)]


class TestBuildQueries:
    @pytest.mark.parametrize(
        "raw_item",
        [{"title": "Medley", "translated_title": None}],
        indirect=["raw_item"],
    )
    def test_title_only(self, raw_item: RawItem):
        assert list(ImdbSearchStrategy.build_queries(raw_item)) == ["Medley"]

    @pytest.mark.parametrize(
        "raw_item",
        [{"title": "Medley", "translated_title": "Medley"}],
        indirect=["raw_item"],
    )
    def test_title_and_translated_title(self, raw_item: RawItem):
        assert list(ImdbSearchStrategy.build_queries(raw_item)) == [
            "Medley",
            "Medley",
        ]

    @pytest.mark.parametrize(
        "raw_item",
        [{"title": None, "translated_title": None}],
        indirect=["raw_item"],
    )
    def test_without_any_title(self, raw_item: RawItem):
        assert list(ImdbSearchStrategy.build_queries(raw_item)) == []


class TestCall:
    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "raw_item",
        [{"title": "Medley", "translated_title": None, "year": 2026}],
        indirect=["raw_item"],
    )
    async def test_yields_imdb_id_with_year_bonus(
        self,
        strategy: ImdbSearchStrategy,
        imdb_search_api: mock.AsyncMock,
        raw_item: RawItem,
    ):
        imdb_search_api.execute.return_value = {
            "ok": True,
            "description": [build_description_item("Medley", "tt34452103", 2026)],
        }

        results = await collect(strategy, raw_item)

        assert len(results) == 1
        assert results[0] == (
            strategy,
            pytest.approx(100.5),
            "tt34452103",
            None,
            None,
        )
        imdb_search_api.execute.assert_awaited_once_with("Medley")

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "raw_item",
        [{"title": "らんま1/2", "translated_title": None, "year": 2026}],
        indirect=["raw_item"],
    )
    async def test_breaks_name_tie_by_closest_year(
        self,
        strategy: ImdbSearchStrategy,
        imdb_search_api: mock.AsyncMock,
        raw_item: RawItem,
    ):
        """Remake e original com o mesmo nome: vence o ano mais próximo."""
        imdb_search_api.execute.return_value = {
            "ok": True,
            "description": [
                build_description_item("らんま1/2", "tt0096686", 1989),
                build_description_item("らんま1/2", "tt32766897", 2024),
            ],
        }

        results = await collect(strategy, raw_item)

        scores = {r[2]: r[1] for r in results}
        assert scores["tt32766897"] > scores["tt0096686"]
        assert scores["tt0096686"] == pytest.approx(100.0 + 1 / 39)
        assert scores["tt32766897"] == pytest.approx(100.0 + 1 / 4)

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "raw_item",
        [{"title": "Medley", "translated_title": None, "year": None}],
        indirect=["raw_item"],
    )
    async def test_without_year_keeps_the_similarity_score(
        self,
        strategy: ImdbSearchStrategy,
        imdb_search_api: mock.AsyncMock,
        raw_item: RawItem,
    ):
        imdb_search_api.execute.return_value = {
            "ok": True,
            "description": [build_description_item("Medley", "tt34452103", 2026)],
        }

        results = await collect(strategy, raw_item)

        assert results[0][1] == pytest.approx(100.0)

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "raw_item",
        [{"title": "Medley", "translated_title": None, "year": 2026}],
        indirect=["raw_item"],
    )
    async def test_skips_low_similarity(
        self,
        strategy: ImdbSearchStrategy,
        imdb_search_api: mock.AsyncMock,
        raw_item: RawItem,
    ):
        imdb_search_api.execute.return_value = {
            "ok": True,
            "description": [build_description_item("Musical Medley", "tt1", 2026)],
        }

        assert await collect(strategy, raw_item) == []

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "raw_item",
        [{"title": "Medley", "translated_title": None, "year": 2026}],
        indirect=["raw_item"],
    )
    async def test_api_error_is_not_raised(
        self,
        strategy: ImdbSearchStrategy,
        imdb_search_api: mock.AsyncMock,
        raw_item: RawItem,
    ):
        imdb_search_api.execute.side_effect = IMDBIAmIdiotAreYouTooSearchAPIError()

        assert await collect(strategy, raw_item) == []
