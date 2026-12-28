import logging
import re
from typing import Dict, Generator, Optional
from urllib.parse import urlparse

from betor.entities import RawItem
from betor.enums import ItemType
from betor.types import Scores, StrategyGenerator
from betor.utils import (
    DETERMINES_EPISODES_REGEX,
    DETERMINES_SEASON_REGEX,
    extract_magnet_name,
)

from .strategy import Strategy

logger = logging.getLogger(__name__)


class RawItemTypeStrategy(Strategy):
    """Emite sinais de ``ItemType`` a partir do raw item (sem id e sem rede).

    O resultado é sempre ``(self, score, None, None, item_type)``: o serviço
    soma esse score a todos os candidatos daquele tipo e o usa como desempate.
    """

    SEASON_WORD_REGEX = re.compile(r"(?i)\b(?:temporadas?|seasons?)\b")
    SERIES_WORD_REGEX = re.compile(r"(?i)\b(?:s[ée]ries?|seriados?|tv series)\b")
    MOVIE_WORD_REGEX = re.compile(r"(?i)\b(?:filmes?|movies?)\b")
    SEASON_EPISODE_X_REGEX = re.compile(r"(?i)\b\d{1,2}x\d{1,2}\b")

    EPISODE_SCORE = 100.0
    SEASON_SCORE = 100.0
    SEASON_IN_FILENAME_SCORE = 60.0
    SEASON_EPISODE_X_SCORE = 60.0
    SERIES_WORD_SCORE = 50.0
    MOVIE_WORD_SCORE = 100.0

    @staticmethod
    def build_title_texts(raw_item: RawItem) -> Generator[str, None, None]:
        for field in ("title", "translated_title", "raw_title"):
            text = raw_item[field]
            if text:
                yield text

    @staticmethod
    def build_slug_texts(raw_item: RawItem) -> Generator[str, None, None]:
        if not raw_item["provider_url"]:
            return
        path = urlparse(raw_item["provider_url"]).path
        if path:
            yield path

    @staticmethod
    def build_magnet_texts(raw_item: RawItem) -> Generator[str, None, None]:
        for magnet_uri in raw_item["magnet_uris"]:
            if magnet_name := extract_magnet_name(magnet_uri):
                yield magnet_name

    @classmethod
    def add_scores(cls, scores: Dict[ItemType, float], add: Dict[ItemType, float]):
        for item_type, score in add.items():
            scores[item_type] = scores.get(item_type, 0.0) + score

    @classmethod
    def score_title(cls, text: str) -> Dict[ItemType, float]:
        scores: Dict[ItemType, float] = {}
        if cls.SEASON_WORD_REGEX.search(text):
            cls.add_scores(scores, {ItemType.tv: cls.SEASON_SCORE})
        if cls.SERIES_WORD_REGEX.search(text):
            cls.add_scores(scores, {ItemType.tv: cls.SERIES_WORD_SCORE})
        if cls.MOVIE_WORD_REGEX.search(text):
            cls.add_scores(scores, {ItemType.movie: cls.MOVIE_WORD_SCORE})
        return scores

    @classmethod
    def score_slug(cls, text: str) -> Dict[ItemType, float]:
        scores: Dict[ItemType, float] = {}
        if cls.SEASON_WORD_REGEX.search(text):
            cls.add_scores(scores, {ItemType.tv: cls.SEASON_SCORE})
        if cls.SERIES_WORD_REGEX.search(text):
            cls.add_scores(scores, {ItemType.tv: cls.SERIES_WORD_SCORE})
        return scores

    @classmethod
    def score_magnet_name(cls, text: str) -> Dict[ItemType, float]:
        scores: Dict[ItemType, float] = {}
        if DETERMINES_EPISODES_REGEX.search(text):
            cls.add_scores(scores, {ItemType.tv: cls.EPISODE_SCORE})
            # O formato SxxExx já cobre a temporada; não soma de novo.
            return scores
        if DETERMINES_SEASON_REGEX.search(text):
            cls.add_scores(scores, {ItemType.tv: cls.SEASON_IN_FILENAME_SCORE})
        if cls.SEASON_EPISODE_X_REGEX.search(text):
            cls.add_scores(scores, {ItemType.tv: cls.SEASON_EPISODE_X_SCORE})
        return scores

    @classmethod
    def score(cls, raw_item: RawItem) -> Dict[ItemType, float]:
        scores: Dict[ItemType, float] = {}
        for text in cls.build_title_texts(raw_item):
            cls.add_scores(scores, cls.score_title(text))
        for text in cls.build_slug_texts(raw_item):
            cls.add_scores(scores, cls.score_slug(text))
        for text in cls.build_magnet_texts(raw_item):
            cls.add_scores(scores, cls.score_magnet_name(text))
        return scores

    async def __call__(
        self,
        raw_item: RawItem,
        imdb_scores: Optional[Scores] = None,
        tmdb_scores: Optional[Scores] = None,
    ) -> StrategyGenerator:
        scores = self.score(raw_item)
        if scores:
            logger.debug(
                f"RawItemTypeStrategy scores for {raw_item['provider_url']}: {scores}"
            )
        for item_type, score in scores.items():
            if not score:
                continue
            yield self, score, None, None, item_type
