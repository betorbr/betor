import scrapy
import scrapy.http

from betor.enums import QualityEnum
from betor_scrapy.spiders.bludv import BludvSpider

LISTING_HTML = """
<html>
<body>
<main class="conteudo" id="posts">
<article id="post-1" class="post post-1">
<header class="post-cab">
<h2 class="post-titulo"><a href="https://bludv4.com/primeiro-torrent/">
Primeiro Torrent</a></h2>
</header>
</article>
<article id="post-2" class="post post-2">
<header class="post-cab">
<h2 class="post-titulo"><a href="https://bludv4.com/segundo-torrent/">
Segundo Torrent</a></h2>
</header>
</article>
</main>
<aside class="lateral">
<a class="poster" href="https://bludv4.com/nao-e-listagem/"><span>Poster</span></a>
</aside>
</body>
</html>
"""

ITEM_HTML = """
<html>
<body>
<main class="conteudo" id="posts">
<article id="post-81061" class="post post-81061">
<header class="post-cab">
<h1 class="post-titulo">Ben-Hur: A Série 1ª Temporada Torrent (2026) WEB-DL 1080p
Nacional</h1>
</header>
<div class="conteudo-post">
<div class="bludv-post">
<div class="bp-info">
<div class="bp-cab"><i class="bp-s">&gt;&gt;</i>INFORMAÇÕES<i
class="bp-s">&lt;&lt;</i></div>
<div class="bp-titulo">Ben-Hur: A Série 1ª Temporada</div>
<div class="bp-chips">
<div class="bp-campo bp-imdb"><b>IMDb<i class="bp-dp">:</i></b>
<a href="https://www.imdb.com/pt/title/tt38010918/" target="_blank">9,4</a></div>
<div class="bp-campo bp-ano"><b>Lançamento<i class="bp-dp">:</i></b>
<span class="bp-v"><a href="https://bludv4.com/lancamento/2026/">2026</a></span>
</div>
<div class="bp-campo bp-genero"><b>Gênero<i class="bp-dp">:</i></b>
<a class="bp-g" href="https://bludv4.com/generos/drama/">Drama</a></div>
</div>
<div class="bp-ficha">
<div class="bp-campo bp-original"><b>Título Original<i class="bp-dp">:</i></b>
<span class="bp-v">Ben-Hur: A Série</span></div>
<div class="bp-campo bp-duracao"><b>Duração<i class="bp-dp">:</i></b>
<span class="bp-v">48 Min</span></div>
<div class="bp-campo bp-qualidade"><b>Qualidade<i class="bp-dp">:</i></b>
<span class="bp-v">WEB-DL</span></div>
<div class="bp-campo bp-idioma"><b>Áudio<i class="bp-dp">:</i></b>
<span class="bp-v">Português | Inglês</span></div>
</div>
</div>
</div>
</div>
<div class="bp-bloco bp-download" id="bludv-download">
<a class="bp-btn bp-btn-magnet"
href="magnet:?xt=urn:btih:c0e5986b62b68101601eee3598f7a9db47686867">1080p</a>
</div>
</article>
</main>
</body>
</html>
"""


def make_response(
    html: str, url: str = "https://bludv4.com/"
) -> scrapy.http.HtmlResponse:
    return scrapy.http.HtmlResponse(
        url=url, body=html.encode("utf-8"), encoding="utf-8"
    )


class TestBludvListing:
    def test_parse_listing_yields_item_requests(self):
        spider = BludvSpider()
        results = list(spider.parse(make_response(LISTING_HTML)))

        assert [type(result) for result in results] == [scrapy.Request, scrapy.Request]
        assert [
            result.url for result in results if isinstance(result, scrapy.Request)
        ] == [
            "https://bludv4.com/primeiro-torrent/",
            "https://bludv4.com/segundo-torrent/",
        ]

    def test_parse_page_ignores_poster_links(self):
        spider = BludvSpider()
        item_urls = [
            request.url
            for request in spider.parse_page(make_response(LISTING_HTML))
            if isinstance(request, scrapy.Request)
        ]

        assert "https://bludv4.com/nao-e-listagem/" not in item_urls


class TestBludvItem:
    def test_parse_item_yields_no_listing_requests(self):
        spider = BludvSpider()
        results = list(
            spider.parse(
                make_response(ITEM_HTML, "https://bludv4.com/ben-hur-torrent/")
            )
        )

        assert not any(isinstance(result, scrapy.Request) for result in results)

    def test_parse_item_extracts_informacoes_fields(self):
        spider = BludvSpider()
        (item,) = spider.parse(
            make_response(ITEM_HTML, "https://bludv4.com/ben-hur-torrent/")
        )
        item = dict(item)

        assert (
            item["raw_title"]
            == "Ben-Hur: A Série 1ª Temporada Torrent (2026) WEB-DL 1080p Nacional"
        )
        assert item["translated_title"] == "Ben-Hur: A Série 1ª Temporada"
        assert item["title"] == "Ben-Hur: A Série"
        assert item["year"] == 2026
        assert item["qualitys"] == {QualityEnum.webdl}
        assert item["languages"] == {"pt", "en"}
        assert item["imdb_id"] == "tt38010918"
        assert item["magnet_uris"] == [
            "magnet:?xt=urn:btih:c0e5986b62b68101601eee3598f7a9db47686867"
        ]
