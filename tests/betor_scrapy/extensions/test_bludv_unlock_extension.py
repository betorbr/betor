from unittest.mock import MagicMock, patch

import pytest
import torf

from betor_scrapy.extensions.bludv_unlock_extension import UnlockBludvGateExtension


class TestUnlockBludvGateExtension:
    def test_extract_magnet(self):
        html = '<html><body><script>var u="magnet:?xt=urn:btih:123456&dn=Test";</script></body></html>'
        assert (
            UnlockBludvGateExtension._extract_magnet(html)
            == "magnet:?xt=urn:btih:123456&dn=Test"
        )

    def test_extract_magnet_fallback(self):
        html = (
            '<html><body><a href="magnet:?xt=urn:btih:7890">Download</a></body></html>'
        )
        assert (
            UnlockBludvGateExtension._extract_magnet(html) == "magnet:?xt=urn:btih:7890"
        )

    def test_extract_magnet_none(self):
        html = "<html><body>No magnet here</body></html>"
        assert UnlockBludvGateExtension._extract_magnet(html) is None

    def test_extract_magnet_unescapes_html_entities(self):
        html = (
            '<script>var u="magnet:?xt=urn:btih:fc55295b37b371a3fabc79c74ff33be8f544ffbc'
            "&amp;dn=Ebenezer%20e%20os%20Fantasmas&amp;tr=udp%3A%2F%2Ftracker.test%3A80"
            '";</script>'
        )
        assert UnlockBludvGateExtension._extract_magnet(html) == (
            "magnet:?xt=urn:btih:fc55295b37b371a3fabc79c74ff33be8f544ffbc"
            "&dn=Ebenezer%20e%20os%20Fantasmas&tr=udp%3A%2F%2Ftracker.test%3A80"
        )

    def test_extract_magnet_fallback_unescapes_html_entities(self):
        html = '<a href="magnet:?xt=urn:btih:7890&amp;dn=Filme%202026">Download</a>'
        assert (
            UnlockBludvGateExtension._extract_magnet(html)
            == "magnet:?xt=urn:btih:7890&dn=Filme%202026"
        )

    def test_extract_magnet_is_parseable_by_torf(self):
        """O valor extraído precisa passar no `torf`, senão o item não é criado."""
        html = (
            '<script>var u="magnet:?xt=urn:btih:fc55295b37b371a3fabc79c74ff33be8f544ffbc'
            "&amp;dn=Ebenezer%20e%20os%20Fantasmas&amp;xl=2957371411"
            '&amp;tr=udp%3A%2F%2Ftracker.test%3A80";</script>'
        )
        magnet_uri = UnlockBludvGateExtension._extract_magnet(html)
        assert magnet_uri
        magnet = torf.Magnet.from_string(magnet_uri)
        assert magnet.dn == "Ebenezer e os Fantasmas"
        assert magnet.xt == "urn:btih:fc55295b37b371a3fabc79c74ff33be8f544ffbc"

    def test_from_crawler_assertion(self):
        crawler = MagicMock()
        crawler.settings.get.return_value = None
        with pytest.raises(
            AssertionError, match="FLARESOLVERR_BASE_URL must be defined"
        ):
            UnlockBludvGateExtension.from_crawler(crawler)

    @patch("betor_scrapy.extensions.bludv_unlock_extension.httpx.post")
    def test_unlock_gate_url_cached_token_success(self, mock_post):
        ext = UnlockBludvGateExtension("https://flaresolverr.betor.top")
        ext.cached_token = "testtoken123"
        ext.session_id = "test-session"

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "solution": {
                "response": '<html><script>var u="magnet:?xt=urn:btih:cached";</script></html>'
            }
        }
        mock_post.return_value = mock_response

        spider = MagicMock()
        spider.provider.base_url = "https://bludv4.com"
        magnet = ext.unlock_gate_url(
            "https://bludv4.com/gate/go/4ec7175a6d672816?p=81366", spider
        )

        assert magnet == "magnet:?xt=urn:btih:cached"
        mock_post.assert_called_once()
        callback_url = mock_post.call_args.kwargs["json"]["url"]
        assert callback_url == (
            "https://bludv4.com/gate/callback?token=testtoken123&ref=4ec7175a6d672816"
        )
