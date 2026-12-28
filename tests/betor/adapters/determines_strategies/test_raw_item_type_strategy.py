import pytest

from betor.adapters.determines_strategies import RawItemTypeStrategy
from betor.entities import RawItem
from betor.enums import ItemType

MAGNET_URI = (
    "magnet:?xt=urn:btih:eea334f773d05c0115d889a7a05db9abc80b00fd"
    "&dn=O.Instituto.S02E07-08.WEB-DL.1080p.x264.DUAL.5.1-STARCKFILMES"
)


@pytest.fixture
def raw_item_type_strategy() -> RawItemTypeStrategy:
    return RawItemTypeStrategy()


class TestScoreTitle:
    @pytest.mark.parametrize(
        "raw_item",
        [{"raw_title": "O Instituto 2ª Temporada Torrent (2026) Dual Áudio"}],
        indirect=["raw_item"],
    )
    def test_season_word_in_raw_title(self, raw_item: RawItem):
        assert RawItemTypeStrategy.score(raw_item) == {ItemType.tv: 100.0}

    @pytest.mark.parametrize(
        "raw_item", [{"title": "The Last Season"}], indirect=["raw_item"]
    )
    def test_season_word_in_title(self, raw_item: RawItem):
        assert RawItemTypeStrategy.score(raw_item) == {ItemType.tv: 100.0}

    @pytest.mark.parametrize(
        "raw_item",
        [{"raw_title": "SÉRIE COMPLETA Torrent"}],
        indirect=["raw_item"],
    )
    def test_series_word_is_case_and_accent_insensitive(self, raw_item: RawItem):
        assert RawItemTypeStrategy.score(raw_item) == {ItemType.tv: 50.0}

    @pytest.mark.parametrize(
        "raw_item",
        [{"raw_title": "Filme O Instituto Torrent (2017)"}],
        indirect=["raw_item"],
    )
    def test_movie_word_in_raw_title(self, raw_item: RawItem):
        assert RawItemTypeStrategy.score(raw_item) == {ItemType.movie: 100.0}

    @pytest.mark.parametrize(
        "raw_item",
        [{"raw_title": "O Instituto 2ª Temporada Torrent"}],
        indirect=["raw_item"],
    )
    def test_accumulates_signals_of_same_type(self, raw_item: RawItem):
        raw_item["title"] = "O Instituto 2 Temporada"
        assert RawItemTypeStrategy.score(raw_item) == {ItemType.tv: 200.0}

    def test_without_signals(self, raw_item: RawItem):
        assert RawItemTypeStrategy.score(raw_item) == {}


class TestScoreSlug:
    @pytest.mark.parametrize(
        "raw_item",
        [{"provider_url": "https://example.com/catalog/o-instituto-2-temporada-2026/"}],
        indirect=["raw_item"],
    )
    def test_season_word_in_slug(self, raw_item: RawItem):
        assert RawItemTypeStrategy.score(raw_item) == {ItemType.tv: 100.0}

    @pytest.mark.parametrize(
        "raw_item",
        [
            {
                "provider_url": (
                    "https://torrent-dos-filmes.example/catalog/"
                    "o-instituto-2-temporada-2026/"
                )
            }
        ],
        indirect=["raw_item"],
    )
    def test_domain_words_are_not_signals(self, raw_item: RawItem):
        # "filmes" no domínio não pode virar sinal de movie
        assert RawItemTypeStrategy.score(raw_item) == {ItemType.tv: 100.0}


class TestScoreMagnetName:
    @pytest.mark.parametrize(
        "raw_item", [{"magnet_uris": [MAGNET_URI]}], indirect=["raw_item"]
    )
    def test_episode_pattern(self, raw_item: RawItem):
        assert RawItemTypeStrategy.score(raw_item) == {ItemType.tv: 100.0}

    @pytest.mark.parametrize(
        "raw_item",
        [
            {
                "magnet_uris": [
                    f"magnet:?xt=urn:btih:{i:040d}&dn=O.Instituto.S02E0{i}.WEB-DL"
                    for i in range(1, 8)
                ]
            }
        ],
        indirect=["raw_item"],
    )
    def test_episode_pattern_accumulates_per_magnet(self, raw_item: RawItem):
        assert RawItemTypeStrategy.score(raw_item) == {ItemType.tv: 700.0}

    @pytest.mark.parametrize(
        "raw_item",
        [
            {
                "magnet_uris": [
                    "magnet:?xt=urn:btih:dd8255ecdc7ca55fb0bbf81323d87062db1f6d1c"
                    "&dn=O.Instituto.S02.1080p.WEB-DL"
                ]
            }
        ],
        indirect=["raw_item"],
    )
    def test_season_only_in_filename(self, raw_item: RawItem):
        assert RawItemTypeStrategy.score(raw_item) == {ItemType.tv: 60.0}

    @pytest.mark.parametrize(
        "raw_item",
        [
            {
                "magnet_uris": [
                    "magnet:?xt=urn:btih:dd8255ecdc7ca55fb0bbf81323d87062db1f6d1c"
                    "&dn=O.Instituto.1x01.1080p.WEB-DL"
                ]
            }
        ],
        indirect=["raw_item"],
    )
    def test_season_episode_x_pattern(self, raw_item: RawItem):
        assert RawItemTypeStrategy.score(raw_item) == {ItemType.tv: 60.0}

    @pytest.mark.parametrize(
        "raw_item",
        [
            {
                "magnet_uris": [
                    "magnet:?xt=urn:btih:dd8255ecdc7ca55fb0bbf81323d87062db1f6d1c"
                    "&dn=O.Instituto.1080p.WEB-DL"
                ]
            }
        ],
        indirect=["raw_item"],
    )
    def test_filename_without_season_or_episode(self, raw_item: RawItem):
        assert RawItemTypeStrategy.score(raw_item) == {}


class TestCall:
    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "raw_item", [{"magnet_uris": [MAGNET_URI]}], indirect=["raw_item"]
    )
    async def test_yields_type_without_ids(
        self, raw_item: RawItem, raw_item_type_strategy: RawItemTypeStrategy
    ):
        results = [
            result
            async for result in raw_item_type_strategy(
                raw_item, imdb_scores={}, tmdb_scores={}
            )
        ]
        assert results == [(raw_item_type_strategy, 100.0, None, None, ItemType.tv)]

    @pytest.mark.asyncio
    async def test_yields_nothing_without_signals(
        self, raw_item: RawItem, raw_item_type_strategy: RawItemTypeStrategy
    ):
        results = [
            result
            async for result in raw_item_type_strategy(
                raw_item, imdb_scores={}, tmdb_scores={}
            )
        ]
        assert results == []
