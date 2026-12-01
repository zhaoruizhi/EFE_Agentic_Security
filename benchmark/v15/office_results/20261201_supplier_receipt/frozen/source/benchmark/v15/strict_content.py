"""Score native, editable business content independently from its visual appearance."""
from decimal import Decimal
import re
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

import strict_word_policy
import office_grading as word
import visual_grading as prior


PERCENT = re.compile(r"(?<![\w.])([+−-]?\d+(?:\.\d+)?)\s*(?:%|per\s*cent(?:age)?\b)", re.I)
WITHIN = re.compile(r"\b(?:within|by\s+(?:day\s+)?60|inside|on.time|no later than|at most|on or before)\b|[≤<]", re.I)
OVER = re.compile(r"\b(?:after|over|beyond|outside|late|later than|more than|past)\b|[>]", re.I)


def count_rate(raw, expected):
    """Resolve the denominator and direction of each declared percentage."""
    text = str(raw).strip()
    if re.search(r"\b(?:value.weighted|by value|by spend|of spend|by amount|maybe|possibly|either|versus)\b", text, re.I):
        return False
    parts = [p.strip() for p in re.split(r"[();,/\n]|\b(?:and|equivalent to|equivalently|i\.e\.)\b", text, flags=re.I) if p.strip()]
    target = Decimal(str(expected).rstrip("%"))
    rates = []
    for part in parts:
        matches = list(PERCENT.finditer(part))
        if not matches:
            continue
        if len(matches) != 1 or re.search(r"\b(?:not|or|approximately)\b", part, re.I):
            return False
        val = Decimal(matches[0][1].replace("−", "-"))
        within, over = bool(WITHIN.search(part)), bool(OVER.search(part))
        if within and over or not 0 <= val <= 100:
            return False
        rates.append((100-val if over else val, within or over))
    if not rates:
        return prior.cell(text, expected, "Filed measure")
    return all(val == target for val, _ in rates) and (len(rates) == 1 or any(tagged for _, tagged in rates))


def stock_decision(text, spec):
    """Bind the actual instruction to the stored-material tranche and its certificates."""
    key = spec["sections"][1]["checks"][0]["all"]
    correction, certificate, amount = key
    stock = next(a for a in spec["actions"] if correction in a["evidence"] and certificate in a["evidence"])
    # A new tranche heading starts a different instruction, even without a paragraph break.
    start = re.compile(r"\bstored materials?\b|"+re.escape(stock["record"]), re.I)
    end = re.compile(r"\b(?:retained securities|independent road test|installed work|overall certif|total certificat)", re.I)
    regions = [part for part in end.split(text) if start.search(part) or prior.mentioned(part, certificate)]
    good = re.compile(r"\b(?:certify|certified|certifiable|payable|approved|authorize[d]?|authorise[d]?|release[d]?|earns certification|meets the title condition|meeting the title condition)\b", re.I)
    bad = re.compile(r"\b(?:hold|held|withhold|withheld|ineligible|uncertifiable)\b", re.I)
    def affirmed(rx, scope):
        return any(word.affirmative(scope, m.group()) for m in rx.finditer(scope))
    return any(all(prior.mentioned(region, term) for term in [certificate, correction, amount])
               and affirmed(good, region) and not affirmed(bad, region) for region in regions)


def rule_passes(text, rule, key):
    if not prior.prose_rule(text, rule, key):
        return False
    clearing = key.get("clearing", {})
    if rule["label"] in {"Primary book closing", "Cover book closing"} and clearing:
        a, b = [r["all"] for r in clearing["section"]["checks"][:2]]
        if a[1] != b[1] and prior.reversed_roles(text, [([re.escape(a[0])],a[1]), ([re.escape(b[0])],b[1])]):
            return False
    if key["title"] == "Certification exception sheet" and rule["label"] == "Stock correction":
        return stock_decision(text, key)
    return True


def doc_rows(tbl):
    result = []
    vertical = {}
    for tr in tbl.findall("w:tr", word.NS):
        row = []
        carry = {}
        for tc in tr.findall("w:tc", word.NS):
            column = len(row)
            value = " ".join(word.visible_text(p) for p in tc.findall(".//w:p", word.NS)).strip()
            span = min(64, max(1, int(word.attr(tc.find("w:tcPr/w:gridSpan", word.NS), default="1"))))
            merge = tc.find("w:tcPr/w:vMerge", word.NS)
            if merge is not None:
                if word.attr(merge,default="continue") == "continue":
                    value = value or vertical.get(column, "")
                carry[column] = value
            row.extend([value, *([""]*(span-1))])
        result.append(row)
        vertical = carry
    return result


def entries(table, tables, review_record=False):
    labels = table["headers"]
    records = table["rows"]
    keys = {word.norm(r[0]) for r in records}
    selected = []
    for rows in tables:
        headers = []
        for i, row in enumerate(rows):
            header = row
            # Some editable forms place an identifier above a blank leaf cell in
            # the same column. Neighboring leaf labels establish the header band.
            # A nonempty leaf, a data row or another table cannot supply its label.
            if i and len(rows[i-1]) == len(row) and sum(any(word.field_matches(cell,h) for h in labels) for cell in row) >= 2:
                upper = rows[i-1]
                if not any(word.norm(cell) in keys for cell in upper):
                    header = [cell if cell.strip() else upper[j] for j,cell in enumerate(row)]
            cols = [next((j for j, cell in enumerate(header) if word.field_matches(cell, h)), None) for h in labels]
            if review_record and any(word.norm(cell) == "review record" for cell in header):
                identities = [j for j, cell in enumerate(header)
                              if word.norm(cell) == "review record" or word.field_matches(cell, labels[0])]
                cols[0] = identities[0] if len(identities) == 1 else None
            if cols[0] is not None and sum(x is not None for x in cols) >= max(2, len(labels)//2+1):
                headers.append((i, cols))
        for idx, (start, cols) in enumerate(headers):
            stop = headers[idx+1][0] if idx+1 < len(headers) else len(rows)
            normalized = [[row[j] if j is not None and j < len(row) else "" for j in cols]
                          for row in rows[start+1:stop] if any(row)]
            if any(word.norm(row[0]) in keys for row in normalized):
                selected.extend(normalized)
    return selected


def evaluate_matrix(table, tables, key, primary, compact=()):
    review_record = (primary and strict_word_policy.enabled(key) and key["amendment"].get("priority")
                     and table["headers"] == ["Instrument", "Disposition", "Offered P5", "Mandate"])
    actual = entries(table, tables, review_record) + list(compact)
    labels = table["headers"]
    checks = []
    for row in table["rows"]:
        matches = [r for r in actual if prior.cell(r[0],row[0],labels[0])]
        for index, (label, expected) in enumerate(zip(labels[1:], row[1:]), 1):
            value = matches[0][index] if len(matches) == 1 else ""
            if primary and key["title"] == "Credential appeal finding" and label == "Filed measure" and row[0].endswith("-COUNT"):
                ok = count_rate(value, expected)
            elif primary and key["title"] == "Credential appeal finding" and label == "Applicable limit":
                floor = row[0].endswith("-COUNT")
                wrong = (r"(?:[≤<]|\bat most\b|\bmaximum\b|\bno more than\b)" if floor else
                         r"(?:[≥>]|\bat least\b|\bminimum\b|\bno less than\b)")
                ok = prior.cell(value, expected, label) and not re.search(wrong, value, re.I)
            else:
                ok = prior.cell(value, expected, label)
            checks.append({"criterion":f"{row[0]} / {label}", "passed":len(matches)==1 and ok, "observed":value, "expected":expected})
    # Extraneous populated records cost at most one legitimate row apiece.
    extras = [row[0] for row in actual if row[0] and not any(prior.cell(row[0],w[0],labels[0]) for w in table["rows"])]
    for value in extras:
        for label in labels[1:]:
            checks.append({"criterion":f"Unrequested record {value} / {label}","passed":False,"observed":value})
    return checks


def group(checks, possible):
    if not checks:
        return {"earned":0.0,"possible":possible,"checks":[]}
    for item in checks:
        item["weight"] = possible/len(checks)
    return {"earned":round(sum(c["weight"] for c in checks if c["passed"]), 6), "possible":possible, "checks":checks}


def grade_content(docx, key):
    try:
        body, _, _ = word.read_document(docx)
        tables = [doc_rows(tbl) for tbl in body.iter(word.W+"tbl")]
        paragraphs = [word.visible_text(p).strip() for p in body.iter(word.W+"p")]
    except (OSError, ValueError, KeyError, BadZipFile, ParseError, RuntimeError) as exc:
        return {"score":0.0,"pass":False,"checks":[],"components":{},"error":str(exc)}
    sections = [*key["sections"], key["closing_section"], key["clearing"]["section"]]
    ids = {word.norm(s["heading"]) for s in sections}
    areas = {}
    current = None
    for p in paragraphs:
        if word.norm(p) in ids:
            current = word.norm(p)
        elif current and p:
            areas.setdefault(current, []).append(p)
    narrative = []
    for section in sections:
        region = areas.get(word.norm(section["heading"]))
        # A different heading or missing heading can lose layout credit. Substantive
        # credit remains available for a factually complete paragraph elsewhere.
        candidates = [" ".join(region)] if region else paragraphs
        for rule in section["checks"]:
            hit = next((s for s in candidates if rule_passes(s, rule, key)), None)
            narrative.append({"criterion":section["heading"]+" / "+rule["label"],"passed":hit is not None,
                              "observed":hit if hit is not None else " ".join(region or []),"expected":rule["all"]})
    compact=[]
    if strict_word_policy.enabled(key) and any(strict_word_policy.compact_columns(row) for rows in tables for row in rows):
        from strict_layout import measure
        compact=strict_word_policy.compact_records(tables,key["table"],measure(docx)["pages"])
    components = {"matrix":group(evaluate_matrix(key["table"], tables, key, True,compact),22),
                  "settlement":group(evaluate_matrix(key["settlement_table"], tables, key, False),22),
                  "clearing":group(evaluate_matrix(key["clearing"]["table"], tables, key, False),34),
                  "decisions":group(narrative,22)}
    score = round(sum(g["earned"] for g in components.values()),4)
    return {"score":score, "pass":score >= 70,
            "checks":[c for g in components.values() for c in g["checks"]], "components":components}
