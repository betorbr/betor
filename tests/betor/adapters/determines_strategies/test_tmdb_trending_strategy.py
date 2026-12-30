from typing import Callable, Dict, List
from unittest import mock

import pytest

from betor.adapters.determines_strategies import TmdbTrendingStrategy
from betor.entities import RawItem
from betor.enums import ItemType
from betor.external_apis import TMDBTrendingAPI
from betor.types import StrategyResult

MEDLEY = {
    "adult": False,
    "backdrop_path": "/yFrRaH31s5ujslZpYJmSdLrlH4M.jpg",
    "genre_ids": [18],
    "id": 1451022,
    "original_language": "pt",
    "original_name": "Medley",
    "overview": "Em uma pequena cidade do interior...",
    "popularity": 3.6049,
    "poster_path": "/eMDzNDggKdXby6cOfDBIeWFIvl0.jpg",
    "release_date": "2026-10-29",
    "first_air_date": "",
    "name": "Medley",
    "video": False,
    "vote_average": 0.0,
    "vote_count": 0,
    "media_id": "67dad4d983d5f32a576cb7a9",
    "media_type": "movie",
}


def build_result(**fields) -> dict:
    result = dict(MEDLEY)
    result.update(fields)
    return result


def only_for_query(query: str, *results) -> Callable[[str], Dict]:
    """Responde só na query esperada (build_queries gera title+year e title)."""

    def execute(received_query: str) -> dict:
        return {"results": list(results) if received_query == query else []}

    return execute


@pytest.fixture
def tmdb_trending_api() -> mock.AsyncMock:
    return mock.AsyncMock(spec=TMDBTrendingAPI)


@pytest.fixture
def strategy(tmdb_trending_api: mock.AsyncMock) -> TmdbTrendingStrategy:
    return TmdbTrendingStrategy(tmdb_trending_api)


async def collect(
    strategy: TmdbTrendingStrategy, raw_item: RawItem
) -> List[StrategyResult]:
    return [result async for result in strategy(raw_item)]


class TestItemType:
    @pytest.mark.parametrize(
        ("media_type", "expected"),
        [
            ("movie", ItemType.movie),
            ("tv", ItemType.tv),
            ("person", None),
            (None, None),
        ],
    )
    def test_item_type(self, media_type, expected):
        assert TmdbTrendingStrategy.item_type({"media_type": media_type}) == expected  # type: ignore[typeddict-item]


class TestCall:
    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "raw_item",
        [{"title": "Medley", "translated_title": None, "year": 2026}],
        indirect=["raw_item"],
    )
    async def test_scores_exact_year(
        self,
        strategy: TmdbTrendingStrategy,
        tmdb_trending_api: mock.AsyncMock,
        raw_item: RawItem,
    ):
        tmdb_trending_api.execute.side_effect = only_for_query("Medley 2026", MEDLEY)

        results = await collect(strategy, raw_item)

        assert [(r[3], r[4], r[1]) for r in results] == [
            ("1451022", ItemType.movie, pytest.approx(100.5))
        ]

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "raw_item",
        [{"title": "Medley", "translated_title": None, "year": 2026}],
        indirect=["raw_item"],
    )
    async def test_penalizes_other_years(
        self,
        strategy: TmdbTrendingStrategy,
        tmdb_trending_api: mock.AsyncMock,
        raw_item: RawItem,
    ):
        tmdb_trending_api.execute.return_value = {
            "results": [
                build_result(id=670173, release_date="2007-01-01"),
                build_result(id=1446241, release_date="2024-01-01"),
                MEDLEY,
            ]
        }

        results = await collect(strategy, raw_item)

        scores = {r[3]: r[1] for r in results}
        assert scores["670173"] == pytest.approx(5.0 + 1 / 21)
        assert scores["1446241"] == pytest.approx(90.25)
        assert scores["1451022"] == pytest.approx(100.5)

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "raw_item",
        [{"title": "The Institute", "translated_title": None, "year": 2026}],
        indirect=["raw_item"],
    )
    async def test_does_not_penalize_newer_season_of_an_older_series(
        self,
        strategy: TmdbTrendingStrategy,
        tmdb_trending_api: mock.AsyncMock,
        raw_item: RawItem,
    ):
        series = build_result(
            id=253372,
            media_type="tv",
            name="The Institute",
            original_name="The Institute",
            release_date="",
            first_air_date="2025-09-01",
        )
        tmdb_trending_api.execute.side_effect = only_for_query(
            "The Institute 2026", series
        )

        results = await collect(strategy, raw_item)

        assert [(r[3], r[4], r[1]) for r in results] == [
            ("253372", ItemType.tv, pytest.approx(100.0 + 1 / 3))
        ]

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "raw_item",
        [{"title": "Medley", "translated_title": None, "year": 2026}],
        indirect=["raw_item"],
    )
    async def test_ignores_non_title_results(
        self,
        strategy: TmdbTrendingStrategy,
        tmdb_trending_api: mock.AsyncMock,
        raw_item: RawItem,
    ):
        tmdb_trending_api.execute.return_value = {
            "results": [
                "some-token",
                build_result(media_type="person"),
                build_result(name="Unchained Medley", original_name="Unchained Medley"),
            ]
        }

        assert await collect(strategy, raw_item) == []

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "raw_item",
        [{"title": "Medley", "translated_title": None, "year": 2026}],
        indirect=["raw_item"],
    )
    async def test_penalizes_unknown_year(
        self,
        strategy: TmdbTrendingStrategy,
        tmdb_trending_api: mock.AsyncMock,
        raw_item: RawItem,
    ):
        tmdb_trending_api.execute.return_value = {
            "results": [build_result(release_date="", first_air_date="")]
        }

        results = await collect(strategy, raw_item)

        assert results
        assert all(r[1] == pytest.approx(50.0) for r in results)
