"""The dataset's rules, on small made-up bars: Roll, Sessions, candles, files and quality findings."""

from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from pairs.bars import Bar, Contract, read_bars, read_contracts, read_sessions, write_bars, write_sessions
from pairs.calendar import CT, Session, roll_day, trade_date
from pairs.download import FIRST_DAY, collect, front_periods, months, to_session
from pairs.front_month import front_month, session_candles
from pairs.quality import bar_findings, jumps, missing_bars

MARCH, JUNE, SEPTEMBER = date(2025, 3, 21), date(2025, 6, 20), date(2025, 9, 19)


def ct(text: str) -> datetime:
    return datetime.fromisoformat(text).replace(tzinfo=CT).astimezone(UTC)


def bar(start: str, close: float, *, high: float | None = None, low: float | None = None) -> Bar:
    return Bar(ct(start), close, high or close, low or close, close, 10)


def session(day: str, close: str = "15:00") -> Session:
    return Session(ct(f"{day} 08:30"), ct(f"{day} {close}"))


def full_session(day: Session, close: float = 100) -> list[Bar]:
    step = timedelta(minutes=5)
    return [Bar(day.open + step * i, close, close, close, close, 10) for i in range((day.close - day.open) // step)]


@pytest.mark.parametrize(
    ("last_trade", "monday"),
    [(date(2025, 3, 21), date(2025, 3, 17)), (date(2026, 6, 18), date(2026, 6, 15))],  # the second is a Thursday
)
def test_the_roll_is_on_the_monday_of_expiry_week(last_trade: date, monday: date) -> None:
    assert roll_day(last_trade) == monday


def test_sunday_evening_belongs_to_monday() -> None:
    assert trade_date(ct("2025-03-16 17:00")) == date(2025, 3, 17)
    assert trade_date(ct("2025-03-14 15:55")) == date(2025, 3, 14)


def test_the_front_month_changes_when_the_roll_day_starts_and_keeps_real_prices() -> None:
    old = Contract(MARCH, [bar("2025-03-14 14:55", 100), bar("2025-03-16 17:00", 105), bar("2025-03-17 08:30", 106)])
    new = Contract(JUNE, [bar("2025-03-14 14:55", 125), bar("2025-03-16 17:00", 130), bar("2025-03-17 08:30", 135)])
    front = front_month([old, new])
    assert [(f.bar.close, f.last_trade, f.factor) for f in front] == [
        (100, MARCH, 1.0),
        (130, JUNE, 0.8),
        (135, JUNE, 0.8),
    ]


def test_factors_multiply_and_a_later_contract_changes_no_earlier_bar() -> None:
    first = Contract(MARCH, [bar("2025-03-14 14:55", 100)])
    second = Contract(JUNE, [bar("2025-03-14 14:55", 125), bar("2025-06-13 14:55", 200)])
    third = Contract(SEPTEMBER, [bar("2025-06-13 14:55", 250), bar("2025-06-16 08:30", 260)])
    before = front_month([first, second])
    after = front_month([first, second, third])
    assert after[: len(before)] == before
    assert after[-1].factor == pytest.approx(0.8 * 0.8)


def test_the_jump_is_never_measured_on_or_after_the_roll_day() -> None:
    old = Contract(MARCH, [bar("2025-03-17 08:30", 100)])
    new = Contract(JUNE, [bar("2025-03-17 08:30", 125)])
    with pytest.raises(ValueError, match="share no bar before the Roll"):
        front_month([old, new])


def test_hourly_candles_start_at_0830_and_the_last_ends_with_the_session() -> None:
    day = session("2025-03-05")
    front = front_month([Contract(MARCH, full_session(day))])
    candles = list(session_candles(front, [day], timedelta(hours=1)))
    assert [c.end.astimezone(CT).strftime("%H:%M") for c in candles] == [
        *("09:30", "10:30", "11:30", "12:30", "13:30", "14:30"),
        "15:00",
    ]
    assert [c.bars for c in candles] == [12] * 6 + [6]


def test_a_candle_uses_the_bars_that_exist_and_fills_nothing_in() -> None:
    day = session("2025-07-03", close="12:00")
    bars = [bar("2025-07-03 08:30", 100, high=103), bar("2025-07-03 08:40", 101, low=98), bar("2025-07-03 12:00", 9)]
    candles = list(session_candles(front_month([Contract(SEPTEMBER, bars)]), [day], timedelta(minutes=15)))
    assert len(candles) == 1  # neither the empty ones nor the bar after the early close
    assert candles[0].bar == Bar(ct("2025-07-03 08:30"), 100, 103, 98, 101, 20)
    assert (candles[0].bars, candles[0].expected) == (2, 3)


def test_a_candle_length_that_bars_cannot_form_is_refused() -> None:
    with pytest.raises(ValueError, match="multiple of"):
        list(session_candles([], [], timedelta(minutes=7)))


def test_tws_hours_become_a_session_that_ends_at_1500_at_the_latest() -> None:
    normal = to_session("20250305-09:30:00", "20250305-16:15:00", "US/Eastern")
    early = to_session("20250703-09:30:00", "20250703-13:00:00", "US/Eastern")
    assert normal == session("2025-03-05")
    assert not normal.closes_early
    assert early == session("2025-07-03", close="12:00")
    assert early.closes_early


def test_each_contract_is_downloaded_from_a_week_before_it_becomes_the_front_month() -> None:
    periods = list(front_periods([MARCH, JUNE, SEPTEMBER], today=date(2025, 3, 12)))
    assert periods == [(MARCH, FIRST_DAY), (JUNE, date(2025, 3, 10))]


def test_months_include_the_first_and_the_last() -> None:
    assert [m.first for m in months(date(2025, 11, 20), date(2026, 1, 1))] == [
        date(2025, 11, 1),
        date(2025, 12, 1),
        date(2026, 1, 1),
    ]


def test_days_that_a_month_request_leaves_out_are_requested_too() -> None:
    days = [bar(f"2025-{day} 08:30", 100) for day in ("06-27", "06-30", "07-01", "07-02", "07-03", "07-31", "08-01")]
    asked = []

    def request(end: datetime, duration: str) -> list[Bar]:
        asked.append(duration)
        first = ct("2025-07-03 00:00") if duration == "1 M" else end - timedelta(days=2)
        return [b for b in days if first <= b.start < end]

    assert collect(request, ct("2025-07-01 00:00"), ct("2025-08-01 00:00")) == days[2:6]
    assert asked == ["1 M", "1 W", "1 W"]


def test_a_month_whose_start_stays_missing_is_an_error() -> None:
    late = [bar("2025-07-03 08:30", 100)]
    with pytest.raises(RuntimeError, match="nothing before"):
        collect(lambda end, duration: late, ct("2025-07-01 00:00"), ct("2025-08-01 00:00"))


def test_files_give_back_what_was_written(tmp_path: Path) -> None:
    bars = [bar("2025-03-14 14:55", 5638.25), bar("2025-04-01 08:30", 5600.5)]
    write_bars(tmp_path / "ES" / "2025-06-20" / "2025-03.csv", bars[:1])
    write_bars(tmp_path / "ES" / "2025-06-20" / "2025-04.partial.csv", bars[1:])
    write_sessions(tmp_path / "sessions.csv", [session("2025-03-14")])
    assert read_contracts(tmp_path / "ES") == [Contract(JUNE, bars)]
    assert read_sessions(tmp_path / "sessions.csv") == [session("2025-03-14")]
    assert read_bars(tmp_path / "ES" / "2025-06-20" / "2025-03.csv") == bars[:1]


def test_missing_bars_are_counted_per_session() -> None:
    complete, gap, absent = session("2025-03-05"), session("2025-03-06"), session("2025-03-07")
    bars = full_session(complete) + full_session(gap)[2:]
    assert missing_bars(bars, [complete, gap, absent]) == {gap.day: 2, absent.day: 78}


def test_impossible_bars_are_found_and_good_ones_are_not() -> None:
    good = bar("2025-03-05 08:30", 100, high=101, low=99)
    assert list(bar_findings([good])) == []
    bad = [bar("2025-03-05 08:37", 100), bar("2025-03-05 08:30", 100, high=99), good]
    found = "\n".join(bar_findings(bad))
    assert "5-minute step" in found
    assert "impossible prices" in found
    assert "not later" in found


def test_a_large_move_inside_a_session_is_listed_but_an_overnight_gap_is_not() -> None:
    first, second = session("2025-03-05"), session("2025-03-06")
    bars = full_session(first, 100) + full_session(second, 110)
    assert list(jumps(bars, [first, second])) == []
    bars[10] = Bar(bars[10].start, 105, 105, 105, 105, 10)
    assert len(list(jumps(bars, [first, second]))) == 2
