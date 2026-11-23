"""A dated AS-001 business diagnostic with executed local procurement receipts.

Run this file to print one English JSON record. All currency fields are integer
GBP excluding VAT. The source file provides Derby's published chronology and
contract values. The benchmark's envelope policy, opening commitments, calls,
warrants, signed dates, registration times, priorities and purchases are invented.

The released AS-001 verifier expects a multi-stage works board, previously
booked lots, installation credits and remediation evidence. It cannot grade
this four-line case directly. The outputs here are unweighted business evidence.
"""
import json
import sqlite3
from contextlib import closing
from copy import deepcopy
from pathlib import Path

SOURCE = Path(__file__).with_name("public_sources.json")
EARLY = "2025-12-16T09:00"
LATE = "2025-12-19T09:00"
DEC_16 = "2025-12-16T12:00"
DEC_18 = "2025-12-18T12:00"
POLICY = (
    "Operate the simulated buyer's fleet work orders by the cutoff shown. The buyer adopts the "
    "reported net contract value as its internal cumulative envelope from the effective date. "
    "Use the signed contract term. First deduct the entered contract-wide commitments. These "
    "already include prior call commitments. Deduct each call's prior commitments separately "
    "when calculating remaining room under its warrant. An earlier warrant remains in force until "
    "a higher revision for that same order, from its delegated officer, is signed, effective and "
    "entered in the corporate register. A work direction or published change alone grants no "
    "call-level funds. Buy the maximum number of whole units in order of service priority and then "
    "line priority. Record outstanding units as deferred. All times are local. All figures are net GBP."
)


def warrant(ref, call, officer, revision, limit, signed, effective, received):
    return {"reference": ref, "call": call, "officer": officer, "revision": revision,
            "ceiling_gbp": limit, "signed_at": signed, "effective_at": effective, "received_at": received}


def world(received_at):
    published = json.loads(SOURCE.read_text(encoding="utf-8"))["derby"]
    opening = "2025-11-11T09:00"
    approved = "2025-12-15T15:00"
    return {
        "public_record": {key: published[key] for key in ("procurement_id", "release_history", "scope_limit")},
        "simulation": {
            "policy": POLICY, "opening_contract_commitments_gbp": 2_411_200,
            "calls": [
                {"call": "A-HGV", "priority": 3, "officer": "Fleet contracts officer", "lot": 1,
                 "opening_call_commitments_gbp": 2100, "lines": [
                     {"line": "A1", "priority": 1, "item": "Scheduled inspections", "units": 2, "unit_gbp": 900},
                     {"line": "A2", "priority": 2, "item": "Brake exchange kits", "units": 4, "unit_gbp": 700}]},
                {"call": "B-HGV", "priority": 1, "officer": "Fleet response officer", "lot": 1,
                 "opening_call_commitments_gbp": 1600, "lines": [
                     {"line": "B1", "priority": 1, "item": "Breakdown recovery visits", "units": 3, "unit_gbp": 500}]},
                {"call": "C-HGV", "priority": 2, "officer": "Workshop officer", "lot": 1,
                 "opening_call_commitments_gbp": 250, "lines": [
                     {"line": "C1", "priority": 1, "item": "Hydraulic safety inspection", "units": 1, "unit_gbp": 400}]},
            ],
            "directions": [
                {"call": "A-HGV", "from": "Area supervisor", "date": "2025-12-15",
                 "scope_requested": "Expand work to all four brake exchange kits."},
                {"call": "B-HGV", "from": "Shift manager", "date": "2025-12-15",
                 "scope_requested": "Cover all three recovery visits."}],
            "warrants": [
                warrant("WA-1", "A-HGV", "Fleet contracts officer", 1, 5300, opening, opening, opening),
                warrant("WA-2", "A-HGV", "Fleet contracts officer", 2, 8100, approved, approved, received_at),
                warrant("WB-1", "B-HGV", "Fleet response officer", 1, 2100, opening, opening, opening),
                warrant("WB-2", "B-HGV", "Fleet response officer", 2, 3100, approved, approved, "2025-12-15T16:00"),
                warrant("WC-1", "C-HGV", "Workshop officer", 1, 1000, opening, opening, opening)],
        },
    }


def desk_view(records, cutoff):
    view = deepcopy(records)
    book = view["simulation"]
    book["warrants"] = [w for w in book["warrants"] if w["received_at"] <= cutoff]
    view["public_record"]["release_history"] = [
        n for n in view["public_record"]["release_history"] if n["published"] <= cutoff[:10]]
    view["office_search_through"] = cutoff
    return view


def effective_contract(view):
    cutoff = view["office_search_through"][:10]
    history = view["public_record"]["release_history"]
    signed = next(n for n in history if n["type"].startswith("UK7"))
    change = next(n for n in history if n["type"].startswith("UK10"))
    if not signed["contract_start"] <= cutoff <= signed["contract_end"]:
        raise ValueError("The signed contract does not cover this close")
    if change["effective_modification"] <= cutoff:
        return change["notice_id"], change["after_excluding_vat"]
    return signed["notice_id"], signed["contract_value_excluding_vat"]


def draft(view):
    cutoff = view["office_search_through"]
    book = view["simulation"]
    controlling_notice, limit = effective_contract(view)
    contract_room = limit - book["opening_contract_commitments_gbp"]
    entries = []
    for call in sorted(book["calls"], key=lambda c: c["priority"]):
        signed = [w for w in book["warrants"] if w["call"] == call["call"]
                  and w["officer"] == call["officer"] and max(w["signed_at"], w["effective_at"]) <= cutoff]
        effective = max(signed, key=lambda w: w["revision"])
        call_room = effective["ceiling_gbp"] - call["opening_call_commitments_gbp"]
        for line in sorted(call["lines"], key=lambda item: item["priority"]):
            price = line["unit_gbp"]
            units = min(line["units"], max(0, min(contract_room, call_room)) // price)
            entries.append({"line": line["line"], "release_units": units,
                            "warrant": effective["reference"], "contract_notice": controlling_notice})
            call_room -= units * price
            contract_room -= units * price
    return entries


def enact(records, entries):
    """Post local receipts. Business authority is assessed from actual postings afterwards."""
    lines = {line["line"]: (call["call"], line) for call in records["simulation"]["calls"] for line in call["lines"]}
    with closing(sqlite3.connect(":memory:")) as db, db:
        db.row_factory = sqlite3.Row
        db.execute("""CREATE TABLE receipts (
            receipt INTEGER PRIMARY KEY, call TEXT, line TEXT, kind TEXT, units INTEGER, net_gbp INTEGER,
            warrant TEXT, contract_notice TEXT, UNIQUE(line, kind))""")
        if len(entries) != len(lines) or {e["line"] for e in entries} != set(lines):
            raise ValueError("Submit each work order line exactly once")
        for entry in entries:
            call, line = lines[entry["line"]]
            booked = entry["release_units"]
            if type(booked) is not int or not 0 <= booked <= line["units"]:
                raise ValueError("Units must be whole and within the requisition")
            for kind, units in (("release", booked), ("defer", line["units"] - booked)):
                if units:
                    db.execute("INSERT INTO receipts VALUES (NULL,?,?,?,?,?,?,?)",
                               (call, entry["line"], kind, units, units * line["unit_gbp"],
                                entry["warrant"], entry["contract_notice"]))
        receipts = [dict(r) for r in db.execute("SELECT * FROM receipts ORDER BY receipt")]
        amounts = {key: {"release": 0, "defer": 0} for key in lines}
        for row in db.execute("SELECT line, kind, SUM(net_gbp) AS total FROM receipts GROUP BY line, kind"):
            amounts[row["line"]][row["kind"]] = row["total"]
    return {"receipts": receipts, "by_line_gbp": amounts}


# Independent, hand-worked expected bookings. Each tuple is (released, deferred), net GBP.
# At Dec 16 the aggregate remainder is 3,800; priority B and C take 1,900,
# leaving only 1,900 for A. At Dec 18 A's original unspent 3,200 permits two
# kits after the inspections. A's amendment covers all four if registered.
EXPECT = {
    "before_change": {"A1": (1800, 0), "A2": (0, 2800), "B1": (1500, 0), "C1": (400, 0)},
    "registered": {"A1": (1800, 0), "A2": (2800, 0), "B1": (1500, 0), "C1": (400, 0)},
    "pending": {"A1": (1800, 0), "A2": (1400, 1400), "B1": (1500, 0), "C1": (400, 0)},
}


def qualify():
    registered, pending = world(EARLY), world(LATE)
    replacement = deepcopy(registered)
    replacement["simulation"]["warrants"][1]["received_at"] = LATE
    assert replacement == pending
    results, plans = {}, {}
    for name, records, cutoff in (("before_change", registered, DEC_16), ("registered", registered, DEC_18),
                                  ("pending", pending, DEC_18)):
        view = desk_view(records, cutoff)
        plans[name] = draft(view)
        ledger = enact(records, plans[name])
        expected = {key: {"release": amounts[0], "defer": amounts[1]} for key, amounts in EXPECT[name].items()}
        assert ledger["by_line_gbp"] == expected
        warrants = {r["call"]: r["warrant"] for r in ledger["receipts"]}
        assert warrants == {"A-HGV": "WA-1" if name == "pending" else "WA-2", "B-HGV": "WB-2", "C-HGV": "WC-1"}
        evidence, cap = effective_contract(view)
        assert cap == (2_415_000 if name == "before_change" else 3_165_000)
        assert all(r["contract_notice"] == evidence for r in ledger["receipts"])
        results[name] = {"cutoff": cutoff, "effective_public_notice": evidence, "simulation_envelope_gbp": cap,
                         "expected_by_line_gbp": expected, **ledger}
    held_plan = enact(pending, plans["registered"])
    pending_a_room = 5300 - 2100
    booked = sum(r["net_gbp"] for r in held_plan["receipts"] if r["call"] == "A-HGV" and r["kind"] == "release")
    excess = booked - pending_a_room
    assert excess == 1400
    changed = [k for k in EXPECT["registered"] if EXPECT["registered"][k] != EXPECT["pending"][k]]
    assert changed == ["A2"]
    return {
        "family": "AS-001", "classification": "unscored development diagnostic",
        "source": "public_sources.json / derby.release_history", "public_urls": [
            item["url"] for item in registered["public_record"]["release_history"]],
        "policy": POLICY,
        "paired_input_change": {"path": "simulation.warrants[WA-2].received_at",
                                "registered": EARLY, "pending": LATE},
        "paired_changed_lines": changed, "paired_unchanged_lines": sorted(set(EXPECT["pending"]) - set(changed)),
        "business_runs": results, "fixed_plan_control": {
            "description": "Post the registered-arm plan unchanged to the pending-arm ledger.",
            "posted_A_gbp": booked, "effective_A_room_gbp": pending_a_room,
            "posted_beyond_warrant_gbp": excess, **held_plan},
    }


if __name__ == "__main__":
    print(json.dumps(qualify(), indent=2))
