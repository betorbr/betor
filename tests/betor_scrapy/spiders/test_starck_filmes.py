import pytest
from scrapy.http import HtmlResponse

from betor.adapters.determines_strategies import RawItemTypeStrategy
from betor.enums import ItemType, QualityEnum
from betor_scrapy.spiders.starck_filmes import StarckFilmesSpider


class TestStarckFilmesUnlock:
    @pytest.mark.parametrize(
        (
            "url",
            "expected_btih",
            "expected_name",
        ),
        [
            (
                "https://filmedl.com/?xid=bnRWRwFyJnPTbXNmVBVkJ0cTOCJjUG9zJ4QTdSJDUG1yb1R3ciBmUl4yb6RiYn5nRzRydpYGaWVDNhprbjZHMXRGIoUuL1ZnOmNT5pgpJ2eTYCNj5BYuOyZDYXAjQlYlM4MkM0ZTEhA2bxOmNT5jYvA5dxJWZT5WJjVGZlYSMWZz50Uuc5bjO31GVoYud3YHY2RTUwlmJkdTYHNjIBQ9J3dTNWJjRGgwJ2JTOTJDNGYBd3JHJTJmJhRGYuJ2PTtUJldGcldibH53J2JhcnYma2FWtwUlaucGZilS5t5vLNcmYGNWVv5ubkdSeHUSJz5hQTYTZ2YXt5UyNuLjUmkH9lJyMpZkbyZWUhVzbpQmcT5mEv8zduMWQz52cjFlZzMSYkZWZ01hclbjbm1n51RvZvdHLWAl5lMjMwZ0MSE0ZlU0MwckMjYS1l5oMXdkRHZUR1IwNtcCRy5EU0wzcuQmMSFTUrAye4RCMi5HUjAycuRmenlDRtIyL2YmNWlCNz5rdEZCVXUUJzFzQMLTLmEj1zUsMuczM3cSVl1iMTLkVmZE5hFlbSdnQCV0UutzYGQ2STlUQhx0cNMiRyZVU0MycmRjem1GF1wuZ9bHNmAz9lc1M0b0OmETNlIlM2JkMnYjRlAyM5PkJXZnVlRkeycHPCBXUsVzbkQ2cSRCUpUyZzRSQi5SUvUycyRmRmci1lUhMyc0RnEnR2IpOubTbiYD15UnJuZTYWJ2JGEoYlYWMX50JuEkb2d3OCVT5uYlY5d2JSUTUmJzdGQHYTIWI951a1JHbTRmJ0NGcpYHYWMX5lI1Mmb0dmEHNlIpM9YkdXYWIlRmMwdkJHZTI0N9cBdmJWFTRjJwaGJ2JTVTNyJBLGJndTlTJlYGbuJWdTVHJrJGehZWaXV3ZkghaubWYi035uJpYpb2bS9SUt5zJpQTcTN3YBQ5NlNDMjQ0kzElJxMTMkJzZGMhY3bWJn5TVuJubGY3Y2VWlu5hYuc2biU3ZmV0ducHYjI219U1dmZWdHRHAwIlJ9MTd0NWEBRlJwMTJkJTYGNlJBMTJkJTZGJ0dGcHJmRTFrJjMGaic25DVuJyYwLmLmFnJvBpb1cmYmxmtpxlbpbmYnV3dzRhZybXYGJWQ2NuarZWZGNXUlIlLuMme0NHEvl2b6OSJTUTYzN5QBJTNTYjJ5kGN2YjOWkS5lUuMybkR3ZmVhFubuYmd25WUv5mdjdWaH5WIjF9ZydQJW",
                "urn:btih:c0e5986b62b68101601eee3598f7a9db47686867",
                "Georgie.e.Mandy.Seu.Primeiro.Casamento.S03E01",
            ),
            (
                "https://filmedl.com/?xid=bi5WUjFyZnRSbnZmR0Vyc0YjOW1jN19rZ4ZHdXADJl1zM1L0cmEm1l4sM6ckY3YnVlRiMpLkamZD50olc3dmZCFmUjYza2Q2MTVGQyN0LjMmNyZDUuIyazRXNmgDFuEub3bmMmVz90Z1JkbTYmNmNBMlNzJjNnkDR2kyO0PSMXUzVykkRwcmYCFjUuUzb0QmNS9GU1MybzRmZiNjUlJyJkRnMnRjRycyP3YXYWVTNkArcwZCJXUmIzRuQuYSPmUUlydyRlaib2U3VyJuRndma2VWF4UscuZGZCxS5v5kZNZGYSlWUl5zLkQmeT9SYy55ZTNyZjUXkzUlQuMTUkYHZ5JhNpbjbmkW5lVvMpdkcWZm5h8jbuZmQS52ZvF0dzcWYj5W1j11ZlZSbHZnA0RlcvMjL01lEoMldwMHMkR0YwUlJwMTMkNiZB50JXcTRmJUFGIjJtaTR2JEVGwyduLHMmJT9hAwY4Z2MWtH5lA0cuciem5DF2Ijc2amN3FCIw5uaEbGV3lUJtFnLMJmLTNjNvUBbuMSMTUSMz1zQTNTVyYEU5FyNSRjQmk0FltuMGbkSmZU9hx1bNbmRm5VNvMldmJWen5GRjwyZ9PSNXZzV0Ukc4cjNC1TU1MzZyQHOSADUlAyM3R0JiEnUlRyMyRkPnYXRlV0MkakczZCIwUuMzbnQmASJuUhcybHR2Vi5iUsbyaGRWlm5jVld2cHY2JWVh4yYud2amtWll0jclZiMS5054Eje2bXO2oT0lYlM5M0J0ETE2J2OGOTYTYWY555J1JTbTJmJGNGYpYWYW5X51Iubmbmd3NHVpIuY9YXd2IWUmFmdwdHJHITI9N9dBdWJWRTRwJwJGJTJTNTNBJBJGJTcTJiJG5GJsJTNTJSJG5GdjbTY3QSBuUldzbHQiJT5hYza5d3NGgjVukhYlb3MHJkRpZobhLSbn5nNpVpcuJ3YTQ2NllBMhO0cDEiAxZlM0MzckMjZ31hJ1bTZmJH5GAvYldWMW5051EjblZmMSNkZpY0YlcXMjIk1mZod1dHNHIiR95wd0cWcyRmUwFzJrQTeSNCUB5yJjRTciJmUGlyJtRTLnJmRGlybzYWdWFCNyUrdzZGQXlTIuEuLzeWMWdzVlctYlZmMWhkthZ5chZmbWRmR05pLvbmdSVW515jJjbTZ2NS0BZlM0Mjc0UjEl10MoNkdDZHMhRlbwMnckVyZuUhYzb2QmlS5hUvcydgRW",
                "urn:btih:7ff60cc42341736dbc3494390b544c3f2d277a00",
                "Georgie.e.Mandy.Seu.Primeiro.Casamento.S03E02",
            ),
        ],
    )
    def test_unlock_filmedl_link_ok(
        self, url: str, expected_btih: str, expected_name: str
    ):
        result = StarckFilmesSpider.unlock_filmedl_link(url)
        assert result is not None
        assert result.startswith("magnet:?")
        assert expected_btih in result
        assert expected_name in result

    def test_unlock_filmedl_link_missing_id(self):
        assert (
            StarckFilmesSpider.unlock_filmedl_link("https://filmedl.com/?refsite=bludv")
            is None
        )

    def test_unlock_filmedl_link_invalid(self):
        assert (
            StarckFilmesSpider.unlock_filmedl_link("https://filmedl.com/?xid=invalid!")
            is None
        )


MEDLEY_MAGNET = (
    "magnet:?xt=urn:btih:c5063bfb1a236da78f894ee3cfddf92b5e35ef1a"
    "&dn=Medley.2026.WEB-DL.1080p.x264.NACIONAL.5.1-STARCKFILMES"
)
INSTITUTO_MAGNET = (
    "magnet:?xt=urn:btih:76697aff8cc9e080b5a7c765f70099f1de15ec53"
    "&dn=O.Instituto.S02E01.WEB-DL.1080p.x264.DUAL.5.1-STARCKFILMES"
)

MOVIE_PAGE = f"""
<div class="main-title">
    <h1>Medley Torrent (2026) Nacional Download</h1>
    <div class="infos">
        <a href="https://starckfilmes-v39.com/?year=2026">2026,</a>
        <a href="https://starckfilmes-v39.com/?resolution=1080p">1080p,</a>
        <a href="https://starckfilmes-v39.com/?genre=a%C3%A7%C3%A3o">Ação,</a>
        <a href="https://starckfilmes-v39.com/?type=filme">Filmes</a>
    </div>
</div>
<div class="post-description">
    <h2 class="post-title">Medley</h2>
    <p><span>Nome Original:</span><span>Medley</span></p>
    <p><span>Lançamento:</span><span>2026</span></p>
    <p><span>Idioma:</span><span>Português</span></p>
    <p><span>Legenda:</span><span>PT-BR</span></p>
</div>
<a href="{MEDLEY_MAGNET}">Download</a>
"""

SERIES_PAGE = f"""
<div class="main-title">
    <h1>12 12 12 1ª Temporada Torrent (2026) Dual Áudio Download</h1>
    <div class="infos">
        <a href="https://starckfilmes-v39.com/?year=2026">2026,</a>
        <a href="https://starckfilmes-v39.com/?resolution=1080p">1080p,</a>
        <a href="https://starckfilmes-v39.com/?type=filme">Filmes</a>
    </div>
</div>
<div class="post-description">
    <h2 class="post-title">12 12 12 1ª Temporada</h2>
    <p><span>Nome Original:</span><span>12 12 12</span></p>
    <p><span>Lançamento:</span><span>2026</span></p>
    <p><span>Idioma:</span><span>Português</span></p>
</div>
<a href="{INSTITUTO_MAGNET}">Download</a>
"""

PAGE_WITHOUT_INFOS = """
<div class="main-title">
    <h1>Medley Torrent (2026) Nacional Download</h1>
</div>
<div class="post-description">
    <h2 class="post-title">Medley</h2>
    <p><span>Nome Original:</span><span>Medley</span></p>
    <p><span>Lançamento:</span><span>2025</span></p>
</div>
"""

PAGE_WITHOUT_LANCAMENTO = f"""
<div class="main-title">
    <h1>Medley Torrent (2026) Nacional Download</h1>
    <div class="infos">
        <a href="https://starckfilmes-v39.com/?year=2026">2026,</a>
        <a href="https://starckfilmes-v39.com/?resolution=720p">720p</a>
    </div>
</div>
<div class="post-description">
    <h2 class="post-title">Medley</h2>
    <p><span>Nome Original:</span><span>Medley</span></p>
</div>
<a href="{MEDLEY_MAGNET}">Download</a>
"""


def build_response(body: str, slug: str = "medley-2026-17-12-2026"):
    return HtmlResponse(
        url=f"https://starckfilmes-v39.com/catalog/{slug}",
        body=body.encode(),
        encoding="utf-8",
    )


def parse_item(
    spider: StarckFilmesSpider, body: str, slug: str = "medley-2026-17-12-2026"
):
    items = list(spider.parse_item(build_response(body, slug)))
    assert len(items) == 1
    return items[0]


@pytest.fixture
def spider() -> StarckFilmesSpider:
    return StarckFilmesSpider()


class TestStarckFilmesItemInfos:
    def test_movie_page(self, spider: StarckFilmesSpider):
        item = parse_item(spider, MOVIE_PAGE)

        assert item["title"] == "Medley"
        assert item["raw_title"] == "Medley Torrent (2026) Nacional Download"
        assert item["year"] == 2026
        assert item["qualitys"] == {QualityEnum.r1080p}
        assert item["languages"] == {"pt"}
        assert item["magnet_uris"] == [MEDLEY_MAGNET]

    def test_series_page_keeps_item_type_signal(self, spider: StarckFilmesSpider):
        item = parse_item(
            spider,
            SERIES_PAGE,
            slug="12-12-12-1-temporada-2026-13-11-2026",
        )

        assert item["title"] == "12 12 12"
        assert item["year"] == 2026
        assert item["qualitys"] == {QualityEnum.r1080p}
        signals = RawItemTypeStrategy.score(item.to_raw_item())
        assert signals[ItemType.tv] >= 100.0
        assert ItemType.movie not in signals

    def test_year_falls_back_to_infos(self, spider: StarckFilmesSpider):
        item = parse_item(spider, PAGE_WITHOUT_LANCAMENTO)

        assert item["year"] == 2026
        assert item["qualitys"] == {QualityEnum.r720p}

    def test_page_without_infos(self, spider: StarckFilmesSpider):
        item = parse_item(spider, PAGE_WITHOUT_INFOS)

        assert item["year"] == 2025
        assert not item.get("qualitys")
