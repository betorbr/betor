from typing import List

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

    @classmethod
    def extract_informacoes_text(cls, response: scrapy.http.TextResponse) -> List[str]:
        """Monta os pares rótulo/valor do bloco `>>INFORMAÇÕES<<` do tema 2026.

        Cada campo é um `div.bp-campo` com o rótulo em `<b>` e o valor em
        `span.bp-v` (texto) ou nos links do próprio campo (IMDb, ano e gênero).
        """
        informacoes_text: List[str] = []
        campos = response.xpath(
            "//div[contains(concat(' ', normalize-space(@class), ' '), ' bp-info ')]"
            "//div[contains(concat(' ', normalize-space(@class), ' '), ' bp-campo ')]"
        )
        for campo in campos:
            label = " ".join(
                text.strip()
                for text in campo.xpath(".//b//text()").getall()
                if text.strip()
            )
            value = " ".join(
                text.strip()
                for text in campo.xpath(
                    ".//*[contains(@class, 'bp-v')]//text()"
                ).getall()
                if text.strip()
            )
            if not value:
                value = " | ".join(
                    text.strip()
                    for text in campo.xpath(".//a//text()").getall()
                    if text.strip()
                )
            if label and value:
                informacoes_text.extend([label, value])
        return informacoes_text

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
        for field, value in extract_fields(self.extract_informacoes_text(response)):
            loader.add_value(field, value)
        loader.add_xpath(
            "raw_title",
            "//article//header[contains(@class, 'post-cab')]"
            "//h1[contains(@class, 'post-titulo')]//text()",
        )
        loader.add_xpath(
            "translated_title",
            "//div[contains(concat(' ', normalize-space(@class), ' '), ' bp-info ')]"
            "//div[contains(concat(' ', normalize-space(@class), ' '), ' bp-titulo ')]"
            "//text()",
        )
        loader.add_xpath("magnet_uris", "//a[starts-with(@href, 'magnet')]/@href")
        loader.add_xpath(
            "imdb_id",
            "//div[contains(concat(' ', normalize-space(@class), ' '), ' bp-campo ')"
            " and contains(concat(' ', normalize-space(@class), ' '), ' bp-imdb ')]"
            "//a[starts-with(@href, 'https://www.imdb.com')]/@href",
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
