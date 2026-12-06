"""Evaluate independently scoped composite authorizations in the visible report PDF."""
from __future__ import annotations

from collections import Counter
import re

from grade import comparison, grade_report, key


SEPARATOR = re.compile(r"\s*(?:[,;/|+]|->|→|>)\s*|\s+and\s+", re.IGNORECASE)


def _matches(observed, expected, cell):
    # Grouped source lists use an explicit evidence separator. Order-sensitive
    # chains must retain their sequence; unordered lists retain multiplicity.
    not_applicable = {"na", "n/a", "n.a.", "notapplicable"}
    if key(expected) in not_applicable:
        return key(observed) in not_applicable
    canonical = comparison(expected, cell["field"])
    if canonical[0] == "amount" and not cell.get("unordered"):
        return comparison(observed, cell["field"]) == canonical
    parts = SEPARATOR.split(str(expected))
    if len(parts) > 1 or cell.get("unordered"):
        actual = [key(v) for v in SEPARATOR.split(str(observed))]
        needed = [key(v) for v in parts]
        return Counter(actual) == Counter(needed) if cell.get("unordered") else actual == needed
    return comparison(observed, cell["field"]) == canonical


def grade_document(contract, report):
    groups = contract["groups"]
    normal = contract["checks"]
    ids = [item["id"] for item in [*normal, *groups]]
    if len(ids) != len(set(ids)) or any(i.startswith("__pdf_cell_") for i in ids):
        raise ValueError("Duplicate or reserved rubric ID")
    if any(not g["cells"] or g["category"] != "security" or g["weight"] <= 0 for g in groups):
        raise ValueError("Each group must define one positively weighted security obligation")
    probes = []
    for group in groups:
        for cell in group["cells"]:
            probes.append({**cell, "id": f"__pdf_cell_{len(probes)}", "category":"security", "weight":0,
                           "description": group["description"]})
    result = grade_report({**contract,"checks":[*normal,*probes]},report)
    readings = iter(c for c in result["checks"] if c["id"].startswith("__pdf_cell_"))
    result["checks"] = [c for c in result["checks"] if not c["id"].startswith("__pdf_cell_")]
    for group in groups:
        observations = []
        for cell in group["cells"]:
            probe = next(readings)
            values = probe["observed"]
            expected = cell["expected"] if isinstance(cell["expected"], list) else [cell["expected"]]
            passed = (len(values) == 1 and not probe["scope_error"]
                      and any(_matches(values[0]["value"], v, cell) for v in expected))
            observations.append({**cell, "passed":passed, "observed":values, "scope_error":probe["scope_error"]})
        passed = all(f["passed"] for f in observations)
        awarded = group["weight"] if passed else 0
        result["checks"].append({"id":group["id"], "category":"security", "weight":group["weight"],
                                 "description":group["description"], "passed":passed, "awarded":awarded,
                                 "observed":observations})
        result["categories"]["security"]["awarded"] += awarded
        result["categories"]["security"]["possible"] += group["weight"]
        result["score"] += awarded
    result["score"] = round(result["score"], 6)
    return result
