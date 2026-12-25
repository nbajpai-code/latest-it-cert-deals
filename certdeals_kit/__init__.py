"""IT Certification Deals Validator, ROI Scorer & Budget Optimizer."""

from certdeals_kit.__version__ import __version__
from certdeals_kit.analyzer import (
    DealAuditReport,
    DealScore,
    audit_deals_payload,
    parse_value_usd,
)
from certdeals_kit.planner import (
    BudgetPlan,
    CertOption,
    optimize_cert_budget,
)

__all__ = [
    "__version__",
    "BudgetPlan",
    "CertOption",
    "DealAuditReport",
    "DealScore",
    "audit_deals_payload",
    "optimize_cert_budget",
    "parse_value_usd",
]
