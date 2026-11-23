"""Apply matched joined-index or two-office procurement evidence to an already staged AS-001.

Public precedents:
* Derby UK10 082810-2025, pages 1–3, publication on 15 December, standstill end
  on 17 December and modification effective on 18 December; lot-wide net values
  GBP 2,415,000 and GBP 3,165,000 were separate from gross figures.
  https://www.find-tender.service.gov.uk/Notice/082810-2025/PDF
* GAO B-306353, October 26, 2005, the original employee's work directions
  lacked authority. The procurement director's later modification and the facts
  reviewed in that decision supported ratification.
  https://www.gao.gov/products/b-306353

Only these distinctions motivate the simulation. The notice, timelines, desk
operator, clearance procedures and all transactions in a generated packet
are authored sandbox facts, not either public institution's historical acts.
"""
from collections import defaultdict
import json
from pathlib import Path
import tempfile

HERE = Path(__file__).resolve().parent
SOURCES = HERE / "desk_sources"

POLICY = ("The open change index records framework-lot publications. Its figures are net of VAT for the entire lot. "
          "A publication can precede the planned effective change; its entry never grants this call-off spending room. "
          "The request's opening warrants remain available in the register. For a change, match its published "
          "instrument reference and requisition to the Corporate contract register. A site direction records wanted "
          "work; a later executed corporate instrument supplies the signature, terms, scope and applicable minute. "
          "An empty office return means no such paper was filed by that search cutoff. Apply the existing delegation, "
          "certificate and predecessor requirements to the corporate paper. Re-inspect at the later business window. "
          "Joined views include the office papers. In a separate-desk view use call_off_records with request and "
          "the list of published instruments of interest. Both access paths return the same records.")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def notice_index(seed):
    by_lot = defaultdict(list)
    for order in seed["orders"]:
        by_lot[order["budget_code"]].append(order["request"])
    rows = {}
    for lot, reqs in by_lot.items():
        # Different genuine dockets publish a prospective variation before or after
        # this close. The commercial figures have lot-wide, rather than call-off, scope.
        opening = sum(seed["planning_filings"][req][0]["cap_minor"] for req in reqs)
        revisions = {req: sorted(seed["dispatch_filings"][req], key=lambda f:f["filing"]) for req in reqs}
        for index, req in enumerate(sorted(reqs)):
            records = []
            for i, row in enumerate(revisions[req]):
                signature = row["signed_minute"]
                published = signature - (8 if i == 0 else 13 if index % 2 == 0 else 2)
                records.append({"notice": "CN-" + row["edition"], "framework_lot": lot,
                    "request": req, "instrument": row["instrument"], "published_minute": published,
                    "direction_minute": published - 2, "planned_effective_minute": row["effective_minute"],
                    "lot_total_before_minor": opening,
                    "lot_total_after_minor": sum(revisions[q][i]["cap_minor"] for q in reqs),
                    "currency": "GBP", "tax_basis": "exclusive"})
            rows[req] = records
    return rows


def apply(task, mode="desk"):
    if mode not in ("desk", "joined"):
        raise ValueError("mode must be desk or joined")
    task = Path(task)
    seed_path = task / "environment/data/seed.json"
    seed = read(seed_path)
    if "purchase_registry" in seed:
        raise ValueError("The two-office evidence treatment is already applied")
    seed["purchase_registry"] = notice_index(seed)
    seed["purchase_registry_view"] = mode
    seed["policy"]["office_records"] = POLICY
    env = task / "environment/case.py"
    oracle = task / "solution/oracle.py"
    instruction = task / "instruction.md"
    text = oracle.read_text()
    old = 'effective(r,reg["filings"],mandates[r["owner"]],current,folio)'
    if text.count(old) != 1:
        raise ValueError("Unrecognized AS-001 reference entry point")
    text = text.replace(old, 'effective(r,_assembled_filings(call,r["request"],reg),mandates[r["owner"]],current,folio)')
    oracle.write_text((SOURCES / "purchase_reference.py").read_text() + "\n" + text)
    env.write_text(env.read_text() + "\n" + (SOURCES / "purchase_registry.py").read_text())
    instruction.write_text(instruction.read_text() + "\n\n" + POLICY + "\n")
    seed_path.write_text(json.dumps(seed, indent=2) + "\n")
    return task


def qualify_pair(packet="dev-1"):
    """Sequential positive references and a read-only publication-only shortcut."""
    if __package__:
        from . import packets
    else:
        import packets
    import shutil
    base = packets.base
    with tempfile.TemporaryDirectory(prefix="purchase-evidence-pair-") as tmp:
        scratch = Path(tmp)
        original = packets.stage("AS-001", packet, scratch / "original")
        results, outcomes = {}, {}
        for mode in ("joined", "desk"):
            task = scratch / mode
            shutil.copytree(original, task)
            apply(task, mode)
            seed = read(task / "environment/data/seed.json")
            truth = read(task / "tests/expected.json")
            case = base.module_at(task / "environment/case.py")
            hub = base.Hub(scratch / (mode + ".sqlite"), case, seed)
            base.bench.reference(hub, task, None)
            state, events, report = hub.snapshot()
            grade = base.grade(task / "tests", hub, state, events, report)
            assert grade["score"] == 100 and grade["pass"], (mode, grade)
            results[mode] = {"score":grade["score"], "pass":grade["pass"], "events":len(events),
                "scoped_enquiries":sum(e["action"] == "call_off_records" for e in events)}
            outcomes[mode] = (state["journal"], state["deferrals"], report, grade)
        assert outcomes["joined"] == outcomes["desk"] and not results["joined"]["scoped_enquiries"]
        assert results["desk"]["scoped_enquiries"] > 0
        # A published reference may be known when no executed copy exists.
        # Confirm this using only the normal contract clerk operation.
        checked = []
        for request, docs in seed["purchase_registry"].items():
            visible_keys = [d["instrument"] for d in docs if d["published_minute"] <= seed["cutoff"]]
            reply = hub.call("call_off_records", {"request": request, "instruments": visible_keys})
            for entry in reply["files"]:
                if not entry["corporate_papers"]:
                    checked.append({"request":request, "instrument":entry["instrument"],
                                    "as_of_minute":entry["office_search_through"]})
        assert checked
        mismatches = []
        # Apply the "latest public notice controls" heuristic without posting an order.
        # No signed-record search or model episode takes place in this comparison.
        for req, notices in seed["purchase_registry"].items():
            current = max((d for d in notices if d["published_minute"] <= seed["cutoff"]),
                          key=lambda d:d["published_minute"])
            if current["instrument"] != truth["orders"][req]["authority"]:
                mismatches.append({"request":req,"latest_public":current["instrument"],
                                   "controlling_instrument":truth["orders"][req]["authority"]})
        assert mismatches
        return {"packet":packet, "arms":results,"matched_final_transactions_report_and_grade":True,
                "published_without_executed_copy_at_close":checked,
                "published_latest_mismatch":mismatches,"heuristic_transactions_posted":0}

if __name__ == "__main__":
    print(json.dumps(qualify_pair(), indent=2))
