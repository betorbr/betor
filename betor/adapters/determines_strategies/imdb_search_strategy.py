from typing import Generator, Optional

from betor.entities import RawItem
from betor.external_apis import (
    IMDBIAmIdiotAreYouTooSearchAPI,
    IMDBIAmIdiotAreYouTooSearchAPIError,
)
from betor.types import Scores, StrategyGenerator
from betor.utils import extract_year, jaccard_similarity

from .mixins import YearProximityMixin
from .strategy import Strategy


class ImdbSearchStrategy(YearProximityMixin, Strategy):
    """Resolve o ``imdb_id`` buscando o título na API de busca do IMDb.

    A API devolve ``#YEAR`` junto com o ``#IMDB_ID``, então candidatos que
    empatam na similaridade do nome (remakes e homônimos) são desempatados pelo
    ano mais próximo do item, via ``YearProximityMixin``.
    """

    @classmethod
    def build_queries(cls, raw_item: RawItem) -> Generator[str, None, None]:
        if raw_item["title"]:
            yield raw_item["title"]
        if raw_item["translated_title"]:
            yield raw_item["translated_title"]

    def __init__(self, imdb_search_api: IMDBIAmIdiotAreYouTooSearchAPI):
        self.imdb_search_api = imdb_search_api

    async def __call__(
        self,
        raw_item: RawItem,
        imdb_scores: Optional[Scores] = None,
        tmdb_scores: Optional[Scores] = None,
    ) -> StrategyGenerator:
        for query in ImdbSearchStrategy.build_queries(raw_item):
            try:
                data = await self.imdb_search_api.execute(query)
            except IMDBIAmIdiotAreYouTooSearchAPIError:
                continue
            for item in data["description"]:
                similarity = jaccard_similarity(
                    item["#TITLE"],
                    query,
                )
                if similarity < 0.95:
                    continue
                year_bonus = self.year_proximity_bonus(
                    raw_item["year"], extract_year(item.get("#YEAR"))
                )
                yield self, similarity * 100 + year_bonus, item["#IMDB_ID"], None, None
