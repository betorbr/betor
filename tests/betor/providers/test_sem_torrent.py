import pytest

from betor.providers import sem_torrent


class TestSemTorrentUrls:
    @pytest.mark.parametrize(
        ("page", "expected_url"),
        [
            (1, "https://semtorrent.com"),
            (2, "https://semtorrent.com/pagina/2/"),
            (3, "https://semtorrent.com/pagina/3/"),
        ],
    )
    def test_get_page_url(self, page: int, expected_url: str):
        assert sem_torrent.get_page_url(page) == expected_url

    @pytest.mark.parametrize(
        ("query", "page", "expected_url"),
        [
            ("luta", 1, "https://semtorrent.com/index.php?busca=luta"),
            ("luta", 2, "https://semtorrent.com/pesquisa/luta/pagina/2/"),
            ("a luta", 1, "https://semtorrent.com/index.php?busca=a+luta"),
        ],
    )
    def test_get_search_url(self, query: str, page: int, expected_url: str):
        assert sem_torrent.get_search_url(query, page) == expected_url
