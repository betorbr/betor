from typing import Dict, Generator, Optional, Tuple

from betor.entities import RawItem
from betor.enums import ItemType
from betor.external_apis import ITMDBAPI, ITMDBAPIError, ITMDBSearchItemResponse
from betor.types import Scores, StrategyGenerator
from betor.utils import jaccard_similarity

from .strategy import Strategy


class TmdbTitleSearchStrategy(Strategy):
    """Resolve IMDb/TMDB ids buscando o título no iTMDB.

    Cobre os raw items que chegam sem ``imdb_id``, sem ``tmdb_id`` e sem
    ``translated_title`` (caso do ``starck-filmes``), que hoje dependem apenas
    do scraping do themoviedb.org. A busca do iTMDB devolve ``tmdb_id`` e
    ``imdb_id`` na mesma resposta, então a estratégia emite os dois de uma vez.
    """

    SCORE = 100.0
    MIN_SIMILARITY = 0.95
    YEAR_PENALTY_STEP = 0.05
    UNKNOWN_YEAR_PENALTY = 0.9

    @classmethod
    def build_queries(cls, raw_item: RawItem) -> Generator[Tuple[str, str], None, None]:
        """Pares ``(query, language)``, sem repetir a mesma query.

        O título traduzido é buscado em ``pt-BR`` e o título original em
        ``en-US``; quando os dois são iguais vale a primeira ocorrência.
        """
        queries: Dict[str, str] = {}
        if raw_item["translated_title"]:
            queries.setdefault(raw_item["translated_title"], "pt-BR")
        if raw_item["title"]:
            queries.setdefault(raw_item["title"], "en-US")
        yield from queries.items()

    @classmethod
    def title_similarity(cls, result: ITMDBSearchItemResponse, query: str) -> float:
        return max(
            jaccard_similarity(result.get("title") or "", query),
            jaccard_similarity(result.get("original_title") or "", query),
        )

    @classmethod
    def year_penalty(cls, raw_item: RawItem, result: ITMDBSearchItemResponse) -> float:
        """Fator aplicado ao score conforme a distância entre os anos.

        O fator começa em ``1.0`` e desconta ``YEAR_PENALTY_STEP`` (0.05) por ano
        de diferença: ano igual ``1.0``, 1 ano ``0.95``, 2 anos ``0.9``, ... até
        o piso ``0.0``. Não existe distância máxima que descarte o candidato.

        Para candidatos de série, o item do provider pode ser de uma temporada
        mais nova que a estreia no TMDB (série de 2008 com temporada de 2010).
        Nesse caso o item é mais novo que o resultado (``raw_year > result_year``)
        e esse ano "a mais" não conta para a penalidade.

        Ano ausente no raw item ou no resultado não permite comparar, então vale
        ``UNKNOWN_YEAR_PENALTY`` (equivalente a 2 anos de diferença), para um
        candidato de ano exato ganhar o empate.
        """
        raw_year = raw_item["year"]
        result_year = result.get("year")
        if not raw_year or not result_year:
            return cls.UNKNOWN_YEAR_PENALTY
        try:
            distance = int(raw_year) - int(result_year)
        except (TypeError, ValueError):
            return cls.UNKNOWN_YEAR_PENALTY
        if cls.item_type(result) == ItemType.tv and distance > 0:
            return 1.0
        return max(0.0, 1.0 - cls.YEAR_PENALTY_STEP * abs(distance))

    @classmethod
    def item_type(cls, result: ITMDBSearchItemResponse) -> Optional[ItemType]:
        media_type = result.get("media_type")
        if media_type == "movie":
            return ItemType.movie
        if media_type == "tv":
            return ItemType.tv
        return None

    def __init__(self, itmdb_api: ITMDBAPI):
        self.itmdb_api = itmdb_api

    async def __call__(
        self,
        raw_item: RawItem,
        imdb_scores: Optional[Scores] = None,
        tmdb_scores: Optional[Scores] = None,
    ) -> StrategyGenerator:
        for query, language in self.build_queries(raw_item):
            try:
                results = await self.itmdb_api.search(query, language)
            except ITMDBAPIError:
                continue
            for result in results:
                similarity = self.title_similarity(result, query)
                if similarity < self.MIN_SIMILARITY:
                    continue
                year_penalty = self.year_penalty(raw_item, result)
                imdb_id = result.get("imdb_id") or None
                tmdb_id = result.get("tmdb_id") or result.get("id")
                if not imdb_id and not tmdb_id:
                    continue
                yield (
                    self,
                    self.SCORE * similarity * year_penalty,
                    imdb_id,
                    str(tmdb_id) if tmdb_id else None,
                    self.item_type(result),
                )
