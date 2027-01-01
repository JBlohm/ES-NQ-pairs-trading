"""What trading costs: fees and slippage per contract, as locked in the test rules."""

from dataclasses import dataclass
from enum import StrEnum


class CostLevel(StrEnum):
    BASE = "base"
    STRESS = "stress"


@dataclass(frozen=True)
class Future:
    """One futures product. Fees are in dollars, slippage in ticks; both are for a round trip of one contract."""

    symbol: str
    index: str  # the future whose prices it follows: the micros are valued at ES and NQ prices
    multiplier: int
    fees: float
    base_ticks: int
    stress_ticks: int
    tick: float = 0.25

    def slippage_ticks(self, level: CostLevel) -> int:
        return self.base_ticks if level is CostLevel.BASE else self.stress_ticks

    def round_trip(self, level: CostLevel) -> float:
        """Fees and slippage in dollars."""
        return self.fees + self.slippage_ticks(level) * self.tick * self.multiplier


ES = Future("ES", "ES", 50, fees=4.48, base_ticks=1, stress_ticks=2)
NQ = Future("NQ", "NQ", 20, fees=4.48, base_ticks=3, stress_ticks=6)
MES = Future("MES", "ES", 5, fees=1.22, base_ticks=1, stress_ticks=2)
MNQ = Future("MNQ", "NQ", 2, fees=1.22, base_ticks=2, stress_ticks=4)
FUTURES = (ES, NQ, MES, MNQ)


@dataclass(frozen=True)
class Leg:
    """One side of a Pair: how many contracts of which future, negative if sold."""

    future: Future
    contracts: int

    def __post_init__(self) -> None:
        if not isinstance(self.contracts, int):
            raise ValueError(f"only whole contracts can be traded, not {self.contracts}")

    def profit(self, entry: float, exit_: float) -> float:
        """Before costs."""
        return (exit_ - entry) * self.future.multiplier * self.contracts

    def round_trip(self, level: CostLevel) -> float:
        return abs(self.contracts) * self.future.round_trip(level)
