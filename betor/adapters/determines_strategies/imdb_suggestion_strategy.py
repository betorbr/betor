from typing import Optional, cast

from betor.entities import RawItem
from betor.enums import ItemType
from betor.external_apis import (
    IMDbSuggestionAPI,
    IMDbSuggestionAPIError,
    IMDbSuggestionResponseTitle,
)
from betor.types import Scores, StrategyGenerator

from .mixins import YearPenaltyMixin
from .strategy import Strategy


class ImdbSuggestionStrategy(YearPenaltyMixin, Strategy):
    @classmethod
    def item_type(cls, qid: str) -> Optional[ItemType]:
        if qid == "movie":
            return ItemType.movie
        if qid in ["tvSeries", "tvMiniSeries"]:
            return ItemType.tv
        return None

    def __init__(self, imdb_suggestion_api: IMDbSuggestionAPI):
        self.imdb_suggestion_api = imdb_suggestion_api

    async def __call__(
        self,
        raw_item: RawItem,
        imdb_scores: Optional[Scores] = None,
        tmdb_scores: Optional[Scores] = None,
    ) -> StrategyGenerator:
        if raw_item["translated_title"] and raw_item["cast"] and not raw_item["title"]:
            try:
                suggestions = await self.imdb_suggestion_api.execute(
                    raw_item["translated_title"]
                )
                for suggestion in suggestions["d"]:
                    if not suggestion.get("qid"):
                        continue
                    s = cast(IMDbSuggestionResponseTitle, suggestion)
                    suggestion_cast = set(
                        [v.strip() for v in s.get("s", "").split(",")]
                    )
                    raw_item_cast = set(raw_item["cast"])
                    if not suggestion_cast.intersection(raw_item_cast):
                        continue
                    item_type = self.item_type(s["qid"])
                    if not item_type:
                        continue
                    year_penalty = self.year_penalty(
                        raw_item["year"], s.get("y"), item_type
                    )
                    yield self, 50.0 * year_penalty, s["id"], None, item_type
            except IMDbSuggestionAPIError:
                return
