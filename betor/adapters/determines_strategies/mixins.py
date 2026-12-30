from typing import Optional

from betor.enums import ItemType


class YearProximityMixin:
    """Bônus de desempate pelo ano mais próximo do item.

    Estratégias que pontuam por similaridade de nome não separam remakes e
    homônimos: ``Ranma1/2`` de 2026 casa igualmente com a série de 1989
    (``tt0096686``) e com a de 2024 (``tt32766897``). O bônus usa a distância
    real entre os anos (sem a regra de temporada de série, que zera a
    distância) e vale no máximo ``YEAR_PROXIMITY_BONUS / 2`` (``0.5``), logo
    nunca alcança 1 ponto: ele só decide quando os candidatos empatam no nome,
    sem sobrepor nenhuma diferença de 1 ponto ou mais.

    Ano ausente em um dos lados não permite comparar, e o candidato fica sem
    bônus (``0.0``).
    """

    YEAR_PROXIMITY_BONUS = 1.0

    @classmethod
    def year_proximity_bonus(
        cls, raw_year: Optional[int], result_year: Optional[int]
    ) -> float:
        if raw_year is None or result_year is None:
            return 0.0
        return cls.YEAR_PROXIMITY_BONUS / (2 + abs(raw_year - result_year))


class YearPenaltyMixin(YearProximityMixin):
    """Penalidade de ano aplicada ao score dos candidatos de ID.

    O fator começa em ``1.0`` e desconta ``YEAR_PENALTY_STEP`` por ano de
    diferença entre o item do provider e o resultado da API externa: ano igual
    ``1.0``, 1 ano ``0.95``, 2 anos ``0.9``, ... até o piso ``0.0``. Não existe
    distância máxima que descarte o candidato; o ano só ordena os candidatos.

    Para candidatos de série, o item do provider pode ser de uma temporada mais
    nova que a estreia na API (série de 2008 com temporada de 2010). Nesse caso
    o item é mais novo que o resultado (``raw_year > result_year``) e esse ano
    "a mais" não conta para a penalidade.

    Ano ausente em um dos lados não permite comparar, então vale
    ``UNKNOWN_YEAR_PENALTY`` (``0.5``): um candidato de ano exato ganha o empate
    com folga, mas o candidato sem ano ainda pode ser escolhido se for o único.
    """

    YEAR_PENALTY_STEP = 0.05
    UNKNOWN_YEAR_PENALTY = 0.5

    @classmethod
    def year_penalty(
        cls,
        raw_year: Optional[int],
        result_year: Optional[int],
        item_type: Optional[ItemType] = None,
    ) -> float:
        if raw_year is None or result_year is None:
            return cls.UNKNOWN_YEAR_PENALTY
        distance = raw_year - result_year
        if item_type == ItemType.tv and distance > 0:
            return 1.0
        return max(0.0, 1.0 - cls.YEAR_PENALTY_STEP * abs(distance))
