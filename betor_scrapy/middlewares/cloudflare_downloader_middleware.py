import json
import random
from typing import List, Optional, TypedDict, cast

import scrapy
import scrapy.crawler
import scrapy.http
import twisted.internet.error

from betor_scrapy.extensions import FlareSolverrExtension


class FlareSolverrSolutionCookie(TypedDict):
    domain: str
    expiry: int
    name: str
    value: str


class FlareSolverrSolution(TypedDict):
    url: str
    status: int
    cookies: List[FlareSolverrSolutionCookie]
    userAgent: str
    headers: dict
    response: str


class CloudflareDownloaderMiddleware:
    def __init__(self, crawler: scrapy.crawler.Crawler) -> None:
        self.crawler = crawler

    @classmethod
    def from_crawler(
        cls, crawler: scrapy.crawler.Crawler
    ) -> "CloudflareDownloaderMiddleware":
        return cls(crawler)

    @property
    def spider(self) -> scrapy.Spider:
        spider = self.crawler.spider
        assert spider is not None, "Spider is not available"
        return spider

    def solves_cloudflare(
        self,
        request: scrapy.Request,
        response_flags: List[str] = [],
    ):
        spider = self.spider
        flaresolverr_base_url: Optional[str] = self.crawler.settings.get(
            "FLARESOLVERR_BASE_URL"
        )
        if not flaresolverr_base_url:
            spider.logger.warning("Skip FlareSolverr, base URL not setted!")
            return None
        flaresolverr: Optional[FlareSolverrExtension] = getattr(
            spider, "flaresolverr", None
        )
        assert flaresolverr, "Flaresolverr extension not initialized"
        assert self.crawler.stats, "Stats collector not available"
        cf_clearance_domain = request.meta.get("cf_clearance_domain")
        if cf_clearance_domain and (
            requests_session := flaresolverr.get_cf_clearance_session(
                cf_clearance_domain
            )
        ):
            spider.logger.info("Try solve with CF clearance...")
            try:
                res = requests_session.get(request.url, timeout=5)
                if res.ok:
                    headers = res.headers
                    headers.pop("Content-Encoding", None)
                    self.crawler.stats.inc_value(
                        "cf_downloader/solved_with_cf_clearance"
                    )
                    return scrapy.http.HtmlResponse(
                        url=request.url,
                        status=res.status_code,
                        headers=headers,
                        body=res.text,
                        request=request,
                        encoding="utf-8",
                        flags=["cf_clearance", *response_flags],
                    )
            except Exception as e:
                self.crawler.stats.inc_value("cf_downloader/failed_with_cf_clearance")
                spider.logger.error("Failed to solve with CF clearance: %s", e)
        available_sessions = flaresolverr.get_available_sessions()
        if not available_sessions:
            spider.logger.warning(
                "Skip FlareSolverr, no session available for this spider!"
            )
            return None
        self.crawler.stats.inc_value("cf_downloader/solves_with_flaresolverr")
        session = random.choice(sorted(available_sessions))
        spider.logger.debug("selected session -> %s", session)
        return scrapy.http.Request(
            f"{flaresolverr_base_url}/v1",
            request.callback,
            "POST",
            {"Content-type": "application/json"},
            json.dumps(
                {
                    "cmd": f"request.{request.method.lower()}",
                    "url": request.url,
                    "session": session,
                    "disableMedia": True,
                }
            ),
            meta={
                "download_slot": session,
                "allow_offsite": True,
                "original_request": request,
                **request.meta,
            },
            errback=request.errback,
            flags=["flaresolverr", *request.flags],
            cb_kwargs=request.cb_kwargs,
        )

    def process_response(
        self,
        request: scrapy.http.Request,
        response: scrapy.http.Response,
    ):
        if "flaresolverr" in request.flags:
            return response
        if not (
            response.status == 403
            and response.xpath("//title/text()").get() == "Just a moment..."
        ):
            return response
        self.spider.logger.info(
            "Cloudflare detected. Using FlareSolverr on URL: %s", request.url
        )
        if r := self.solves_cloudflare(request, response_flags=response.flags):
            return r
        return response

    def process_exception(self, request: scrapy.Request, exception: Exception):
        if isinstance(
            exception,
            (
                twisted.internet.error.ConnectionRefusedError,
                twisted.internet.error.TCPTimedOutError,
            ),
        ):
            self.spider.logger.info(
                "Trying solves with Cloudflare. Using FlareSolverr on URL: %s",
                request.url,
            )
            return self.solves_cloudflare(request)


class CloudflareDownloaderResponseMiddleware:
    def __init__(self, crawler: scrapy.crawler.Crawler) -> None:
        self.crawler = crawler

    @classmethod
    def from_crawler(
        cls, crawler: scrapy.crawler.Crawler
    ) -> "CloudflareDownloaderResponseMiddleware":
        return cls(crawler)

    @property
    def spider(self) -> scrapy.Spider:
        spider = self.crawler.spider
        assert spider is not None, "Spider is not available"
        return spider

    def process_response(
        self,
        request: scrapy.http.Request,
        response: scrapy.http.Response,
    ):
        spider = self.spider
        spider.logger.debug("process_response request.meta -> %s", request.meta)
        if "flaresolverr" not in request.flags or "flaresolverr" in response.flags:
            return response
        flaresolverr: Optional[FlareSolverrExtension] = getattr(
            spider, "flaresolverr", None
        )
        assert flaresolverr, "Flaresolverr extension not initialized"
        assert self.crawler.stats, "Stats collector not available"
        if response.status != 200:
            self.crawler.stats.inc_value("cf_downloader/failed_with_flaresolverr")
            return response
        data: dict = json.loads(response.body)
        data_solution = cast(Optional[FlareSolverrSolution], data.get("solution"))
        assert data_solution, "FlareSolverr solution empty"
        for cookie in data_solution["cookies"]:
            if cookie["name"] != "cf_clearance":
                continue
            flaresolverr.add_cf_clearance(
                cookie["domain"],
                cookie["value"],
                data_solution["userAgent"],
                expire_at=cookie["expiry"],
            )
        headers = data_solution["headers"]
        headers.pop("Content-Encoding", None)
        self.crawler.stats.inc_value("cf_downloader/solved_with_flaresolverr")
        return scrapy.http.HtmlResponse(
            url=data_solution["url"],
            status=data_solution["status"],
            headers=headers,
            body=data_solution["response"],
            request=request,
            encoding="utf-8",
            flags=["flaresolverr", *response.flags],
        )
