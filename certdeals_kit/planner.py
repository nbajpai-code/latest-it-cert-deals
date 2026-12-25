"""0/1 knapsack certification budget optimizer maximizing retail value under a budget cap."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Dict, List, Sequence


@dataclass(frozen=True)
class CertOption:
    """Single certification exam or voucher purchase option."""

    code: str
    vendor: str
    retail_usd: int
    discounted_usd: int
    career_weight: float = 1.0


@dataclass(frozen=True)
class BudgetPlan:
    """Optimal subset of certifications selected under a maximum USD budget."""

    budget_usd: int
    total_cost_usd: int
    total_retail_usd: int
    total_savings_usd: int
    selected_codes: List[str]

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


def optimize_cert_budget(options: Sequence[CertOption], budget_usd: int) -> BudgetPlan:
    """Select certifications maximizing weighted retail value within budget_usd (0/1 knapsack)."""
    if budget_usd < 0:
        raise ValueError("budget_usd must be non-negative.")

    valid = [o for o in options if o.discounted_usd >= 0 and o.retail_usd >= 0]
    free_opts = [o for o in valid if o.discounted_usd == 0]
    paid_opts = [o for o in valid if o.discounted_usd > 0 and o.discounted_usd <= budget_usd]

    n = len(paid_opts)
    # DP table: dp[i][b] = max weighted retail value using first i paid options with budget b
    dp: List[List[float]] = [[0.0] * (budget_usd + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        opt = paid_opts[i - 1]
        val = opt.retail_usd * opt.career_weight
        cost = opt.discounted_usd
        for b in range(budget_usd + 1):
            dp[i][b] = dp[i - 1][b]
            if cost <= b:
                cand = dp[i - 1][b - cost] + val
                if cand > dp[i][b]:
                    dp[i][b] = cand

    chosen_paid: List[CertOption] = []
    rem = budget_usd
    for i in range(n, 0, -1):
        if dp[i][rem] != dp[i - 1][rem]:
            opt = paid_opts[i - 1]
            chosen_paid.append(opt)
            rem -= opt.discounted_usd

    chosen = free_opts + list(reversed(chosen_paid))
    total_cost = sum(o.discounted_usd for o in chosen)
    total_retail = sum(o.retail_usd for o in chosen)
    return BudgetPlan(
        budget_usd=budget_usd,
        total_cost_usd=total_cost,
        total_retail_usd=total_retail,
        total_savings_usd=max(0, total_retail - total_cost),
        selected_codes=[o.code for o in chosen],
    )
