from typing import List
from unittest import mock

import pytest

from betor.adapters.determines_strategies import ImdbSuggestionStrategy
from betor.entities import RawItem
from betor.enums import ItemType
from betor.external_apis import IMDbSuggestionAPI
from betor.types import StrategyResult

ALANA_CABRAL = "Alana Cabral"


def build_suggestion(**fields) -> dict:
    suggestion = {
        "id": "tt34452103",
        "l": "Medley",
        "q": "feature",
        "qid": "movie",
        "rank": 34477,
        "s": f"{ALANA_CABRAL}, Cat Dantas",
        "y": 2026,
    }
    suggestion.update(fields)
    return suggestion


@pytest.fixture
def imdb_suggestion_api() -> mock.AsyncMock:
    return mock.AsyncMock(spec=IMDbSuggestionAPI)


@pytest.fixture
def strategy(imdb_suggestion_api: mock.AsyncMock) -> ImdbSuggestionStrategy:
    return ImdbSuggestionStrategy(imdb_suggestion_api)


async def collect(
    strategy: ImdbSuggestionStrategy, raw_item: RawItem
) -> List[StrategyResult]:
    return [result async for result in strategy(raw_item)]


class TestItemType:
    @pytest.mark.parametrize(
        ("qid", "expected"),
        [
            ("movie", ItemType.movie),
            ("tvSeries", ItemType.tv),
            ("tvMiniSeries", ItemType.tv),
            ("person", None),
        ],
    )
    def test_item_type(self, qid: str, expected):
        assert ImdbSuggestionStrategy.item_type(qid) == expected


class TestCall:
    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "raw_item",
        [
            {
                "title": None,
                "translated_title": "Medley",
                "year": 2026,
                "cast": [ALANA_CABRAL],
            }
        ],
        indirect=["raw_item"],
    )
    async def test_scores_exact_year(
        self,
        strategy,
        imdb_suggestion_api: mock.AsyncMock,
        raw_item: RawItem,
    ):
        imdb_suggestion_api.execute.return_value = {"d": [build_suggestion()]}

        results = await collect(strategy, raw_item)

        assert len(results) == 1
        assert results[0][2] == "tt34452103"
        assert results[0][3] is None
        assert results[0][4] == ItemType.movie
        assert results[0][1] == pytest.approx(50.0)

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "raw_item",
        [
            {
                "title": None,
                "translated_title": "Medley",
                "year": 2026,
                "cast": [ALANA_CABRAL],
            }
        ],
        indirect=["raw_item"],
    )
    async def test_penalizes_other_years(
        self,
        strategy,
        imdb_suggestion_api: mock.AsyncMock,
        raw_item: RawItem,
    ):
        imdb_suggestion_api.execute.return_value = {"d": [build_suggestion(y=2024)]}

        results = await collect(strategy, raw_item)

        assert len(results) == 1
        assert results[0][1] == pytest.approx(45.0)

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "raw_item",
        [
            {
                "title": None,
                "translated_title": "The Institute",
                "year": 2026,
                "cast": [ALANA_CABRAL],
            }
        ],
        indirect=["raw_item"],
    )
    async def test_does_not_penalize_newer_season_of_an_older_series(
        self,
        strategy,
        imdb_suggestion_api: mock.AsyncMock,
        raw_item: RawItem,
    ):
        imdb_suggestion_api.execute.return_value = {
            "d": [
                build_suggestion(
                    id="tt10946316",
                    qid="tvSeries",
                    y=2025,
                )
            ]
        }

        results = await collect(strategy, raw_item)

        assert len(results) == 1
        assert results[0][4] == ItemType.tv
        assert results[0][1] == pytest.approx(50.0)

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "raw_item",
        [
            {
                "title": None,
                "translated_title": "Medley",
                "year": 2026,
                "cast": [ALANA_CABRAL],
            }
        ],
        indirect=["raw_item"],
    )
    async def test_penalizes_unknown_year(
        self,
        strategy,
        imdb_suggestion_api: mock.AsyncMock,
        raw_item: RawItem,
    ):
        suggestion = build_suggestion()
        del suggestion["y"]
        imdb_suggestion_api.execute.return_value = {"d": [suggestion]}

        results = await collect(strategy, raw_item)

        assert len(results) == 1
        assert results[0][1] == pytest.approx(25.0)

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "raw_item",
        [
            {
                "title": None,
                "translated_title": "Medley",
                "year": 2026,
                "cast": ["Outro Ator"],
            }
        ],
        indirect=["raw_item"],
    )
    async def test_skips_without_cast_intersection(
        self,
        strategy,
        imdb_suggestion_api: mock.AsyncMock,
        raw_item: RawItem,
    ):
        imdb_suggestion_api.execute.return_value = {"d": [build_suggestion()]}

        assert await collect(strategy, raw_item) == []

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "raw_item",
        [
            {
                "title": None,
                "translated_title": "Medley",
                "year": 2026,
                "cast": [ALANA_CABRAL],
            }
        ],
        indirect=["raw_item"],
    )
    async def test_skips_non_title_suggestion(
        self,
        strategy,
        imdb_suggestion_api: mock.AsyncMock,
        raw_item: RawItem,
    ):
        imdb_suggestion_api.execute.return_value = {
            "d": [build_suggestion(qid="person", id="nm7381064")]
        }

        assert await collect(strategy, raw_item) == []
