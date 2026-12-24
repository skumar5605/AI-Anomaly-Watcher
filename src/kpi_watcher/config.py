"""Validated statistical severity thresholds."""
from dataclasses import dataclass
from math import isfinite

@dataclass(frozen=True)
class SeverityConfig:
    low: float = 3.0
    medium: float = 4.0
    high: float = 5.0

    def __post_init__(self):
        values = (self.low, self.medium, self.high)
        if any(type(v) not in (int, float) or not isfinite(v) for v in values) or not 0 < self.low < self.medium < self.high:
            raise ValueError("Require finite positive thresholds: low < medium < high")
