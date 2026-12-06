"""Repository task directories keyed by the frozen procurement family IDs."""

from pathlib import Path


MODEL = "gpt-6.2-sol"
REASONING_EFFORT = "high"

_TASK_NAMES = {
    "AS-001": ("purchase-orders", "v15-order-settlement"),
    "AS-002": ("supplier-due-diligence", "v15-supplier-clearance"),
    "AS-003": ("accounts-payable", "v15-payment-certification"),
}


def task_path(family):
    business, version = _TASK_NAMES[family]
    return Path("Finance_Security", "procurement", business, "cross-page-reconciliation", version)
