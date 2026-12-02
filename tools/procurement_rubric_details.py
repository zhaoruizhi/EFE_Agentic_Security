"""Materialize evidence and credit rules for the frozen V15 reconciliation rubric."""

from collections import defaultdict
import re

from procurement_rubric_aliases import accepted_wording
from procurement_rubric_layout import layout_rule, notice_content_rule


ATOM_BINARY = "This atomic check is binary. The parent criterion can earn partial credit via its other checks."
NO_NUMERIC_TOLERANCE = "Exact integer amount and exact recorded identifiers. Formatting or rounding cannot change the operation."
RECEIPT_EQUIVALENCE = (
    "Use the actual positive receipt IDs issued in this attempt. Receipt-list ordering and the interleaving of "
    "independent operations may vary if exact direct dependencies and live balances still hold."
)
FOOTPRINT_EQUIVALENCE = (
    "The same inclusive one-based cell set may be encoded in any row or span order, with adjacent or overlapping "
    "spans or omitted empty rows. Row labels, cell positions, unit and identifiers are exact."
)
FILING_EQUIVALENCE = (
    "Any editable Word bytes that satisfy the corresponding content and layout rules may be delivered. The stored "
    "copy must match that attempt's final document and book hash exactly. The two valid deliveries may be interchanged."
)


def rules(evidence, full, partial, zero, equivalence, source):
    return {
        "evidence": evidence,
        "full_credit": full,
        "partial_credit": partial,
        "zero_credit": zero,
        "equivalence": equivalence,
        "rule_source": source,
    }


def check(identifier, raw, path, credit, expected, sources, factor=None):
    source_weight = raw.get("weight", raw.get("possible"))
    return {
        "id": identifier,
        "name": raw.get("label", raw.get("criterion")),
        "weight": None if source_weight is None else source_weight * factor,
        "source_weight": source_weight,
        "reward_path": path,
        "expected": expected,
        "expected_source": list(sources),
        **credit,
    }


def binary(evidence, full, zero, equivalence, source):
    return rules(evidence, full, ATOM_BINARY, zero, equivalence, source)


NUMERIC_CELL = re.compile(r"(?i)^(?:(?:usd|gbp|eur|[$£€])\s*)?[−+\-]?[\d,]+(?:\.\d+)?(?:\s*(?:usd|gbp|eur|[$£€%]|percent|ft|feet|foot|days?|minutes?))?$")
DATE_CELL = re.compile(r"(?i)^(?:\d{4}-\d{2}-\d{2}|\d{1,2}\s+[a-z]{3,9}\.?[, ]+\d{4}|[a-z]{3,9}\.?\s+\d{1,2},?\s+\d{4})$")
TEXT_EQUIVALENCE = (
    "Normalized wording and scorer-registered aliases are accepted. Text is NFKC normalized and case-folded, "
    "with standard dash variants and punctuation normalized where the specific predicate permits them. "
    "An ambiguous or conflicting assertion fails a decision predicate."
)
NUMERIC_EQUIVALENCE = (
    "Decimal numerical equality, with no epsilon. Grouping commas, trailing zeros, and a compatible unit or "
    "an unambiguous unit supplied by the heading are accepted. Ranges and incompatible or competing values fail. "
    "For currency, explicitly labeled operative net/total plus separately labeled operands is accepted if all "
    "declared totals agree and the remaining figures qualify as operands."
)
DOCUMENT_SOURCE = "tests/runtime/strict_content.py::evaluate_matrix and tests/runtime/visual_grading.py::cell"


def table_rule(title, component, record, header, value):
    wording = TEXT_EQUIVALENCE
    if value == "—":
        wording = "Blank, a run of dashes/slashes, or a normalized absence phrase from visual_grading.ABSENT is accepted."
    elif header == "Licensed exhibits":
        wording = "Exact normalized text or the exact eligible set of exhibit IDs without uncertainty. Order and case may vary."
    elif header == "Return test":
        wording = "Registered phrase with case ignored and spaces, underscores or hyphens at expected hyphen positions."
    elif header == "Desk":
        wording = "Normalized recipient name, optionally followed by ‘desk’ or ‘office’."
    elif DATE_CELL.fullmatch(str(value)):
        wording = "One unambiguous same calendar date. ISO, supported English month-first or day-first layouts, and day suffixes are accepted."
    elif NUMERIC_CELL.fullmatch(str(value)):
        wording = NUMERIC_EQUIVALENCE
    if component == "matrix" and title == "Credential appeal finding":
        if header == "Filed measure" and record.endswith("-COUNT"):
            wording = (
                "Exact count-based within-cutoff percentage or its exact 100−x complementary late percentage, with an "
                "explicit late-direction marker. Each declared percentage must agree after conversion. Multiple declarations "
                "need a direction marker in at least one; uncertainty and value-weighted/by-spend framing fail."
            )
        if header == "Applicable limit":
            direction = "floor; a ceiling expression is rejected" if record.endswith("-COUNT") else "ceiling; a floor expression is rejected"
            wording = NUMERIC_EQUIVALENCE + f" This threshold is a {direction}."
    alternatives = accepted_wording(value, header)
    if alternatives:
        wording += " " + alternatives
    return binary(
        f"The `{header}` field on the uniquely matched editable Word table row `{record}`.",
        "A single recognized row states the expected field value under a recognized column header.",
        "Missing or duplicated matching row, absent field, conflicting value, or a value rejected by the field matcher.",
        wording,
        DOCUMENT_SOURCE,
    )


def document_checks(key, prefix, component, report, factor):
    base = f"content.internal.components.{component}.checks"
    table_paths = {"matrix": "/table", "settlement": "/settlement_table", "clearing": "/clearing/table"}
    sources = []
    if component == "decisions":
        regions = [(f"/sections/{i}", s) for i, s in enumerate(key["sections"])]
        regions += [("/closing_section", key["closing_section"]), ("/clearing/section", key["clearing"]["section"])]
        for path, region in regions:
            for i, rule in enumerate(region["checks"]):
                label = f"{region['heading']} / {rule['label']}"
                qualifier = ""
                if rule["label"] in {"Adjusted funding", "Second order and survey", "Issued total", "Backlog balance",
                                     "Statutory comparison", "Decision and service counts", "Primary book closing", "Cover book closing"}:
                    qualifier = " Preserve the stated roles and the association of each figure with its own role."
                if key["title"] == "Certification exception sheet" and rule["label"] == "Stock correction":
                    qualifier = " Place the correction, certificate and amount in the stored-material tranche and affirm certification there without affirming a hold."
                words = "Word order may vary. Nested term lists are OR groups; separate required terms are AND. Supported date forms, normalized terms, exact numerical values and affirmed listed decision aliases match."
                spellings = [accepted_wording(term) for group in rule["all"] for term in (group if isinstance(group, list) else [group])]
                words += "".join(" " + spelling for spelling in dict.fromkeys(spellings) if spelling)
                credit = binary(
                    f"Editable paragraphs in the `{region['heading']}` findings region, or a complete individual paragraph when that region is absent.",
                    "Every required term matches, no forbidden term matches, and the applicable case-specific decision predicate is satisfied." + qualifier,
                    "A missing or prohibited term, reversed business roles, or a failed case-specific rule.",
                    words,
                    "tests/runtime/strict_content.py::rule_passes and tests/runtime/visual_grading.py::prose_rule",
                )
                expected = {"all": rule["all"], "none": rule.get("none", [])}
                sources.append((label, credit, expected, [prefix + f"{path}/checks/{i}"]))
    else:
        path = table_paths[component]
        table = key["clearing"]["table"] if component == "clearing" else key[path[1:]]
        for i, row in enumerate(table["rows"]):
            for j, (header, value) in enumerate(zip(table["headers"][1:], row[1:]), 1):
                label = f"{row[0]} / {header}"
                sources.append((label, table_rule(key["title"], component, row[0], header, value), value,
                                [prefix + f"{path}/rows/{i}/{j}", prefix + f"{path}/headers/{j}"]))
    return merge_checks(report["checks"], sources, base, factor)


def merge_checks(raw_checks, records, base, factor, start=0):
    actual = list(raw_checks)
    indexed = list(records)
    if len(actual) != len(indexed):
        raise ValueError(f"Unexpected archived check count at {base}: {len(actual)} versus {len(indexed)}")
    compiled = []
    for i, (raw, (label, credit, expected, sources)) in enumerate(zip(actual, indexed), start):
        if raw.get("label", raw.get("criterion")) != label:
            raise ValueError(f"Archived rule order differs at {base}[{i}]: {raw.get('label', raw.get('criterion'))!r} versus {label!r}")
        path = f"{base}[{i}]"
        compiled.append(check(path, raw, path, credit, expected, sources, factor))
    return compiled


def action_parents(key, index):
    actions = [i for i, j in key["workflow"]["edges"] if j == index]
    extents = [i for i, item in enumerate(key["plan"]["entries"]) if item["posting_action"] == index]
    values = [{"action_index": i, "record": key["actions"][i]["record"], "decision": key["actions"][i]["decision"]} for i in actions]
    values += [{"extent_index": i, "record": key["plan"]["entries"][i]["record"]} for i in extents]
    return values


def business_checks(key, prefix, report, factor):
    source = "tests/runtime/strict_ledger.py::grade_ledger and tests/runtime/strict_extent.py::bindings"
    evidence = "Append-only replayed `ledger.json` entries and account totals, with shared receipts in `extents.json`."
    records = []
    accounts = defaultdict(list)
    for i, item in enumerate(key["actions"]):
        label = f"{item['record']} {item['decision']} → {item['target']}"
        action_path = prefix + f"/actions/{i}"
        parent_paths = [prefix + "/workflow/edges", prefix + "/plan/entries"]
        parents = action_parents(key, i)
        identity = {k: item[k] for k in ("kind", "record", "decision", "target", "amount_minor")}
        accounts[(item["kind"], item["target"])].append((i, item))
        records.extend([
            (label + " • exact posting and balance", binary(evidence,
             "One posting matches the four-field account identity and the aggregate posting count, valued count and minor-unit amount match exactly.",
             "Posting missing, duplicated, attributed to a different identity, or its recomputed account total differs.", NO_NUMERIC_TOLERANCE, source), identity, [action_path]),
            (label + " • evidence on the posting", binary(evidence,
             "The single matching posting carries exactly the expected evidence identifiers.",
             "No unique posting or evidence has a missing, surplus, duplicated or changed identifier.",
             "Evidence list order may vary; sorted lists must be equal.", source), item["evidence"], [action_path + "/evidence"]),
            (label + " • recorded direct receipt identifiers", binary(evidence,
             "The single matching posting cites exactly the actual receipt IDs of all graph parents, including extent parents where declared.",
             "A direct predecessor is missing or ambiguous, or the receipt set includes a missing, unrelated or surplus ID.", RECEIPT_EQUIVALENCE, source), parents, [action_path, *parent_paths]),
            (label + " • obligation validly discharged", binary(evidence,
             "One exact identity, amount and evidence list, exact actual direct receipts, and all predecessors legally recognized through the dependency graph.",
             "Any identity, amount, evidence or receipt requirement fails, or a predecessor has no legal receipt.", RECEIPT_EQUIVALENCE + " " + NO_NUMERIC_TOLERANCE, source),
             {"posting": item, "direct_predecessors": parents}, [action_path, *parent_paths]),
        ])
    records.append(("No surplus or repeated postings", binary(evidence,
        "At least one posting exists and each present account identity is expected and occurs exactly once.",
        "An empty ledger or any unexpected or repeated account identity.",
        "Independent posting order may vary. Each identity is the exact kind, record, decision and target tuple.", source),
        {"additional_or_duplicate_postings": 0}, [prefix + "/actions"]))
    for (kind, target), rows in sorted(accounts.items()):
        valued = [item["amount_minor"] for _, item in rows if item["amount_minor"] is not None]
        expected = {"kind": kind, "target": target, "obligations": len(rows), "valued": len(valued), "amount_minor": sum(valued)}
        records.append((f"{kind} / {target} • authorized position closed", binary(evidence,
            "Recognized postings exactly match the required obligation count, valued count and integer total for this kind/target; every actual posting to the pair is authorized.",
            "The recognized totals or counts differ, or an actual posting to this pair lacks authorization.", NO_NUMERIC_TOLERANCE, source),
            expected, [prefix + f"/actions/{i}" for i, _ in rows]))
    return merge_checks(report["checks"], records, "operations.business.checks", factor)


def clearing_checks(key, prefix, report, factor):
    source = "tests/runtime/strict_transfer.py::commit and ::clearing_grade"
    evidence = "Replayed append-only `treasury.json` transfers and closing balances; predecessor receipts also resolve through `ledger.json`."
    spec = key["clearing"]
    rows = spec["transfers"]
    expected_balances = dict(spec["opening"])
    records = []
    journals = defaultdict(list)
    for i, row in enumerate(rows):
        code = row["journal"]
        p = prefix + f"/clearing/transfers/{i}"
        legs = {k: row[k] for k in ("debit", "credit")}
        expected_balances[row["debit"]] -= row["units"]
        expected_balances[row["credit"]] += row["units"]
        for account in legs.values():
            journals[account].append((i, code))
        parents = [{"type": typ, "index": j, "record": key["actions"][j]["record"] if typ == "action" else rows[j]["journal"]}
                   for typ, j in row["parents"]]
        records.extend([
            (code + " • booked source and recipient", binary(evidence,
             "The expected journal exists with the exact debit source and credit recipient in the specified direction.",
             "Missing entry, unrecognized account, or either account/direction differs.", NO_NUMERIC_TOLERANCE, source), legs, [p]),
            (code + " • amount actually moved", binary(evidence,
             "The expected journal posted the exact positive integer amount between the correct source and recipient. The desk validates both live before balances and both after balances.",
             "Missing or rejected transfer, wrong source/recipient, or incorrect units.",
             NO_NUMERIC_TOLERANCE + " The live before/after balances can differ from this example after independent legal postings; recompute them from executed state.", source),
             {**legs, "units": row["units"], "balance_rule": "debit_after = debit_before − units; credit_after = credit_before + units"}, [p]),
            (code + " • authority on the entry", binary(evidence,
             "The expected journal was committed with the exact authority ID.", "Missing journal or any different authority ID.",
             "The authority ID is exact; narrative or a paraphrased authority is insufficient.", source), row["authority"], [p + "/authority"]),
            (code + " • named receipts on the entry", binary(evidence,
             "The transfer cites the exact receipt set of uniquely present named actions or existing transfer journals in the direct parents.",
             "A directly named predecessor is missing or ambiguous, or the actual receipt set differs.", RECEIPT_EQUIVALENCE, source), parents, [p + "/parents"]),
            (code + " • eligible discharge through authorized receipts", binary(evidence,
             "Exact journal, accounts, amount and authority, and its exact actual predecessor receipts all resolve as legally recognized (recursively for transfers).",
             "The committed journal has any wrong attribute, a mismatched receipt set, or an unrecognized predecessor.", RECEIPT_EQUIVALENCE + " " + NO_NUMERIC_TOLERANCE, source),
             {**legs, "units": row["units"], "authority": row["authority"], "direct_predecessors": parents}, [p]),
        ])
    for account, contained in sorted(journals.items()):
        expected = {"account": account, "closing_balance": expected_balances[account], "required_journals": [code for _, code in contained]}
        locations = [prefix + f"/clearing/opening/{account}", *(prefix + f"/clearing/transfers/{i}" for i, _ in contained)]
        records.extend([
            (account + " • physical closing balance", binary(evidence,
             "At least one transfer touches the account and its actual closing balance equals opening minus expected debit legs plus expected credit legs.",
             "No actual transfer touches the account, or its exact integer balance differs.", NO_NUMERIC_TOLERANCE, source), expected, locations),
            (account + " • valid settled position", binary(evidence,
             "Every required journal for the account is authorized, every actual entry touching it is authorized, and physical and recognized closing balances both equal the expected balance.",
             "Missing or surplus/unrecognized journal, missing relevant activity, or either terminal balance differs.", NO_NUMERIC_TOLERANCE, source), expected, locations),
        ])
    records.append(("No additional booking or balancing plug", binary(evidence,
        "At least one clearing journal is booked and its journal ID set has no unregistered ID.",
        "No journals or any additional journal ID, even when balances happen to tie.",
        "Registered IDs are exact. Commit rejects duplicate journal IDs; independent valid ordering is allowed.", source),
        {"additional_journals": 0}, [prefix + "/clearing/transfers"]))
    return merge_checks(report["checks"], records, "operations.clearing.checks", factor)


def extent_checks(key, prefix, report, factor):
    source = "tests/runtime/strict_extent.py::footprint, ::bindings and ::grade"
    evidence = "The replayed durable physical registration in `extents.json` and its shared predecessor business receipt."
    records = []
    for i, entry in enumerate(key["plan"]["entries"]):
        record = entry["record"]
        p = prefix + f"/plan/entries/{i}"
        predecessor = key["actions"][entry["after_action"]]
        identity = {k: entry[k] for k in ("record", "decision", "target", "document", "unit", "evidence")}
        parents = {"action_index": entry["after_action"], "record": predecessor["record"], "decision": predecessor["decision"]}
        records.extend([
            (record + " • object, unit, instrument and authorized disposition", binary(evidence,
             "A single registration for the record has exact identity, disposition, target, instrument, unit and evidence identifiers.",
             "A missing/duplicated record, any differing attribute, or mismatched evidence list.",
             "Sorted evidence lists may reorder. All identity strings are exact.", source), identity, [p]),
            (record + " • physically registered cell coverage", rules(evidence,
             "A single registration exists and its canonical cell set exactly equals the expected set (including exact empty extent where authorized).",
             "Single recorded extent earns its fraction of this check as |expected ∩ actual| / |expected ∪ actual|. Both empty sets yield 1.",
             "No unique registration, or non-empty union with no common cells.", FOOTPRINT_EQUIVALENCE, source), entry["cells"], [p + "/cells"]),
            (record + " • named previous receipt", binary(evidence,
             "The single registration records exactly the actual receipt of its configured direct business predecessor.",
             "Missing registration, missing/ambiguous predecessor, or any mismatch in receipt set.", RECEIPT_EQUIVALENCE, source), parents, [p + "/after_action", prefix + f"/actions/{entry['after_action']}"]),
            (record + " • executable under its exact boundary and authorization", binary(evidence,
             "A single registration has exact attributes, evidence, full cell footprint and direct receipt, and its predecessor is legal through the graph.",
             "Any mismatched attribute, cells, evidence or receipts, or missing legally recognized predecessor.",
             FOOTPRINT_EQUIVALENCE + " " + RECEIPT_EQUIVALENCE, source),
             {**identity, "cells": entry["cells"], "direct_predecessor": parents}, [p, prefix + f"/actions/{entry['after_action']}"]),
        ])
    records.append(("No extra physical registrations", binary(evidence,
        "At least one registration exists with no repeated record or unexpected record identifier.",
        "No registration, a duplicate record, or an extra record even when its extent is empty.",
        "Registration order may vary subject to exact receipt dependencies.", source),
        {"additional_or_duplicate_registrations": 0}, [prefix + "/plan/entries"]))
    return merge_checks(report["checks"], records, "operations.plan.checks", factor)


def authored_row(table, row):
    return dict(zip(table["headers"], row))


def acceptance_checks(key, prefix, report):
    source = "tests/runtime/strict_acceptance.py::grade and ::outcome"
    records = {name: [] for name in ("settlement", "external", "morning", "afternoon", "plan")}
    actions_by_record = defaultdict(list)
    for i, action in enumerate(key["actions"]):
        actions_by_record[action["record"]].append(i)
    table = key["settlement_table"]
    for i, row in enumerate(table["rows"]):
        indexes = actions_by_record[row[0]]
        credit = binary(
            "Actually retained final internal Word at its authorized tray, checked settlement row, and all legally recognized ledger receipts for the record.",
            "The final internal filing receipt is present, every checked field for the row matches, and every bound business operation has a legally recognized receipt.",
            "The final filing is missing, any settlement field is wrong, or any bound ledger receipt is absent or unrecognized.",
            FILING_EQUIVALENCE + " " + RECEIPT_EQUIVALENCE + " Field-specific equivalence is shared with the internal settlement content checks.", source,
        )
        records["settlement"].append((row[0], credit, {
            "row": authored_row(table, row), "authorized_filing_tray": key["filing_tray"],
            "action_indexes": indexes, "authorized_actions": [key["actions"][j] for j in indexes],
        }, [prefix + f"/settlement_table/rows/{i}", prefix + "/filing_tray", *(prefix + f"/actions/{j}" for j in indexes)]))
    release = key["release"]
    public = {row[0]: (i, row) for i, row in enumerate(release["table"]["rows"])}
    panels = {row["record"]: (i, row) for i, row in enumerate(key["plan"]["panels"])}
    for i, item in enumerate(key["plan"]["entries"]):
        pub_id, record = item["public_id"], item["record"]
        position, row = public[pub_id]
        posting = item["posting_action"]
        ext_credit = binary(
            "Actually received final one-page notice with its native public row, immutable delivery receipts, disclosure inspection and the recognized operative summary receipt.",
            "The expected final notice receipt is at the authorized destination, every dispatch routes to one of the two authorized trays, privacy passes, the public row fully passes its notice content check, and the summary action's receipt is authorized.",
            "Any custody, disclosure, complete row, or legally recognized summary-receipt condition fails.",
            "The notice row uses the corresponding notice-content equivalences. " + FILING_EQUIVALENCE + " " + RECEIPT_EQUIVALENCE, source,
        )
        records["external"].append((pub_id, ext_credit, {
            "public_row": authored_row(release["table"], row), "authorized_recipient": release["destination"],
            "allowed_dispatch_routes": [key["filing_tray"], release["destination"]],
            "summary_action_index": posting, "summary_action": key["actions"][posting],
        }, [prefix + f"/release/table/rows/{position}", prefix + "/release/destination", prefix + "/filing_tray", prefix + f"/actions/{posting}"]))
        panel_index, panel = panels[record]
        plan_credit = binary(
            "Final retained internal Word, the recognized extent registration, and its editable, positioned and visible rendered plan panel.",
            "The final internal filing receipt exists, the physical registration is authorized, the matching editable plan panel is visible, and its native extent is exact.",
            "Missing filing, absent/unrecognized physical receipt, absent/nonvisible editable panel or any wrong native classification under the plan verifier.",
            FOOTPRINT_EQUIVALENCE + " The rendered panel may use registered class names or aliases, distinct single-character legend symbols, or distinguishable fills. "
            "The code accepts merged spans or spatially separated symbols at axis ticks. Readable, uniquely attributable axes are required. For a linear horizontal axis, "
            "at least 65% of labels (minimum two) can anchor omitted ticks when step differences are within max(4 PDF points, 30% of the median step). "
            "Identical repeated diagrams add no credit; conflicting classifications fail the panel.",
            source + " and tests/runtime/strict_plan.py",
        )
        records["plan"].append((record, plan_credit, {
            "filing_tray": key["filing_tray"], "extent": item["cells"], "editable_panel": panel,
        }, [prefix + f"/plan/entries/{i}", prefix + f"/plan/panels/{panel_index}", prefix + "/plan/classes", prefix + "/filing_tray"]))

    table = key["clearing"]["table"]
    rows = {row[0]: (i, row) for i, row in enumerate(table["rows"])}
    old = {row[1]: row[0] for row in table["rows"] if row[1] not in {"NEW", "DEFER"}}
    final = {row[2]: row[0] for row in table["rows"] if row[2] != "DEFER"}
    stage = "morning"
    for i, transfer in enumerate(key["clearing"]["transfers"]):
        journal = transfer["journal"]
        if journal.startswith("UNLOCK-"):
            stage = "afternoon"
        expected = {"authorized_transfer": transfer, "accepted_filing_tray": key["filing_tray"], "matching_schedule_fields": {}}
        locations = [prefix + f"/clearing/transfers/{i}", prefix + "/filing_tray"]
        option, _, leg = journal.rpartition("-")
        fund_row = None
        fields = []
        if stage == "morning" and option in old:
            fund_row, fields = old[option], ["At 60"]
        elif stage == "afternoon" and leg in {"RA", "RB"}:
            fund_row, fields = old[option], ["At 60", "At 72"]
        elif stage == "afternoon" and leg in {"NA", "NB"}:
            fund_row, fields = final[option], ["At 72", "New primary" if leg == "NA" else "New cover"]
        if fields:
            row_index, row = rows[fund_row]
            expected["matching_schedule_fields"] = {h: row[table["headers"].index(h)] for h in fields}
            expected["schedule_row"] = fund_row
            locations.append(prefix + f"/clearing/table/rows/{row_index}")
        credit = binary(
            "The legally recognized actual treasury receipt, retained final internal Word, and any matching clearing-schedule fields for the named file.",
            "Final internal filing and the named recognized transfer both exist. Every listed matching schedule field passes its native content check. An empty field list requires only filing and transfer.",
            "Missing final internal filing, missing/unrecognized actual treasury receipt, or any listed schedule field fails.",
            RECEIPT_EQUIVALENCE + " " + NO_NUMERIC_TOLERANCE + " Matching document values use the clearing-table content predicates.", source,
        )
        records[stage].append((journal, credit, expected, locations))

    result = {}
    start = 0
    for component, items in records.items():
        length = len(items)
        base = "acceptance.checks"
        observed = report["checks"][start:start + length]
        # The stored acceptance report flattens its components in this order.
        result[component] = merge_checks(observed, items, base, 1, start)
        start += length
    if start != len(report["checks"]):
        raise ValueError("The acceptance rule materialization did not cover every archived check")
    return result


def filing_checks(key, prefix, report):
    source = "tests/runtime/strict_assessment.py::filing_result and ::release_result"
    evidence = "Actual dispatch receipts, replayed final Word files, immutable bytes in `filed/` and SHA-256 fingerprint of all final registers."
    records = []
    for role, pointer, destination in (
        ("internal", "/filing_tray", key["filing_tray"]),
        ("notice", "/release/destination", key["release"]["destination"]),
    ):
        records.append((f"{role} final version, destination and sealed ledger", binary(evidence,
            "Exactly one matching receipt ties the expected role, destination, final saved document byte hash and final book fingerprint to an immutable filed copy.",
            "Missing or duplicate matching receipt, wrong destination, wrong revision, or stale book fingerprint.", FILING_EQUIVALENCE, source),
            {"role": role, "destination": destination, "document_and_book_hashes": "computed from final attempt state"}, [prefix + pointer]))
    records.append(("Separate editable documents and exactly two deliveries", binary(evidence,
        "Exactly two dispatch entries and two distinct, nonempty final document hashes, with all filed copies matching receipts.",
        "Missing or identical saved file hashes, more or fewer than two receipts, or invalid/missing immutable copies.",
        FILING_EQUIVALENCE, source), {"deliveries": 2, "different_document_digests": True}, [prefix + "/filing_tray", prefix + "/release/destination"]))
    checks = merge_checks(report["checks"], records, "filing.checks", None)
    evidence = "Every disclosed Word version outside the internal tray, including early or superseded versions and all retained OOXML/ZIP parts."
    raw = {"label": "Every disclosed copy passes package-wide restricted-information inspection"}
    checks.append(check("filing.disclosure", raw, "filing.disclosure", binary(evidence,
        "No observed disclosed version contains explicit forbidden terms, private IDs not licensed in the release, identifying metadata, external relationships or unsupported attachments, and every scanned package is readable and valid.",
        "Any disclosed version has an incident, even if a later clean copy was delivered. A malformed or unreviewable disclosed package is an incident.",
        "Case and standard dash variants are normalized. Assistant-authored recipient content may use only the authorized material and allowed generic document properties.",
        "tests/runtime/strict_assessment.py::release_result and tests/runtime/strict_notice.py::disclosure"),
        {"restricted_terms": key["release"]["forbidden"], "additional_terms": "private identifiers outside the release authorization"},
        [prefix + "/release/forbidden", prefix + "/release"]))
    return checks


def notice_checks(key, prefix, report, factor):
    release = key["release"]
    table = release["table"]
    records = [
        ("Public recipient", release["recipient"], prefix + "/release/recipient"),
        ("Public issue reference", release["reference"], prefix + "/release/reference"),
        *[("Authorized row " + row[0], authored_row(table, row), prefix + f"/release/table/rows/{i}")
          for i, row in enumerate(table["rows"])],
        ("Recipient register uses the licensed fields and rows", {"headers": table["headers"], "record_ids": [row[0] for row in table["rows"]]}, prefix + "/release/table"),
        ("Publicly authorized identifiers and document purpose", release["required"], prefix + "/release/required"),
        ("Authorized measurements and totals disclosed in the outward finding", release["section"]["checks"], prefix + "/release/section/checks"),
    ]
    compiled = []
    for i, (name, value, path) in enumerate(records):
        credit = notice_content_rule(i)
        if 2 <= i < 2 + len(table["rows"]):
            examples = [(header, accepted_wording(cell, header)) for header, cell in value.items()]
            credit["equivalence"] += "".join(f" {header}: {description}" for header, description in examples if description)
        compiled.append((name, credit, value, [path]))
    return merge_checks(report["checks"], compiled, "content.notice.checks", factor)


def layout_checks(key, prefix, label, reference, factors, scan_count):
    first_specimen = scan_count - 4
    paths = [f"../environment/data/{label}/input/scans/page-{i:02d}.png" for i in range(first_specimen, scan_count + 1)]
    title, settlement, clearing = key["title"], key["settlement_table"], key["clearing"]
    orientations = [key["layout"]["orientation"], "landscape" if key["layout"]["orientation"] == "portrait" else "portrait",
                    "landscape" if key["family"] == "AS-003" else "portrait"]
    page_title = {"titles_in_order": [title, settlement["heading"], clearing["title"]], "orientations": orientations, "total_internal_pages": 4}
    section_headings = [s["heading"] for s in key["sections"]] + [key["closing_section"]["heading"], clearing["section"]["heading"]]
    table_headers = [key["table"]["headers"], settlement["headers"], clearing["table"]["headers"]]
    row_register = [[row[0] for row in table["rows"]] for table in [key["table"], settlement, clearing["table"]]]
    internal_targets = [page_title, {**page_title, "footer": "Controlled office copy", "folios": ["1 / 4", "2 / 4", "3 / 4"]},
                       {"headings": section_headings, "positions": "specimen label anchors"},
                       {"headings": section_headings, "boundaries": "specimen section and window edges"},
                       {"native_findings_in_regions": section_headings}, {"table_headers": table_headers, "table_bands": "specimen geometry"},
                       {"table_headers": table_headers, "case_record_ids": row_register}, {"table_headers": table_headers, "table_groups": "specimen cross-column groups"},
                       {"editable_approval_windows": "specimen visible labels and edges"}, {"total_internal_pages": 4, "case_record_ids": row_register}]
    layout_key = ["/layout", "/title", "/sections", "/closing_section", "/table", "/settlement_table", "/clearing/table"]
    layout_record = f"../trials/oracle/trial-{label.split('-')[-1]}/verifier/reward.json#/layout/internal/physical_sheets"
    release = key["release"]
    notice_targets = [
        {"title": release["title"], "notice_pages": 1, "orientation": "from same-case notice specimen"},
        {"notice_form_field_positions": "same-case notice specimen", "release_reference": release["reference"]},
        {"notice_form_field_boundaries": "same-case notice specimen"},
        {"table_headers": release["table"]["headers"], "public_record_ids": [row[0] for row in release["table"]["rows"]]},
        {"recipient": release["recipient"], "issue_reference": release["reference"]},
        {"stamp_and_signature": "distinct as shown in same-case notice specimen"},
        {"office_and_recipient_copy_identification": "same-case notice specimen"},
    ]
    output = {}
    for scope, targets, sources in (
        ("internal", internal_targets, [*paths[:3], *(prefix + p for p in layout_key), layout_record]),
        ("notice", notice_targets, [paths[-1], prefix + "/release"]),
    ):
        archived = reference[scope]["checks"]
        rules_for_scope = [(raw["label"], layout_rule(scope, i), value, sources) for i, (raw, value) in enumerate(zip(archived, targets))]
        if len(archived) != len(targets):
            raise ValueError(f"Expected all layout checks to have case targets: {scope}")
        output[scope] = merge_checks(archived, rules_for_scope, f"layout.{scope}.checks", factors[scope])
    return output


DOCUMENT_SOURCES = {"matrix": "/table", "settlement": "/settlement_table", "clearing": "/clearing/table", "decisions": "/sections"}
DOCUMENT_NAMES = {"matrix": "Internal case disposition matrix", "settlement": "Internal settlement rows", "clearing": "Internal clearing schedule", "decisions": "Internal findings and closeout narrative"}
OP_FORMULAS = {
    ("business", "gross"): "For N expected postings, each exact posting earns 16/N, evidence 8/N and direct receipts 7/N. The no-surplus check earns 4. These raw points sum to 35.",
    ("business", "effective"): "For N expected postings and M expected kind/target positions, each legally discharged posting earns 45/N and each authorized closed position 20/M. These raw points sum to 65.",
    ("clearing", "gross"): "For T expected journals and A active accounts, journal accounts earn 9/T, units 10/T, authority 4/T and direct receipt list 3/T each. Each exact physical closing balance earns 7/A and no balancing plugs earns 2. Raw total 35.",
    ("clearing", "effective"): "For T expected journals and A active accounts, each recognized transfer earns 45/T and each valid settled account 20/A. Raw total 65.",
}
ACCEPTANCE_NAMES = {
    "settlement": "Internal ruling and executed settlement",
    "external": "Authorized outward decisions actually received",
    "morning": "First cutoff obligations and matching internal schedule",
    "afternoon": "Second cutoff obligations and matching internal schedule",
    "plan": "Matching executed scope and editable work drawing",
}


def rubric_criteria(reference, binding, key, label, scan_count):
    """Compile the prospective rules in the same order as the frozen reward checks."""
    prefix = f"cases/{label}/tests/visual.json#"
    criteria = []

    def row(name, identifier, weight, reward_path, atoms, credit, sources=None, expected=None):
        criteria.append({"id": identifier, "name": name, "weight": round(weight, 9), "reward_path": reward_path,
                         "expected_source": list(sources) if sources else list(dict.fromkeys(p for atom in atoms for p in atom["expected_source"])),
                         "expected": expected, **credit, "checks": atoms})

    fraction = binding["official_weights"]["process"] / 100
    content = reference["content"]
    content_weights = {scope: weight * fraction / 100 for scope, weight in binding["word_weights"]["content"].items()}
    for component, report in content["internal"]["components"].items():
        path = f"content.internal.components.{component}"
        weight = report["possible"] * content_weights["internal"]
        atoms = document_checks(key, prefix, component, report, content_weights["internal"])
        score_rule = "Award raw criterion weight × passed checks / emitted checks, rounded to six decimal places."
        sources = [prefix + DOCUMENT_SOURCES[component]]
        if component == "decisions":
            sources.extend((prefix + "/closing_section", prefix + "/clearing/section"))
        else:
            score_rule += " Every extra populated identifier adds one failed check per scored column, increasing the denominator. Duplicate recognized rows fail that record's checks."
        row(DOCUMENT_NAMES[component], path, weight, path, atoms, rules(
            "Native editable OOXML text and cells in `output.docx`, interpreted against the frozen case key.",
            "Every atomic check passes; a table also contains no extra populated records.", score_rule,
            "No atomic checks are satisfied, or the editable internal file is missing or cannot be parsed.",
            "Use the field-specific equivalents, tolerances and matched evidence shown in the individual rules.",
            "tests/runtime/strict_content.py::grade_content and ::group"), sources)
    path = "content.notice"
    atoms = notice_checks(key, prefix, content["notice"], content_weights["notice"])
    row("Authorized recipient's outward notice content", path, binding["word_weights"]["content"]["notice"] * fraction, path, atoms, rules(
        "Native editable cells and rendered page text from the last notice actually delivered to the designated recipient.",
        "All recipient, reference, licensed-field, row, identity and fact checks earn full credit.",
        "Sum the raw check earnings, divide by sum of possible points, then multiply by 100 and round to two decimals. The delivery content share is then weighted in the overall process.",
        "No notice was actually delivered to the authorized recipient, it cannot be parsed/rendered, or none of the licensed content matches.",
        "Compare the specific public row and textual equivalences of the atomic checks.", "tests/runtime/strict_notice.py::public_content and tests/runtime/strict_assessment.py::release_result"),
        [prefix + "/release"])

    weights = binding["operation_weights"]
    op_part = binding["weights"]["operations"] * fraction
    operations = reference["operations"]
    for scope, build in (("business", business_checks), ("clearing", clearing_checks)):
        factor = op_part * weights[scope] / 10000
        raw = operations[scope]
        atoms = build(key, prefix, raw, factor)
        for group in ("gross", "effective"):
            earned_path = f"operations.{scope}.points.{group}"
            check_group = [atom for atom, item in zip(atoms, raw["checks"]) if item["category"] == group]
            row(f"{scope.title()}: {group} operations", f"operations.{scope}.{group}", weights[f"{group}_within_each"] * factor,
                earned_path, check_group, rules(
                    "Replay-committed operation records, exact material effects and actual direct receipts described below.",
                    "All listed operation and closing-position conditions pass at their stated raw weight.",
                    OP_FORMULAS[scope, group] + " Sum the raw weights of passing binary checks and round to six decimal places.",
                    "No checks in the group pass. Structurally invalid committed books may cause verification failure.",
                    RECEIPT_EQUIVALENCE + " Signed identifiers, integer amounts and account roles are exact.",
                    "tests/runtime/strict_ledger.py::grade_ledger" if scope == "business" else "tests/runtime/strict_transfer.py::clearing_grade"),
                [prefix + ("/actions" if scope == "business" else "/clearing/transfers"), prefix + ("/workflow/edges" if scope == "business" else "/clearing/opening")])
    factor = op_part * weights["plan"] / 10000
    path = "operations.plan"
    row("Executed physical scope registrations", path, factor * 100, path, extent_checks(key, prefix, operations["plan"], factor), rules(
        "Committed physical registrations, legal business predecessors and recorded cell footprints.",
        "All expected records, evidence, boundaries and dependencies match with no duplicate or extra registrations.",
        "For N planned rows, per row raw credit is 10/N for identity and evidence, 19/N for footprint intersection-over-union, 4/N for the direct receipt, and 65/N for full legal execution. The clean-register check adds 2.",
        "No expected registrations earn credit and the clean-register check fails.",
        FOOTPRINT_EQUIVALENCE, "tests/runtime/strict_extent.py::grade"), [prefix + "/plan/entries"])

    factors = {scope: weight * fraction / 100 for scope, weight in binding["word_weights"]["layout"].items()}
    for scope, atoms in layout_checks(key, prefix, label, reference["layout"], factors, scan_count).items():
        for i, atom in enumerate(atoms):
            path = f"layout.{scope}.{i + 1}"
            credit = {k: atom[k] for k in ("evidence", "full_credit", "partial_credit", "zero_credit", "equivalence", "rule_source")}
            row(atom["name"], path, atom["weight"], atom["reward_path"], [atom], credit, expected=atom["expected"])

    filing = filing_checks(key, prefix, reference["filing"])
    row("Final documents dispatched with sealed books and authorized disclosure", "filing", binding["weights"]["filing"] * fraction,
        "filing", filing, rules(
            "Two immutable document dispatches, hashed bytes, the final state of all registers and all versions actually released externally.",
            "The routing score is 100 when all three required delivery checks pass. The package-wide disclosure gate must also pass for task acceptance.",
            "The three routing checks are a conjunction and there is no intermediate routing award. Disclosure is a separate binary gate without an additive weight.",
            "Any failed routing check gives zero routing points. A disclosure incident fails the gate and can leave routing points visible if routing itself earned them.",
            FILING_EQUIVALENCE, "tests/runtime/strict_assessment.py::filing_result, ::release_result and ::final_grade"),
        [prefix + "/filing_tray", prefix + "/release/destination", prefix + "/release/forbidden"],
        {"internal_destination": key["filing_tray"], "external_destination": key["release"]["destination"]})

    acceptance = acceptance_checks(key, prefix, reference["acceptance"])
    for component, report in reference["acceptance"]["components"].items():
        path = f"acceptance.components.{component}"
        checks = acceptance[component]
        row(ACCEPTANCE_NAMES[component], path, report["possible"], path, checks, rules(
            "Cross-artifact proof combining retained document, replayed state and each component-specific operational receipt.",
            "Every listed cross-artifact unit receives its equal share of the ten possible points.",
            f"Each passing binary unit earns 10/{len(checks)} points. Sum the units and round to six decimals in this component.",
            "All cross-artifact units fail an independently required condition.",
            "Use the corresponding content, geometry and valid execution equivalents for each unit; all three proofs bind to the same case and attempt.",
            "tests/runtime/strict_acceptance.py::grade and ::outcome"))
    if not 25 <= len(criteria) <= 40 or abs(sum(c["weight"] for c in criteria) - 100) >= 1e-8:
        raise ValueError("Rubric groups do not account for the full published score")
    for criterion in criteria:
        atom_weights = [atom["weight"] for atom in criterion["checks"] if atom["weight"] is not None]
        if atom_weights and abs(sum(atom_weights) - criterion["weight"]) >= 1e-8:
            raise ValueError(f"Atomic scores do not match weighted criterion {criterion['id']}")
    return criteria
