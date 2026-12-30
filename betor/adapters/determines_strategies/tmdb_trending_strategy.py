from typing import Generator, Optional

from betor.entities import RawItem
from betor.enums import ItemType
from betor.external_apis import (
    TMDBTrendingAPI,
    TMDBTrendingAPIError,
    TMDBTrendingResponseResultTitle,
)
from betor.types import Scores, StrategyGenerator
from betor.utils import extract_year, jaccard_similarity

from .mixins import YearPenaltyMixin
from .strategy import Strategy


class TmdbTrendingStrategy(YearPenaltyMixin, Strategy):
    @staticmethod
    def build_queries(raw_item: RawItem) -> Generator[str, None, None]:
        if raw_item["title"] and raw_item["year"]:
            yield f"{raw_item['title']} {raw_item['year']}"
        if raw_item["translated_title"] and raw_item["year"]:
            yield f"{raw_item['translated_title']} {raw_item['year']}"
        if raw_item["title"]:
            yield raw_item["title"]
            if "/" in raw_item["title"]:
                yield from map(lambda v: v.strip(), raw_item["title"].split("/"))
        if raw_item["translated_title"]:
            yield raw_item["translated_title"]

    def __init__(self, tmdb_trending_api: TMDBTrendingAPI):
        self.tmdb_trending_api = tmdb_trending_api

    async def __call__(
        self,
        raw_item: RawItem,
        imdb_scores: Optional[Scores] = None,
        tmdb_scores: Optional[Scores] = None,
    ) -> StrategyGenerator:
        for query in TmdbTrendingStrategy.build_queries(raw_item):
            try:
                data = await self.tmdb_trending_api.execute(query)
            except TMDBTrendingAPIError:
                continue
            for result in data.get("results", []):
                if isinstance(result, str):
                    continue
                item_type = self.item_type(result)
                if not item_type:
                    continue
                name_similarity = jaccard_similarity(
                    result.get("name", ""),
                    raw_item["translated_title"] or raw_item["title"] or "",
                )
                original_name_similarity = jaccard_similarity(
                    result.get("original_name", ""),
                    raw_item["title"] or raw_item["translated_title"] or "",
                )
                similarity = max(name_similarity, original_name_similarity)
                if similarity < 0.95:
                    continue
                result_year = extract_year(
                    result.get("release_date") or result.get("first_air_date")
                )
                year_penalty = self.year_penalty(
                    raw_item["year"], result_year, item_type
                )
                year_bonus = self.year_proximity_bonus(raw_item["year"], result_year)
                yield (
                    self,
                    similarity * 100 * year_penalty + year_bonus,
                    None,
                    str(result.get("id")),
                    item_type,
                )

    @classmethod
    def item_type(cls, result: TMDBTrendingResponseResultTitle) -> Optional[ItemType]:
        media_type = result.get("media_type")
        if media_type == "movie":
            return ItemType.movie
        if media_type == "tv":
            return ItemType.tv
        return None
