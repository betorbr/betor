from typing import List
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
            pytest.approx(100.5),  # 100 de similaridade + bônus de ano exato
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
            ("tt0100001", "670173", pytest.approx(5.0 + 1 / 21)),
            ("tt33335181", "1446241", pytest.approx(90.25)),
            ("tt34452103", "1451022", pytest.approx(100.5)),
            (None, "1889886", pytest.approx(100.5)),
        ]

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "raw_item",
        [{"title": "らんま1/2", "translated_title": None, "year": 2026}],
        indirect=["raw_item"],
    )
    async def test_breaks_name_tie_by_closest_year(
        self,
        strategy: TmdbTitleSearchStrategy,
        itmdb_api: mock.AsyncMock,
        raw_item: RawItem,
    ):
        """Caso Ranma1/2: remake e original têm o mesmo nome e o mesmo tipo.

        As duas séries empatam na similaridade (1.0) e a regra de temporada zera
        a distância de ano para série, então quem decide é o bônus de
        proximidade: 2024 (2 anos) ganha de 1989 (37 anos).
        """
        itmdb_api.search.return_value = [
            build_search_item(
                title="Ranma ½",
                original_title="らんま1/2",
                media_type="tv",
                year=1989,
                imdb_id="tt0096686",
                tmdb_id=57706,
            ),
            build_search_item(
                title="Ranma1/2",
                original_title="らんま1/2",
                media_type="tv",
                year=2024,
                imdb_id="tt32766897",
                tmdb_id=259140,
            ),
        ]

        results = await collect(strategy, raw_item)

        scores = {r[2]: r[1] for r in results}
        assert scores["tt0096686"] == pytest.approx(100.0 + 1 / 39)
        assert scores["tt32766897"] == pytest.approx(100.0 + 1 / 4)
        assert scores["tt32766897"] > scores["tt0096686"]

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "raw_item",
        [{"title": "Medley", "year": 2026}],
        indirect=["raw_item"],
    )
    async def test_far_year_is_penalized_but_not_discarded(
        self,
        strategy: TmdbTitleSearchStrategy,
        itmdb_api: mock.AsyncMock,
        raw_item: RawItem,
    ):
        itmdb_api.search.return_value = [build_search_item(year=2007)]

        results = await collect(strategy, raw_item)

        assert len(results) == 1
        assert results[0][1] == pytest.approx(5.0 + 1 / 21)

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
        assert results[0][1] == pytest.approx(95.0 + 1 / 3)

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "raw_item",
        [{"title": "The Institute", "year": 2026}],
        indirect=["raw_item"],
    )
    async def test_does_not_penalize_a_newer_season_of_an_older_series(
        self,
        strategy: TmdbTitleSearchStrategy,
        itmdb_api: mock.AsyncMock,
        raw_item: RawItem,
    ):
        itmdb_api.search.return_value = [
            build_search_item(
                title="The Institute",
                original_title="The Institute",
                media_type="tv",
                year=2025,
                imdb_id="tt10946316",
                tmdb_id=253372,
            ),
            build_search_item(
                title="The Institute",
                original_title="The Institute",
                media_type="movie",
                year=2022,
                imdb_id="tt12985010",
                tmdb_id=945383,
            ),
        ]

        results = await collect(strategy, raw_item)

        assert [(r[2], r[4], r[1]) for r in results] == [
            ("tt10946316", ItemType.tv, pytest.approx(100.0 + 1 / 3)),
            ("tt12985010", ItemType.movie, pytest.approx(80.0 + 1 / 6)),
        ]

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "raw_item",
        [{"title": None, "translated_title": "Medley", "year": 2026}],
        indirect=["raw_item"],
    )
    async def test_resolves_item_with_only_translated_title(
        self,
        strategy: TmdbTitleSearchStrategy,
        itmdb_api: mock.AsyncMock,
        raw_item: RawItem,
    ):
        itmdb_api.search.return_value = [MEDLEY]

        results = await collect(strategy, raw_item)

        assert [(r[2], r[3], r[4]) for r in results] == [
            ("tt34452103", "1451022", ItemType.movie)
        ]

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
        assert results[0][1] == pytest.approx(100.5)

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
