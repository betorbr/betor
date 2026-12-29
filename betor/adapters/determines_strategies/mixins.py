from typing import Any, Optional

from betor.enums import ItemType


class YearPenaltyMixin:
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
    def year_from(cls, value: Any) -> Optional[int]:
        """Extrai o ano de ``int``, ``"2026"`` ou data ISO ``"2026-10-29"``."""
        if value is None:
            return None
        try:
            return int(str(value).strip()[:4])
        except (TypeError, ValueError):
            return None

    @classmethod
    def year_penalty(
        cls,
        raw_year: Any,
        result_year: Any,
        item_type: Optional[ItemType] = None,
    ) -> float:
        year = cls.year_from(raw_year)
        result = cls.year_from(result_year)
        if year is None or result is None:
            return cls.UNKNOWN_YEAR_PENALTY
        distance = year - result
        if item_type == ItemType.tv and distance > 0:
            return 1.0
        return max(0.0, 1.0 - cls.YEAR_PENALTY_STEP * abs(distance))
