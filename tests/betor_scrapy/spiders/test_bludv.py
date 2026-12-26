import scrapy
import scrapy.http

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
