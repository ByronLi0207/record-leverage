"""Count inclusive Gumbel reference tails on integer measurement bins."""

from __future__ import annotations

from decimal import Decimal, localcontext
import math

import numpy as np
from numpy.typing import NDArray

# Euler's constant, DLMF 5.2.3 and its linked digit table.
_EULER = Decimal("0.57721566490153286060651209008240243104215933593992359880576723488486772677766467")


def _scale_weight(period: float, size: int) -> tuple[int, int]:
    """Return n*a_T / ((n-2)*log(2)) as a high-precision rational."""
    with localcontext() as context:
        # Keep the digits needed to distinguish 1 - 1/T from 1 even for
        # a very large finite period. Accuracy near the sign change matters.
        context.prec = 64 + max(0, math.floor(math.log10(period)))
        period_decimal = Decimal.from_float(period)
        probability = (period_decimal - 1) / period_decimal
        reduced = -(-probability.ln()).ln()
        weight = (reduced - _EULER) * size / ((size - 2) * Decimal(2).ln())
        return weight.as_integer_ratio()


class RoundedGumbelRanks:
    """Accumulate integer-bin comparisons against a fixed observed sample."""

    def __init__(self, observed: NDArray[np.float64], periods: tuple[float, ...], *,
                 mismatched: bool) -> None:
        self.size = len(observed)
        self.gap_weights = range(1 - self.size, self.size, 2)
        self.period_weights = tuple(_scale_weight(period, self.size) for period in periods)
        self.matched_signs = tuple((num + den > 0) - (num + den < 0) for num, den in self.period_weights)
        ordered = sorted(map(int, observed))
        self.observed_gaps = self._pair_gaps(ordered)
        self.observed_maximum_distance = self.size * ordered[-1] - sum(ordered)
        self.matched_upper = [0] * len(periods)
        self.mismatched_upper = [0] * len(periods) if mismatched else None
        self.matched_invalid = 0
        self.mismatched_invalid = 0

    def _pair_gaps(self, ordered: list[int]) -> int:
        return sum(weight * value for weight, value in zip(self.gap_weights, ordered))

    def add(self, samples: NDArray[np.float64]) -> None:
        finite = np.isfinite(samples).all(axis=1)
        missing = len(samples) - int(np.count_nonzero(finite))
        self.matched_invalid += missing
        self.mismatched_invalid += missing
        for values in samples[finite]:
            ordered = sorted(map(int, values))
            total = sum(ordered)
            gaps = self._pair_gaps(ordered)
            target = self.observed_maximum_distance * gaps

            # For a maximum deletion, D_T is affine in the maximum distance
            # divided by the pair gaps. Compare the fractions by cross product.
            if ordered[-2] == ordered[0]:
                self.matched_invalid += 1
            else:
                maximum_distance = self.size * ordered[-1] - total
                difference = maximum_distance * self.observed_gaps - target
                order = (difference > 0) - (difference < 0)
                for i, sign in enumerate(self.matched_signs):
                    self.matched_upper[i] += order * sign >= 0

            if self.mismatched_upper is not None:
                removed = int(values[0])
                distance = sum(abs(value - removed) for value in ordered)
                if distance == gaps:
                    self.mismatched_invalid += 1
                    continue
                # Arbitrary first deletion has separate signed mean and scale
                # terms. Cross-multiply both before combining their coefficients.
                mean_term = (self.size * removed - total) * self.observed_gaps - target
                scale_term = distance * self.observed_gaps - target
                for i, (num, den) in enumerate(self.period_weights):
                    self.mismatched_upper[i] += mean_term * den + scale_term * num >= 0
