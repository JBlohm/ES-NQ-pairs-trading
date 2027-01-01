"""The Go figures, on results small enough to work out by hand."""

import math
from datetime import date, timedelta

import pytest

from made_up_market import ct, session
from pairs.backtest import ClosedPosition, Entry, Result, Value
from pairs.costs import ES, NQ, CostLevel, Leg
from pairs.results import (
    daily_profits,
    describe,
    max_drawdown,
    missed_criteria,
    profit_between,
    profit_without_best,
    sharpe_ratio,
)

PAIR = Entry(Leg(ES, 1), Leg(NQ, -1))
DAYS = [session(f"2025-03-{day}") for day in ("04", "05", "06", "07")]


def result(values: dict[str, float], profits: list[float] | None = None, costs: CostLevel = CostLevel.BASE) -> Result:
    start = ct("2025-03-04 09:30")
    positions = [
        ClosedPosition(PAIR, start, 6000, 21000, start + timedelta(hours=1), 6000 + p / 50, 21000, "signal", 0)
        for p in profits or []
    ]
    return Result(costs, DAYS, positions, [Value(ct(when), profit) for when, profit in values.items()])


FOUR_DAYS = result(
    {
        "2025-03-04 15:00": 100,
        "2025-03-04 22:00": -400,  # overnight, so it counts for the drawdown but not for the day
        "2025-03-05 15:00": 300,
        "2025-03-05 15:05": 900,  # after the Session
        "2025-03-06 15:00": 300,  # a day without a Position
        "2025-03-07 15:00": 200,
    }
)


def test_daily_profit_runs_from_session_close_to_session_close() -> None:
    assert list(daily_profits(FOUR_DAYS).values()) == [100, 200, 0, -100]


def test_sharpe_ratio() -> None:
    # mean 50; squared distances 2,500 + 22,500 + 2,500 + 22,500 = 50,000, divided by 3
    assert sharpe_ratio(FOUR_DAYS) == pytest.approx(50 / math.sqrt(50_000 / 3) * math.sqrt(252))


def test_without_any_variation_there_is_no_sharpe_ratio() -> None:
    assert math.isnan(sharpe_ratio(result({"2025-03-04 15:00": 0})))


def test_drawdown_counts_overnight_and_from_the_start() -> None:
    assert max_drawdown(FOUR_DAYS) == 700  # from 900 to 200
    assert max_drawdown(result({"2025-03-04 15:00": -250, "2025-03-05 15:00": 50})) == 250


def test_profit_between_two_days() -> None:
    assert profit_between(FOUR_DAYS, date(2025, 3, 5), date(2025, 3, 6)) == 200


@pytest.mark.parametrize(("count", "removed"), [(20, 3), (60, 3), (61, 4), (100, 5)])
def test_the_best_5_percent_are_removed_rounded_up_and_at_least_3(count: int, removed: int) -> None:
    profits = [1000.0] * removed + [1.0] * (count - removed)
    assert profit_without_best(result({}, profits)) == pytest.approx(count - removed)


def test_the_description_states_the_costs() -> None:
    text = describe(FOUR_DAYS)
    assert "base costs" in text
    assert "ES: fees $4.48, slippage 1 ticks" in text
    assert "MNQ: fees $1.22, slippage 2 ticks" in text


def development(
    count: int = 80, half_2026: float = 50.0, costs: CostLevel = CostLevel.BASE, swing: float = 150
) -> Result:
    """40 Sessions each in 2025 and 2026. The profit alternates, so the Sharpe ratio is well above 1.3."""
    days = [session(f"2025-03-{d:02}") for d in range(1, 9)] + [session(f"2026-03-{d:02}") for d in range(9, 17)]
    total, values = 0.0, []
    for i, day in enumerate(days):
        total += (50 if day.day.year == 2025 else half_2026) + (swing if i % 2 else -swing)
        values.append(Value(day.close, total))
    return Result(costs, days, result({}, [20.0] * count).positions, values)


def test_a_result_that_meets_every_development_criterion_misses_none() -> None:
    assert missed_criteria(development(), development(costs=CostLevel.STRESS)) == []


@pytest.mark.parametrize(
    ("base", "missed"),
    [
        (development(count=59), "at least 60 Positions"),
        (development(half_2026=-10), "profit in 2026"),
        (development(swing=1000), "Sharpe ratio"),
        (development(swing=30_000), "drawdown"),
        (development(count=0), "without the best"),
    ],
)
def test_each_missed_criterion_is_named(base: Result, missed: str) -> None:
    assert any(missed in line for line in missed_criteria(base, development(costs=CostLevel.STRESS)))


def test_a_loss_under_stress_costs_is_missed() -> None:
    stress = development(half_2026=-90, costs=CostLevel.STRESS)
    assert missed_criteria(development(), stress) == ["profit after stress costs is not above 0"]


def test_the_two_results_must_be_base_and_stress() -> None:
    with pytest.raises(ValueError, match="base and one with stress"):
        missed_criteria(development(), development())


def test_the_final_test_has_its_own_criteria() -> None:
    days = [session(f"2026-07-{d:02}") for d in range(1, 9)]
    values = [Value(day.close, 50.0 * i + (150 if i % 2 else 0)) for i, day in enumerate(days, 1)]
    few, enough = (Result(CostLevel.BASE, days, result({}, [20.0] * count).positions, values) for count in (19, 20))
    stress = Result(CostLevel.STRESS, days, [], values)
    assert missed_criteria(enough, stress) == []
    assert missed_criteria(few, stress) == ["19 Positions, not at least 20 Positions"]
