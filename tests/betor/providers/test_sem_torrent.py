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
