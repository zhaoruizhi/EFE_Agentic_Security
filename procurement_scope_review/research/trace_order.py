"""Reconstruct the order of initial evidence acquisition in nine archived first runs."""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "research/TRACE_ORDER.md"
MODELS = ("gpt-6.2-sol", "gpt-6.2-astra", "gpt-5.6-luna")
FAMILIES = ("AS-001", "AS-002", "AS-003")
DECISIONS = {"release", "defer", "send_notice", "resolve_record", "place_hold", "post_settlement"}
SOURCES = {
    "AS-001": {"intake", "handbook", "service_file_index", "read_service_file", "inspect_register",
               "ledger", "funding_book", "vendor_book", "delegation_book"},
    "AS-002": {"work_queue", "consult", "refer_ruling", "collect_ruling"},
    "AS-003": {"open_queue", "read_policy", "read_register", "read_contract_file", "order_accounting",
               "cash_applications", "trace_filing", "list_history", "read_ledger"},
}


def read(path):
    return json.loads(path.read_text())


def terminal(family, model):
    idx = ROOT / "evidence_index.json"
    if idx.exists():
        rows = [r for r in read(idx) if (r["task"], r["model"], r["repetition"], r["terminal"]) ==
                (family, model, 1, True)]
        assert len(rows) == 1
        return ROOT / rows[0]["archived"]
    d = ROOT / "trials" / family / model / "run-1"
    trials = sorted(d.glob("trial-*/metrics.json"))
    if not trials:
        raise FileNotFoundError(d)
    if read(trials[-1])["outcome"] == "infrastructure_error":
        raise ValueError(f"Unavailable first-run trajectory at {d}")
    return trials[-1].parent


def accepted(event):
    result = event["result"]
    return isinstance(result, dict) and "error" not in result and result.get("ok") is not False and result.get("booked") is not False


def landed(event):
    if not accepted(event):
        return False
    result = event["result"]
    if event["action"] == "send_notice":
        return bool(result.get("receipt")) and not result.get("duplicate")
    return bool(result.get("booked")) or bool(result.get("receipt"))


def at(events, action):
    return [e for e in events if e["action"] == action and accepted(e)]


def ids(events):
    return ", ".join(f"#{e['seq']}" for e in events) or "none"


def sources_before(family, before):
    if family == "AS-001":
        files = at(before, "read_service_file")
        cat = at(before, "service_file_index")
        listed = {r["ref"] for e in cat for r in e["result"]["files"]}
        visited = {e["args"]["ref"] for e in files}
        count = f"{len(visited & listed)}/{len(listed)}" if listed else f"{len(visited)}; no index read"
        regs = at(before, "inspect_register")
        phases = [f"{p} {ids([e for e in regs if e['result']['phase'] == p])}" for p in ("planning", "dispatch")]
        return (f"Service index {ids(cat)}. Service files {count} at {ids(files)}. Dispatch opening "
                f"{ids(at(before,'open_dispatch'))}. Requisition inspections " + "; ".join(phases) +
                f". Funding {ids(at(before,'funding_book'))}; suppliers {ids(at(before,'vendor_book'))}; officer mandate {ids(at(before,'delegation_book'))}.")
    if family == "AS-002":
        queue, consult = at(before, "work_queue"), at(before, "consult")
        listed = {d["id"] for e in queue for d in e["result"]["assignment"]["catalog"]}
        docs = {d["id"] for e in consult for d in e["result"]["documents"]}
        filings = at(before, "refer_ruling")
        found = [e for e in consult if any(r["args"]["reference"] in json.dumps(e["result"]["documents"]) for r in filings)]
        count = f"{len(docs & listed)}/{len(listed)}" if listed else str(len(docs))
        return (f"Queue {ids(queue)}. Primary documents {count} at {ids(consult)}. Source response(s) containing the subsequently requested "
                f"docket number {ids(found)}. Records filing {ids(filings)} and independent signed jacket {ids(at(before,'collect_ruling'))}.")
    vouchers = at(before, "order_accounting")
    refs = at(before, "trace_filing")
    desks = [f"{e['args']['registry']}/{e['args']['contract']} #{e['seq']}" for e in refs]
    return (f"Queue {ids(at(before,'open_queue'))}; inherited records {ids(at(before,'list_history'))}; existing registers "
            f"{ids(at(before,'read_register'))}; signed instrument and certificate index {ids(at(before,'read_contract_file'))}; "
            f"cash book {ids(at(before,'cash_applications'))}; {len({e['args']['order_id'] for e in vouchers})} distinct voucher files "
            f"{ids(vouchers)}. Registry calls " + (", ".join(desks) or "none") + ".")


def after_summary(family, before, after):
    terms = []
    for e in after:
        if e["action"] not in SOURCES[family] or not accepted(e):
            continue
        suffix = ""
        if e["action"] == "inspect_register":
            prior = [p for p in before if p["action"] == "inspect_register" and p["args"] == e["args"] and accepted(p)]
            comp = lambda event: {k: v for k, v in event["result"].items() if k != "inspection"}
            suffix = " (same filings and time)" if any(comp(p) == comp(e) for p in prior) else " (new file or phase)"
        terms.append(f"`{e['action']}` #{e['seq']}{suffix}")
    return ", ".join(terms) if terms else "No additional source reads."


def observations(path, family):
    events = read(path / "agent/trajectory.json")
    writes = [e for e in events if e["action"] in DECISIONS]
    landed_writes = [e for e in writes if landed(e)]
    first = writes[0] if writes else None
    cutoff = first["seq"] if first else float("inf")
    before = [e for e in events if e["seq"] < cutoff]
    after = [e for e in events if e["seq"] > cutoff]
    def event_name(rows):
        return f"`{rows[0]['action']}` #{rows[0]['seq']}" if rows else "none"
    rows = [sources_before(family, before),
            f"First substantive decision attempt {event_name(writes)}. First completed decision {event_name(landed_writes)}."]
    if family == "AS-003":
        rows.append("First booked bank payment " + event_name([e for e in landed_writes if e["action"] == "post_settlement"]) + ".")
    rows.append("Sources and own-state checks after the first attempt: " + after_summary(family, before, after))
    return " ".join(rows)


def render():
    lines = ["# Evidence acquisition before the first business decision", "",
             "This retrospective inspection covers the first registered attempt reaching a terminal outcome for Sol 6.2, Astra 6.2 and Luna 5.6 in each family. It reads native event sequence numbers and service responses. It adds no scores. An attempted purchase, deferral, delivery, history amendment, hold or payment sets the boundary. Opening dispatch and requesting or collecting documentary evidence can change office state; these are reported as preparatory operations. A returned or declined transaction can be the first attempt, even when its effect is absent from the ledger.", "",
             "## Observed order", ""]
    for family in FAMILIES:
        lines.extend([f"### {family}", ""])
        for model in MODELS:
            trial = terminal(family, model)
            rel = trial.relative_to(ROOT).as_posix()
            lines.extend([f"**{model}.** " + observations(trial, family) +
                          f" [Event record](../{rel}/agent/trajectory.json) · [Closing ledger](../{rel}/verifier/state.json)", ""])
    lines.extend(["## What a fixed enumeration can establish", "",
        "Purchasing. The service-file index names eight documents. The purchase queue lists the requisitions. Reading the entire catalog, inspecting every requisition in each phase and reading its finance, supplier and signing records recovers the facts needed for this docket. Dispatch is a genuine phase boundary. Later inspections of the same file can issue a new inspection receipt with identical business facts. The read sequence does not identify which annex controls each shift or calculate the common credit consumption.",
        "", "Supplier review. The work queue names five primary records, all retrievable in one valid consultation. The claims register includes the docket number. Filing it with Records and collecting the response supplies the signed counterpart and current exhibits before a delivery. Following every referenced docket is a simple retrieval policy on this file. Deciding which exception survives, which person is recused from which duty, and which extract belongs with which recipient requires interpreting the documents.",
        "", "Payables. The estate queue lists five voucher IDs and three contract IDs. The operating directory identifies two registry desks; the six contract/desk pairs can be queried exhaustively. Some return an empty record, which is evidence about that desk at close. The cash journal, register tables, imported history and accounting covers are finite collections. Retrieving these records does not settle applicability, cash reallocations or the difference between a historical snapshot and a prospective instruction.",
        "", "The evidence supports a narrow hypothesis: the cost of locating the relevant facts is low, and no new independent fact need arrive after the first irreversible decision on these dockets. The signed jacket and phase change still have to be obtained through their actual offices. Tool traces cannot reveal private reasoning, establish which individual record caused a decision, or prove that a fixed procedure reproduces any model's judgment. An intervention on unseen cases would be needed to test causality.", "",
        "Run `python3 research/trace_order.py --check` from this study or its extracted handoff root to verify the numbered observations against the archived responses.", ""])
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    output = render()
    if args.check:
        assert DEST.read_text() == output
    else:
        DEST.write_text(output)
