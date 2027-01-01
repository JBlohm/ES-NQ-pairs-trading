"""The locked test rules, on made-up markets. Expected amounts are worked out by hand from the ticket's cost table."""

import math
from dataclasses import replace
from datetime import date, datetime, timedelta

import pytest

from made_up_market import JUNE, STEP, Price, Scripted, ct, front, market, session, steps
from pairs.backtest import Action, Entry, Exit, Market, Moment, Plan, Position, Result, Strategy
from pairs.backtest import run as run_at
from pairs.costs import ES, MES, MNQ, NQ, CostLevel, Leg

HOUR = timedelta(hours=1)
PAIR = Entry(Leg(ES, 1), Leg(NQ, -1))
TUE, WED, THU, FRI, MON = (session(f"2025-03-{day}") for day in ("04", "05", "06", "07", "10"))
WEEK = [TUE, WED, THU, FRI, MON]


def run(market: Market, strategy: Strategy, plan: Plan, costs: CostLevel = CostLevel.BASE) -> Result:
    return run_at(market, strategy, plan, costs)


def plan(first: date, last: date, *, candle: timedelta = HOUR, sessions: int = 5) -> Plan:
    return Plan(first, last, candle=candle, max_sessions=sessions)


def closing(result: Result) -> list[tuple[datetime, str]]:
    return [(p.closed, p.reason) for p in result.positions]


def one_day(entry: Entry, costs: CostLevel = CostLevel.BASE) -> Result:
    """ES +10 and NQ +5 points between the fills at 09:30 and 10:30. The prices before and after each fill differ."""
    es = steps(6000, {"2025-03-04 09:30": 6001, "2025-03-04 09:32": 6002, "2025-03-04 10:30": 6011})
    nq = steps(21000, {"2025-03-04 09:30": 21005, "2025-03-04 10:30": 21010, "2025-03-04 10:33": 21500})
    strategy = Scripted({"2025-03-04 09:30": entry, "2025-03-04 10:30": Exit()})
    return run(market([TUE], es, nq), strategy, plan(TUE.day, TUE.day), costs)


def test_both_legs_fill_at_the_open_of_the_bar_after_the_candle() -> None:
    [position] = one_day(PAIR).positions
    assert (position.opened, position.closed) == (ct("2025-03-04 09:30"), ct("2025-03-04 10:30"))
    assert (position.es_entry, position.nq_entry) == (6001, 21005)
    assert (position.es_exit, position.nq_exit) == (6011, 21010)


@pytest.mark.parametrize(
    ("entry", "costs", "profit"),
    [
        (PAIR, CostLevel.BASE, 400 - 36.46),
        (PAIR, CostLevel.STRESS, 400 - 63.96),
        (Entry(Leg(MES, 10), Leg(MNQ, -10)), CostLevel.BASE, 400 - 46.90),
        (Entry(Leg(MES, 10), Leg(MNQ, -10)), CostLevel.STRESS, 400 - 69.40),
        (Entry(Leg(ES, -1), Leg(NQ, 1)), CostLevel.BASE, -400 - 36.46),
    ],
)
def test_profit_after_costs_on_both_legs(entry: Entry, costs: CostLevel, profit: float) -> None:
    result = one_day(entry, costs)
    assert result.positions[0].profit == pytest.approx(profit)
    assert result.values[-1].profit == pytest.approx(profit)


def test_an_open_position_is_valued_on_every_bar_with_its_entry_costs() -> None:
    values = {v.end: v.profit for v in one_day(PAIR).values}
    assert values[ct("2025-03-04 09:30")] == 0
    assert values[ct("2025-03-04 09:35")] == pytest.approx(50 - 18.23)  # ES closes this bar one point higher
    assert len(values) == 78


def test_overnight_moves_count_and_trigger_nothing() -> None:
    es = steps(6000, {"2025-03-04 22:00": 5000, "2025-03-05 03:00": 6020})
    strategy = Scripted({"2025-03-04 09:30": PAIR, "2025-03-05 09:30": Exit()})
    result = run(market([TUE, WED], es), strategy, plan(TUE.day, WED.day))
    assert min(v.profit for v in result.values) == pytest.approx(-50_000 - 18.23)
    assert closing(result) == [(ct("2025-03-05 09:30"), "signal")]
    assert result.positions[0].profit == pytest.approx(1000 - 36.46)


def test_a_candle_ending_with_the_session_triggers_no_order_then_or_later() -> None:
    early = session("2025-07-03", close="12:00")
    for day, close in ((TUE, "2025-03-04 15:00"), (early, "2025-07-03 12:00")):
        after = session(str(day.day + timedelta(days=1)))
        strategy = Scripted({close: PAIR})
        assert run(market([day, after]), strategy, plan(day.day, after.day)).positions == []
        assert ct(close) in [moment.end for moment, _ in strategy.seen]  # its prices are still shown


@pytest.mark.parametrize(("sessions", "last"), [(1, "2025-03-04"), (3, "2025-03-06"), (5, "2025-03-10")])
def test_the_entry_session_is_the_first_of_the_maximum_holding_time(sessions: int, last: str) -> None:
    days = [*WEEK, session("2025-03-11")]
    result = run(market(days), Scripted({"2025-03-04 09:30": PAIR}), plan(TUE.day, days[-1].day, sessions=sessions))
    assert closing(result) == [(ct(f"{last} 14:45"), "holding time")]


def test_a_forced_close_is_15_minutes_before_an_early_close_too() -> None:
    early = session("2025-07-03", close="12:00")
    result = run(market([early]), Scripted({"2025-07-03 09:30": PAIR}), plan(early.day, early.day))
    assert closing(result) == [(ct("2025-07-03 11:45"), "end of period")]


def test_a_forced_close_is_not_followed_by_an_entry_at_the_same_moment() -> None:
    strategy = Scripted({"2025-03-04 09:30": PAIR, "2025-03-05 14:45": PAIR})
    result = run(market([TUE, WED, THU]), strategy, plan(TUE.day, THU.day, candle=3 * STEP, sessions=2))
    assert closing(result) == [(ct("2025-03-05 14:45"), "holding time")]


def test_an_entry_that_would_have_to_close_at_once_is_not_made() -> None:
    strategy = Scripted({"2025-03-04 14:45": PAIR})
    assert run(market([TUE]), strategy, plan(TUE.day, TUE.day, candle=3 * STEP)).positions == []


def rolling_market() -> Market:
    """The March contract trades until Friday 14 March, the June one, 50 and 200 points higher, from Monday on."""
    days = [session("2025-03-13"), session("2025-03-14"), session("2025-03-17")]
    monday = ct("2025-03-16 17:00")
    march = date(2025, 3, 21)
    es = [b for b in front(steps(6000), days, march) if b.bar.start < monday]
    nq = [b for b in front(steps(21000), days, march) if b.bar.start < monday]
    es += [b for b in front(steps(6050), days, JUNE) if b.bar.start >= monday]
    nq += [b for b in front(steps(21200), days, JUNE) if b.bar.start >= monday]
    return Market(days, es, nq)


def test_a_position_closes_in_the_last_session_before_the_roll() -> None:
    strategy = Scripted({"2025-03-13 09:30": PAIR, "2025-03-17 09:30": PAIR})
    result = run(rolling_market(), strategy, plan(date(2025, 3, 13), date(2025, 3, 17)))
    assert closing(result) == [(ct("2025-03-14 14:45"), "roll"), (ct("2025-03-17 14:45"), "end of period")]
    assert [p.profit for p in result.positions] == pytest.approx([-36.46, -36.46])  # the jump earns nothing


def test_a_contract_that_should_have_rolled_is_refused() -> None:
    old = date(2025, 3, 7)
    expired = Market([TUE], front(steps(6000), [TUE], old), front(steps(21000), [TUE], old))
    with pytest.raises(ValueError, match="after its Roll"):
        run(expired, Scripted({"2025-03-04 09:30": PAIR}), plan(TUE.day, TUE.day))


def test_only_one_position_at_a_time_and_it_is_never_changed() -> None:
    bigger = Entry(Leg(ES, 2), Leg(NQ, -3))
    strategy = Scripted({"2025-03-04 09:30": PAIR, "2025-03-04 10:30": bigger, "2025-03-04 11:30": Exit()})
    result = run(market([TUE]), strategy, plan(TUE.day, TUE.day))
    assert [p.entry for p in result.positions] == [PAIR]
    assert [position and position.entry for _, position in strategy.seen] == [None, PAIR, PAIR, None, None, None, None]


@pytest.mark.parametrize(("es", "nq"), [(Leg(ES, 1), Leg(NQ, 1)), (Leg(ES, 0), Leg(NQ, -1)), (Leg(NQ, 1), Leg(ES, -1))])
def test_an_entry_that_is_no_pair_is_refused(es: Leg, nq: Leg) -> None:
    with pytest.raises(ValueError, match="a Pair"):
        Entry(es, nq)


def test_contracts_must_be_whole() -> None:
    with pytest.raises(ValueError, match="whole"):
        Leg(ES, 1.5)  # type: ignore[arg-type]  # a calculation at run time can still get this wrong


def test_earlier_sessions_warm_the_strategy_up_without_trading() -> None:
    strategy = Scripted({"2025-03-04 09:30": PAIR, "2025-03-05 10:30": PAIR})
    result = run(market([TUE, WED]), strategy, plan(WED.day, WED.day))
    assert strategy.seen[0][0].end == ct("2025-03-04 09:30")
    assert [p.opened for p in result.positions] == [ct("2025-03-05 10:30")]
    assert result.values[0].end == ct("2025-03-05 08:35")


def test_the_final_test_is_locked_and_never_shown() -> None:
    days = [session("2026-06-30"), session("2026-07-01")]
    with pytest.raises(ValueError, match="still locked"):
        plan(days[1].day, days[1].day)
    with pytest.raises(ValueError, match="both periods"):
        Plan(days[0].day, days[1].day, HOUR, 5, unlock_final_test=True)
    development = Scripted({})
    run(market(days), development, plan(days[0].day, days[0].day))
    assert {moment.end.date() for moment, _ in development.seen} == {days[0].day}
    unlocked = Plan(days[1].day, days[1].day, HOUR, 5, unlock_final_test=True)
    assert len(run(market(days), Scripted({}), unlocked).values) == 78


def test_a_missing_bar_at_a_fill_is_an_error() -> None:
    whole = market([TUE])
    gap = replace(whole, nq=[b for b in whole.nq if b.bar.start != ct("2025-03-04 09:30")])
    with pytest.raises(ValueError, match="no bar"):
        run(gap, Scripted({"2025-03-04 09:30": PAIR}), plan(TUE.day, TUE.day))


def test_indicators_show_the_last_price_known_when_the_candle_ends() -> None:
    vix = [b.bar for b in front(steps(15, {"2025-03-04 09:27": 16, "2025-03-04 09:30": 30}), [TUE])]
    strategy = Scripted({})
    run(replace(market([TUE]), indicators={"VIX": vix}), strategy, plan(TUE.day, TUE.day))
    assert strategy.seen[0][0].indicators == {"VIX": 16}


class Reverting:
    """Trades on prices alone: buys ES against NQ after ES fell behind, and the reverse; closes one candle later."""

    def __init__(self) -> None:
        self.last: float | None = None

    def decide(self, moment: Moment, position: Position | None) -> Action | None:
        ratio = moment.es.bar.close / moment.nq.bar.close
        before, self.last = self.last, ratio
        if position:
            return Exit()
        if before is None:
            return None
        side = 1 if ratio < before else -1
        return Entry(Leg(ES, side), Leg(NQ, -side))


def waves(shift_from: datetime | None = None) -> Market:
    """Prices that always move; from `shift_from` on they are entirely different ones."""

    def wave(level: float, speed: float) -> Price:
        def price(at: datetime) -> float:
            minutes = at.timestamp() / 60
            other = shift_from is not None and at >= shift_from
            return level * (1.3 if other else 1) + level / 100 * math.sin(minutes * speed * (3 if other else 1))

        return price

    return market(WEEK, wave(6000, 0.013), wave(21000, 0.017))


def test_later_prices_change_nothing_that_happened_before() -> None:
    for text in ("2025-03-05 10:30", "2025-03-05 12:05", "2025-03-06 08:30"):
        cut = ct(text)
        first, second = (
            run(m, Reverting(), plan(TUE.day, MON.day, candle=3 * STEP)) for m in (waves(), waves(shift_from=cut))
        )
        known = [[p for p in r.positions if p.closed < cut] for r in (first, second)]
        assert len(known[0]) > 10
        assert known[0] == known[1]
        assert [v for v in first.values if v.end < cut] == [v for v in second.values if v.end < cut]
        assert first.values[-1] != second.values[-1]


def test_the_profit_of_all_positions_is_the_change_in_value() -> None:
    result = run(waves(), Reverting(), plan(TUE.day, MON.day, candle=3 * STEP))
    assert len(result.positions) > 30
    assert sum(p.profit for p in result.positions) == pytest.approx(result.values[-1].profit)
