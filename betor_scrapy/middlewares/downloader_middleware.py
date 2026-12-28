import scrapy.crawler
import scrapy.http
import scrapy.signals


class BetorScrapyDownloaderMiddleware:
    def __init__(self, crawler: scrapy.crawler.Crawler) -> None:
        self.crawler = crawler

    @classmethod
    def from_crawler(cls, crawler: scrapy.crawler.Crawler):
        s = cls(crawler)
        crawler.signals.connect(s.spider_opened, signal=scrapy.signals.spider_opened)
        return s

    def process_request(self, request: scrapy.http.Request):
        return None

    def process_response(
        self,
        request: scrapy.http.Request,
        response: scrapy.http.Response,
    ):
        return response

    def process_exception(self, request: scrapy.http.Request, exception: Exception):
        pass

    def spider_opened(self, spider: scrapy.Spider):
        spider.logger.info("Spider opened: %s" % spider.name)
