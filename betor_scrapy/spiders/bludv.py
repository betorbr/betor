import scrapy
import scrapy.http

from betor.providers import bludv
from betor_scrapy.loaders import ProviderLoader
from betor_scrapy.utils import extract_fields

from .provider_spider import ProviderSpider

LISTING_ITEM_URLS_XPATH = (
    "//main[@id='posts']//article//header[contains(@class, 'post-cab')]"
    "//h2[contains(@class, 'post-titulo')]//a/@href"
)


class BludvSpider(ProviderSpider, scrapy.Spider):
    provider = bludv
    name = bludv.slug
    allowed_domains = bludv.domains

    def parse(self, response: scrapy.http.Response):
        if response.xpath(LISTING_ITEM_URLS_XPATH):
            yield from self.parse_page(response)
        else:
            yield from self.parse_item(response)

    def parse_page(self, response: scrapy.http.Response):
        for item_url in response.xpath(LISTING_ITEM_URLS_XPATH).getall():
            yield scrapy.Request(
                item_url,
                meta={"cf_clearance_domain": self.provider.cf_clearance_domain},
            )

    def parse_item(self, response: scrapy.http.Response):
        assert isinstance(response, scrapy.http.TextResponse)
        loader = ProviderLoader(bludv, response=response)
        informacoes_text = [
            t.strip()
            for t in response.xpath(
                "(//div[@class='post']//div[@class='content']//p)[strong]//text()"
            ).getall()
            if t.strip() not in ["", "\n", ":", ">>INFORMAÇÕES<<"]
        ]
        for field, value in extract_fields(informacoes_text):
            loader.add_value(field, value)
        loader.add_xpath(
            "raw_title", "//div[@class='post']//div[@class='title']//h1/text()"
        )
        loader.add_xpath("magnet_uris", "//a[starts-with(@href, 'magnet')]/@href")
        loader.add_xpath(
            "imdb_id",
            "//div[@class='post']//a[starts-with(@href, 'https://www.imdb.com')]/@href",
        )

        unlocker = getattr(self, "bludv_unlocker", None)
        if unlocker:
            for gate_url in response.xpath(
                "//a[contains(@href, '/gate/go/')]/@href"
            ).getall():
                try:
                    magnet_link = unlocker.unlock_gate_url(gate_url, self)
                    if magnet_link:
                        loader.add_value("magnet_uris", magnet_link)
                except Exception as e:
                    self.logger.debug("Failed to unlock gate URL %s: %s", gate_url, e)

        yield loader.load_item()
