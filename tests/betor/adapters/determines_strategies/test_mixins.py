from typing import Optional

import pytest

from betor.adapters.determines_strategies.mixins import YearPenaltyMixin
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
