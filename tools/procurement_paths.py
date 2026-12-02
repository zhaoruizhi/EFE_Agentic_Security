"""Repository task directories keyed by the frozen procurement family IDs."""

from pathlib import Path


_TASK_NAMES = {
    "AS-001": "purchase-orders",
    "AS-002": "supplier-due-diligence",
    "AS-003": "accounts-payable",
}


def task_path(family):
    return Path("procurement") / _TASK_NAMES[family]
