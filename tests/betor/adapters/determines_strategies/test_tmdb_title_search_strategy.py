from typing import List, Optional
from unittest import mock

import pytest

from betor.adapters.determines_strategies import TmdbTitleSearchStrategy
from betor.entities import RawItem
from betor.enums import ItemType
from betor.external_apis import ITMDBAPI, ITMDBAPIError, ITMDBSearchItemResponse
from betor.types import StrategyResult

MEDLEY: ITMDBSearchItemResponse = {
    "id": "1451022",
    "title": "Medley",
    "original_title": "Medley",
    "year": 2026,
    "overview": None,
    "tmdb_poster_path": None,
    "tmdb_backdrop_path": None,
    "imdb_id": "tt34452103",
    "tmdb_id": 1451022,
    "media_type": "movie",
}


def build_search_item(**fields) -> ITMDBSearchItemResponse:
    item = dict(MEDLEY)
    item.update(fields)
    return item  # type: ignore[return-value]


@pytest.fixture
def itmdb_api() -> mock.AsyncMock:
    return mock.AsyncMock(spec=ITMDBAPI)


@pytest.fixture
def strategy(itmdb_api: mock.AsyncMock) -> TmdbTitleSearchStrategy:
    return TmdbTitleSearchStrategy(itmdb_api)


async def collect(
    strategy: TmdbTitleSearchStrategy, raw_item: RawItem
) -> List[StrategyResult]:
    return [result async for result in strategy(raw_item)]


class TestBuildQueries:
    @pytest.mark.parametrize(
        "raw_item",
        [{"title": "Medley", "translated_title": None}],
        indirect=["raw_item"],
    )
    def test_title_only_uses_english(self, raw_item: RawItem):
        assert list(TmdbTitleSearchStrategy.build_queries(raw_item)) == [
            ("Medley", "en-US")
        ]

    @pytest.mark.parametrize(
        "raw_item",
        [{"title": None, "translated_title": "Medley"}],
        indirect=["raw_item"],
    )
    def test_translated_title_uses_portuguese(self, raw_item: RawItem):
        assert list(TmdbTitleSearchStrategy.build_queries(raw_item)) == [
            ("Medley", "pt-BR")
        ]

    @pytest.mark.parametrize(
        "raw_item",
        [{"title": "Medley", "translated_title": "Medley"}],
        indirect=["raw_item"],
    )
    def test_does_not_repeat_same_query(self, raw_item: RawItem):
        assert list(TmdbTitleSearchStrategy.build_queries(raw_item)) == [
            ("Medley", "pt-BR")
        ]

    @pytest.mark.parametrize(
        "raw_item",
        [{"title": None, "translated_title": None}],
        indirect=["raw_item"],
    )
    def test_without_any_title(self, raw_item: RawItem):
        assert list(TmdbTitleSearchStrategy.build_queries(raw_item)) == []


class TestYearPenalty:
    @pytest.mark.parametrize(
        ("raw_item", "result", "expected"),
        [
            ({"year": 2026}, {"year": 2026}, 1.0),
            ({"year": 2026}, {"year": 2025}, 0.9),
            ({"year": 2026}, {"year": 2027}, 0.9),
            ({"year": 2026}, {"year": 2007}, None),
            ({"year": 2026}, {"year": None}, 0.9),
            ({"year": None}, {"year": 2026}, 0.9),
        ],
        indirect=["raw_item"],
    )
    def test_year_penalty(
        self,
        raw_item: RawItem,
        result: dict,
        expected: Optional[float],
    ):
        assert (
            TmdbTitleSearchStrategy.year_penalty(raw_item, build_search_item(**result))
            == expected
        )


class TestCall:
    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "raw_item",
        [{"title": "Medley", "year": 2026}],
        indirect=["raw_item"],
    )
    async def test_yields_imdb_and_tmdb_ids(
        self,
        strategy: TmdbTitleSearchStrategy,
        itmdb_api: mock.AsyncMock,
        raw_item: RawItem,
    ):
        itmdb_api.search.return_value = [MEDLEY]

        results = await collect(strategy, raw_item)

        assert len(results) == 1
        assert results[0] == (
            strategy,
            100.0,
            "tt34452103",
            "1451022",
            ItemType.movie,
        )
        itmdb_api.search.assert_awaited_once_with("Medley", "en-US")

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "raw_item",
        [{"title": "Medley", "year": 2026}],
        indirect=["raw_item"],
    )
    async def test_breaks_tie_by_year(
        self,
        strategy: TmdbTitleSearchStrategy,
        itmdb_api: mock.AsyncMock,
        raw_item: RawItem,
    ):
        itmdb_api.search.return_value = [
            build_search_item(imdb_id="tt0100001", tmdb_id=670173, year=2007),
            build_search_item(imdb_id="tt33335181", tmdb_id=1446241, year=2024),
            MEDLEY,
            build_search_item(imdb_id=None, tmdb_id=1889886, year=2026),
        ]

        results = await collect(strategy, raw_item)

        assert [(r[2], r[3], r[1]) for r in results] == [
            ("tt34452103", "1451022", 100.0),
            (None, "1889886", 100.0),
        ]

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "raw_item",
        [{"title": "Medley", "year": 2026}],
        indirect=["raw_item"],
    )
    async def test_close_year_is_penalized(
        self,
        strategy: TmdbTitleSearchStrategy,
        itmdb_api: mock.AsyncMock,
        raw_item: RawItem,
    ):
        itmdb_api.search.return_value = [build_search_item(year=2025)]

        results = await collect(strategy, raw_item)

        assert len(results) == 1
        assert results[0][1] == pytest.approx(90.0)

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "raw_item",
        [{"title": "Medley", "year": 2026}],
        indirect=["raw_item"],
    )
    async def test_skips_low_similarity(
        self,
        strategy: TmdbTitleSearchStrategy,
        itmdb_api: mock.AsyncMock,
        raw_item: RawItem,
    ):
        itmdb_api.search.return_value = [
            build_search_item(title="Musical Medley", original_title="Musical Medley")
        ]

        assert await collect(strategy, raw_item) == []

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "raw_item",
        [{"title": "Medley", "year": 2026}],
        indirect=["raw_item"],
    )
    async def test_skips_result_without_ids(
        self,
        strategy: TmdbTitleSearchStrategy,
        itmdb_api: mock.AsyncMock,
        raw_item: RawItem,
    ):
        itmdb_api.search.return_value = [
            build_search_item(id="", imdb_id=None, tmdb_id=None)
        ]

        assert await collect(strategy, raw_item) == []

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "raw_item",
        [{"title": "Medley", "year": 2026}],
        indirect=["raw_item"],
    )
    async def test_yields_none_item_type_without_media_type(
        self,
        strategy: TmdbTitleSearchStrategy,
        itmdb_api: mock.AsyncMock,
        raw_item: RawItem,
    ):
        itmdb_api.search.return_value = [build_search_item(media_type=None)]

        results = await collect(strategy, raw_item)

        assert len(results) == 1
        assert results[0][4] is None

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "raw_item",
        [{"title": "O Instituto", "translated_title": "The Institute", "year": 2026}],
        indirect=["raw_item"],
    )
    async def test_queries_translated_title_as_well(
        self,
        strategy: TmdbTitleSearchStrategy,
        itmdb_api: mock.AsyncMock,
        raw_item: RawItem,
    ):
        itmdb_api.search.return_value = [
            build_search_item(title="The Institute", original_title="The Institute")
        ]

        results = await collect(strategy, raw_item)

        assert itmdb_api.search.await_args_list == [
            mock.call("The Institute", "pt-BR"),
            mock.call("O Instituto", "en-US"),
        ]
        assert len(results) == 1
        assert results[0][1] == 100.0

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "raw_item",
        [{"title": "Medley", "year": 2026}],
        indirect=["raw_item"],
    )
    async def test_api_error_is_not_raised(
        self,
        strategy: TmdbTitleSearchStrategy,
        itmdb_api: mock.AsyncMock,
        raw_item: RawItem,
    ):
        itmdb_api.search.side_effect = ITMDBAPIError()

        assert await collect(strategy, raw_item) == []

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "raw_item",
        [{"title": None, "translated_title": None}],
        indirect=["raw_item"],
    )
    async def test_does_not_search_without_title(
        self,
        strategy: TmdbTitleSearchStrategy,
        itmdb_api: mock.AsyncMock,
        raw_item: RawItem,
    ):
        assert await collect(strategy, raw_item) == []
        itmdb_api.search.assert_not_awaited()
