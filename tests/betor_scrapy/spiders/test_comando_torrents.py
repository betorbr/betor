import asyncio
from typing import List

import pytest

from betor_scrapy.spiders.comando_torrents import ComandoTorrentsSpider


async def start_urls(spider: ComandoTorrentsSpider) -> List[str]:
    return [request.url async for request in spider.start()]


class TestComandoTorrentsStartUrls:
    @pytest.mark.parametrize(
        ("kwargs", "expected_urls"),
        [
            ({}, ["https://comando1.com/"]),
            ({"deep": 2}, ["https://comando1.com/", "https://comando1.com/page/2/"]),
            (
                {"q": "matrix"},
                ["https://comando1.com/search/matrix/"],
            ),
            (
                {"q": "matrix", "deep": 2},
                [
                    "https://comando1.com/search/matrix/",
                    "https://comando1.com/search/matrix/page/2/",
                ],
            ),
            (
                {"q": "o senhor dos aneis", "deep": 2},
                [
                    "https://comando1.com/search/o+senhor+dos+aneis/",
                    "https://comando1.com/search/o+senhor+dos+aneis/page/2/",
                ],
            ),
        ],
    )
    def test_start_urls(self, kwargs: dict, expected_urls: List[str]):
        spider = ComandoTorrentsSpider(**kwargs)

        assert asyncio.run(start_urls(spider)) == expected_urls

    @pytest.mark.parametrize(
        "kwargs", [{}, {"deep": 2}, {"q": "matrix"}, {"q": "matrix", "deep": 2}]
    )
    def test_start_urls_have_no_duplicated_slash(self, kwargs: dict):
        spider = ComandoTorrentsSpider(**kwargs)

        for url in asyncio.run(start_urls(spider)):
            assert "//" not in url.split("://", 1)[-1]
