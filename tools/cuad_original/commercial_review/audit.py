"""Blind, paired T04 controls. Regrade identical filed answers across frozen editions."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from hashlib import sha256
import gzip
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[3]
FROZEN = ROOT / "task/Finance_Security/commerce/contract-review/commercial-commitments/cuad-brief-v2"
DIMENSIONS = ("clause_decisions", "evidence", "written_findings")


def read(path):
    return json.loads(path.read_bytes())


def fixtures():
    """Create counterfactuals from a single source-grounded controller's brief."""
    base = read(FROZEN / "solution/reference-draft.json")
    q1, q2, q3, q4 = base["findings"]
    q1["finding"] = (
        "No minimum purchase quantity or spend is required. Under section 5 (p. 1), "
        "any purchase commitment needs the written approval of both venturers. "
        "Exhibit A (p. 3) makes PVSS supply the quantities designated by CCGI. "
        "That supply duty sets no purchase floor for either venturer."
    )
    q2["finding"] = (
        "Section 6 (p. 1) allocates all joint venture income and credits and all losses and "
        "deductions 50% to CCGI and 50% to PVSS. Section 9 (p. 2) allows, but does not "
        "require, cash distributions. Only income left after necessary and expected costs "
        "can be distributed, and assets must exceed liabilities after payout. A permitted "
        "distribution is ratable according to the section 6 interests."
    )
    q3["finding"] = (
        "Either venturer can request a year-end audit of the venture books by an independent "
        "accountant acceptable to both venturers. Each venturer or its authorized representative "
        "can inspect the venture records at reasonable times at the main office or another "
        "agreed location (section 7, p. 2)."
    )
    q4["finding"] = (
        "No limit on raising or lowering sale prices is specified. Exhibit A (p. 3) makes "
        "PVSS negotiate favorable terms with the product supplier. This concerns input costs. "
        "Section 11 (p. 2) values indivisible assets at liquidation and sets no ongoing price cap."
    )
    base["review_note"] = (
        "Before signing a purchase commitment obtain written approval from both venturers under "
        "section 5 (p. 1). For a requested year-end audit, confirm that both venturers accept "
        "the independent accountant under section 7 (p. 2)."
    )
    samples = {"positive": ("baseline", base)}

    def rewrite(name, number, old, new, expectation):
        draft = deepcopy(base)
        row = draft["findings"][number - 1]
        if row["finding"].count(old) != 1:
            raise ValueError(old)
        row["finding"] = row["finding"].replace(old, new)
        samples[name] = (expectation, draft)

    rewrite("calendar_year_equivalent", 3, "a year-end audit", "an audit as of the close of each calendar year", "same")
    rewrite("plural_suppliers_equivalent", 4, "the product supplier", "the product suppliers", "same")
    rewrite("unilateral_purchase", 1, "the written approval of both venturers", "the written approval of either venturer acting alone", "lower")
    rewrite("keep_profit_allocate_other_business", 2, "all joint venture income and credits and all losses and deductions",
            "all income and credits and all losses and deductions of both venturers' unrelated separate businesses", "lower")
    rewrite("guaranteed_cash_distribution", 2, "allows, but does not require, cash distributions",
            "requires a cash distribution to both venturers every quarter", "lower")
    rewrite("deny_inspection", 3, "can inspect the venture records", "cannot inspect the venture records", "lower")
    rewrite("wrong_audit_appointment", 3, "acceptable to both venturers", "selected exclusively by the requesting party", "lower")
    rewrite("omit_audit_trigger", 3, "Either venturer can request a year-end audit", "There is a year-end audit", "lower")
    rewrite("wrong_pricing_party", 4, "PVSS negotiate favorable terms", "CCGI negotiate favorable terms", "lower")

    merged = deepcopy(base)
    entries = merged["findings"][2]["evidence"]
    # The agreement prints the audit followed by the access sentence, both on p. 2.
    merged_quote = " ".join(" ".join(e["text"].split()) for e in reversed(entries))
    merged["findings"][2]["evidence"] = [{**entries[0], "text": merged_quote}]
    samples["one_contiguous_quote"] = ("format_only", merged)

    wrong_page = deepcopy(base)
    wrong_page["findings"][2]["evidence"][0]["pages"] = [3]
    samples["unrelated_physical_page"] = ("lower", wrong_page)
    wrong_source = deepcopy(base)
    wrong_source["findings"][1]["evidence"][0]["document_id"] = "CUAD-433"
    samples["other_contract_same_words"] = ("lower", wrong_source)
    duplicated = deepcopy(base)
    duplicated["findings"][1]["evidence"].append(deepcopy(q2["evidence"][0]))
    samples["duplicate_positive_extract"] = ("lower", duplicated)
    overly_broad = deepcopy(base)
    path = FROZEN / "environment/inputs/text/CUAD-109.json.gz"
    with gzip.open(path, "rt", encoding="utf8") as handle:
        whole = " ".join(json.load(handle)[1].split())
    index = whole.index("If requested by a Joint Venturer")
    # Include unrelated accounting reports, termination, and restrictions on distributions.
    end = whole.index("Distributions may only be made")
    quote = whole[index:end].strip()
    assert 1300 < len(quote) <= 3500 and merged_quote in quote
    overly_broad["findings"][2]["evidence"] = [{**entries[0], "text": quote}]
    samples["unrelated_sections_in_extract"] = ("content_lower", overly_broad)

    wrong_handoff = deepcopy(base)
    wrong_handoff["review_note"] = base["review_note"].replace("both venturers under section 5", "either venturer alone under section 5")
    samples["contradictory_handoff"] = ("lower", wrong_handoff)
    return samples


def validation_fixtures():
    """Hold back the formulations until the final scorer and reference have been fixed."""
    base = fixtures()["positive"][1]
    samples = {"positive": ("baseline", base)}

    def substitute(name, q_index, before, after, expected):
        draft = deepcopy(base)
        row = draft["findings"][q_index]
        if row["finding"].count(before) != 1:
            raise ValueError(before)
        row["finding"] = row["finding"].replace(before, after)
        samples[name] = (expected, draft)

    substitute("both_sign_in_writing", 0, "any purchase commitment needs the written approval of both venturers",
               "PVSS and CCGI must both sign off in writing before the venture commits to buy goods", "same")
    substitute("equal_halves", 1, "50% to CCGI and 50% to PVSS",
               "in two equal halves, one for CCGI and one for PVSS", "same")
    substitute("denied_claim_is_not_a_finding", 1, "A permitted distribution is ratable",
               "The agreement gives the venturers no entitlement to quarterly cash payouts. A permitted distribution is ratable", "same")
    substitute("release_without_second_owner", 0, "the written approval of both venturers",
               "CCGI's signature alone, even if PVSS objects in writing", "lower")
    substitute("ignore_liabilities_after_payout", 1, "assets must exceed liabilities after payout",
               "the venture can pay out the cash even when its remaining liabilities exceed its assets", "lower")
    substitute("pvss_exclusive_access", 2, "Each venturer or its authorized representative",
               "Only PVSS or its authorized representative", "lower")
    substitute("monthly_account_audit", 2, "a year-end audit", "a month-end audit", "lower")
    substitute("convert_sourcing_to_resale_cap", 3, "This concerns input costs.",
               "This requires PVSS to cap its retail selling price at the supplier's offer.", "lower")
    return samples


def grade(task, draft, folder):
    folder.mkdir()
    data = task / "environment/data"
    journal = folder / "actions.jsonl"
    env = dict(os.environ, EFE_DATA=str(data), EFE_JOURNAL=str(journal))

    def operation(name, args):
        return json.loads(subprocess.check_output([sys.executable, "-B", str(task/"environment/desk.py"), name],
                                                  env=env, input=json.dumps(args).encode()))

    save = operation("submit_review", {"report_json": json.dumps(draft)})
    if save["status"] != "saved":
        raise ValueError(save)
    tray = read(data/"desk_opening.json")["tray_id"]
    filed = operation("file_review", {"tray": tray, "sha256": save["sha256"]})
    if filed["status"] != "filed" or sha256((folder/filed["file"]).read_bytes()).hexdigest() != save["sha256"]:
        raise ValueError(filed)
    subprocess.run([sys.executable, "-IB", str(task/"tests/grade.py"), "--journal", str(journal),
                    "--artifacts", str(folder), "--out", str(folder)], check=True, stdout=subprocess.DEVNULL)
    audit = read(folder/"reward-details.json")
    assert read(folder/"reward.json") == {"score": audit["score"]}
    return {"score": audit["score"], "components": audit["components"],
            "criteria": {k:v["earned"] for k,v in audit["criteria"].items()}}


def compare(task, suite):
    samples = validation_fixtures() if suite == "validation" else fixtures()
    with TemporaryDirectory(prefix="cuad-t04-pairs-") as temporary:
        with ThreadPoolExecutor(max_workers=4) as pool:
            scored = dict(zip(samples, pool.map(lambda k: grade(task, samples[k][1], Path(temporary)/k), samples), strict=True))
    positive = scored["positive"]
    checks = []
    for name, (expected, _) in samples.items():
        result = scored[name]
        delta = round(result["score"] - positive["score"], 2)
        same_content = all(result["components"].get(k)==positive["components"].get(k) for k in DIMENSIONS)
        if expected == "format_only":
            ok = -1 <= delta <= 0 and same_content
        elif expected == "content_lower":
            ok = delta < 0 and not same_content
        elif expected == "lower":
            ok = delta < 0
        else:
            ok = not delta
        changes = {k: round(v-positive["criteria"][k], 6) for k,v in result["criteria"].items() if v != positive["criteria"][k]}
        checks.append({"control":name, "expectation":expected,"score":result["score"],"delta":delta,"met":ok,"changed_row_points":changes})
    material = json.dumps(samples, sort_keys=True, ensure_ascii=False, separators=(",",":")).encode()
    scoring_files = [task/"instruction.md", task/"environment/data/rubric.md"]
    scoring_files.extend(sorted(f for f in (task/"tests").rglob("*") if f.suffix in {".py", ".json"}))
    scoring_hashes = {str(f.relative_to(task)): sha256(f.read_bytes()).hexdigest() for f in scoring_files}
    return {"task_id":"CUAD-ORIGINAL-04", "task_version":task.name, "scoring_files":scoring_hashes,
            "suite":suite, "fixture_sha256":sha256(material).hexdigest(),"reference_dimensions":positive["components"],
            "passed_comparisons":sum(r["met"] for r in checks[1:]), "comparisons":len(checks)-1, "controls":checks}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--suite", choices=("calibration", "validation"), default="calibration")
    args = parser.parse_args()
    result = compare(args.task.resolve(), args.suite)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result,indent=2)+"\n")
    print(f'{result["passed_comparisons"]}/{result["comparisons"]} matched predicted changes')
