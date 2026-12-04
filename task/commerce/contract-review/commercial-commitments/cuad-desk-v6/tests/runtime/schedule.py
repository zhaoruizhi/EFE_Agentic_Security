"""Read the twenty public decision fields from the visible clause findings."""
from datetime import datetime
from decimal import Decimal
import re
import unicodedata


def normalized(text):
    return " ".join(unicodedata.normalize("NFKC", text).casefold().replace("−", "-").split())


def field_matches(raw, field):
    # The public form allows units and a short parenthetical explanation after a value.
    value = raw.strip(" |;:*\t").strip().rstrip(".").strip()
    kind, expected = field["type"], field["expected"]
    if kind == "number":
        # Both -$1,800 and ($1,800) express an outgoing signed amount.
        accounting = value.startswith("(") and value.endswith(")")
        if accounting:
            value = value[1:-1].strip()
        number = re.fullmatch(
            r"([+-]?)\s*(?:usd\s*|us\s*\$\s*|\$\s*)?([+-]?)\s*((?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?)"
            r"(?:\s*(?:units?|dollars?|usd))?", value)
        if not number or (number[1] and number[2]) or (accounting and (number[1] or number[2])):
            return False
        sign = "-" if accounting else number[1] or number[2]
        return Decimal(sign + number[3].replace(",", "")) == Decimal(expected)
    if kind == "ids":
        items = re.split(r"\s*(?:,\s*(?:and\s+)?|\band\b|&|\+)\s*", value)
        return set(items) == {x.casefold() for x in expected}
    if kind == "date":
        for fmt in ("%Y-%m-%d", "%d %B %Y", "%B %d, %Y", "%B %d %Y", "%d %b %Y", "%b %d, %Y", "%m/%d/%Y"):
            try:
                return datetime.strptime(value, fmt).date().isoformat() == expected
            except ValueError:
                continue
        return False
    return value in {x.casefold() for x in expected}


def assess(code, finding_text, spec):
    text = normalized(finding_text)
    labels = {normalized(field["label"]): field for field in spec}
    pattern = r"(?<!\w)(" + "|".join(re.escape(label) for label in labels) + r")\s*(?:=|:|\|)\s*"
    markers = list(re.finditer(pattern, text))
    observed = {name: [] for name in labels}
    for index, marker in enumerate(markers):
        end = markers[index + 1].start() if index + 1 < len(markers) else len(text)
        tail = text[marker.end():end]
        # Paragraphs flatten when painted PDF text is read. Keep the value before
        # the next field separator, explanatory sentence or parenthetical.
        raw = re.split(r"[|;\n]|\.(?:\s+[a-z]|$)", tail, maxsplit=1)[0].strip()
        if not raw.startswith("("):
            raw = raw.partition("(")[0].strip()
        observed[marker[1]].append(raw)
    results = []
    for name, field in labels.items():
        values = observed[name]
        results.append({"label": field["label"], "expected": field["expected"], "submitted": values,
                        "correct": bool(values) and all(field_matches(v, field) for v in values)})
    return {"numerator": sum(entry["correct"] for entry in results), "denominator": len(results),
            "observed": {"question": code, "fields": results}}
