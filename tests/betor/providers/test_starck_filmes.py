import pytest

from betor.providers import starck_filmes


class TestStarckFilmesDomains:
    def test_base_url_is_current_domain(self):
        assert starck_filmes.base_url == "https://starckfilmes-v39.com"

    @pytest.mark.parametrize(
        "domain",
        [
            "starckfilmes-v39.com",
            "starckfilmes-v37.com",
            "starckfilmes-v35.com",
        ],
    )
    def test_domains_keep_previous_hosts(self, domain: str):
        assert domain in starck_filmes.domains


class TestStarckFilmesUrls:
    @pytest.mark.parametrize(
        ("page", "expected_url"),
        [
            (1, "https://starckfilmes-v39.com"),
            (2, "https://starckfilmes-v39.com/page/2/"),
            (3, "https://starckfilmes-v39.com/page/3/"),
        ],
    )
    def test_get_page_url(self, page: int, expected_url: str):
        assert starck_filmes.get_page_url(page) == expected_url

    @pytest.mark.parametrize(
        ("query", "page", "expected_url"),
        [
            ("luta", 1, "https://starckfilmes-v39.com/?s=luta"),
            ("luta", 2, "https://starckfilmes-v39.com/page/2/?s=luta"),
        ],
    )
    def test_get_search_url(self, query: str, page: int, expected_url: str):
        assert starck_filmes.get_search_url(query, page) == expected_url
