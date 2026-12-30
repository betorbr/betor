from typing import Optional

import pytest

from betor.adapters.determines_strategies.mixins import (
    YearPenaltyMixin,
    YearProximityMixin,
)
from betor.enums import ItemType


class TestYearPenalty:
    @pytest.mark.parametrize(
        ("raw_year", "result_year", "expected"),
        [
            (2026, 2026, 1.0),
            (2026, 2025, 0.95),
            (2026, 2027, 0.95),
            (2026, 2024, 0.9),
            (2026, 2028, 0.9),
            (2026, 2007, 0.05),
            (2026, 2006, 0.0),
            (2026, 2000, 0.0),
        ],
    )
    def test_penalty_by_distance(
        self, raw_year: int, result_year: int, expected: float
    ):
        assert YearPenaltyMixin.year_penalty(
            raw_year, result_year, ItemType.movie
        ) == pytest.approx(expected)

    @pytest.mark.parametrize(
        ("raw_year", "result_year", "expected"),
        [
            (2026, None, 0.5),
            (None, 2026, 0.5),
            (None, None, 0.5),
        ],
    )
    def test_unknown_year(
        self, raw_year: Optional[int], result_year: Optional[int], expected: float
    ):
        assert YearPenaltyMixin.year_penalty(
            raw_year, result_year, ItemType.movie
        ) == pytest.approx(expected)

    @pytest.mark.parametrize(
        ("raw_year", "result_year", "expected"),
        [
            (2010, 2008, 1.0),
            (2008, 2008, 1.0),
            (2010, 2012, 0.9),
            (2026, 2008, 1.0),
        ],
    )
    def test_series_ignores_newer_item_years(
        self, raw_year: int, result_year: int, expected: float
    ):
        assert YearPenaltyMixin.year_penalty(
            raw_year, result_year, ItemType.tv
        ) == pytest.approx(expected)

    @pytest.mark.parametrize("item_type", [None, ItemType.movie])
    def test_series_rule_does_not_apply_to_other_types(
        self, item_type: Optional[ItemType]
    ):
        assert YearPenaltyMixin.year_penalty(2010, 2008, item_type) == pytest.approx(
            0.9
        )


class TestYearProximityBonus:
    @pytest.mark.parametrize(
        ("raw_year", "result_year", "expected"),
        [
            (2026, 2026, 0.5),
            (2026, 2025, 1 / 3),
            (2026, 2024, 0.25),
            (2026, 1989, 1 / 39),
            (2026, 2008, 1 / 20),
        ],
    )
    def test_bonus_by_distance(self, raw_year: int, result_year: int, expected: float):
        assert YearProximityMixin.year_proximity_bonus(
            raw_year, result_year
        ) == pytest.approx(expected)

    @pytest.mark.parametrize(
        ("raw_year", "result_year"),
        [(2026, None), (None, 2026), (None, None)],
    )
    def test_unknown_year_has_no_bonus(
        self, raw_year: Optional[int], result_year: Optional[int]
    ):
        assert YearProximityMixin.year_proximity_bonus(raw_year, result_year) == 0.0

    @pytest.mark.parametrize("distance", [0, 1, 2, 10, 37, 100])
    def test_bonus_never_reaches_one_point(self, distance: int):
        """Um bônus de 1 ponto ou mais competiria com os scores principais."""
        assert YearProximityMixin.year_proximity_bonus(2026, 2026 - distance) < 1.0

    def test_tv_grace_does_not_disable_the_bonus(self):
        """A regra de temporada zera a penalidade, mas não o desempate.

        É o que separa o remake (Ranma1/2 2024) do original (1989) quando a
        similaridade de nome empata.
        """
        assert YearPenaltyMixin.year_penalty(2026, 1989, ItemType.tv) == 1.0
        assert YearPenaltyMixin.year_penalty(2026, 2024, ItemType.tv) == 1.0
        assert YearProximityMixin.year_proximity_bonus(
            2026, 2024
        ) > YearProximityMixin.year_proximity_bonus(2026, 1989)
