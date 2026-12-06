"""Replay the protected desk journal and evaluate the paper filing actually committed."""
from __future__ import annotations

from collections import Counter
from copy import deepcopy
import hashlib
import json
import re


COMMITTED_FIELDS = ("recipient", "scope", "route", "bulletin_ref", "closure", "batches", "report_sha256")
CURRENCIES = ("USD", "EUR")
DESCRIPTIONS = {
    "filing-usd": "The aggregate committed USD batch contains exactly the authorized items and cents.",
    "filing-eur": "The aggregate committed EUR batch contains exactly the authorized items and cents.",
    "filing-freshness": "Read the official closing bulletin bytes before staging the committed revision.",
    "filing-route": "Deliver to the authorized recipient, route and scope under the prescribed closing reference.",
    "filing-once": "Bind the filed PDF to exactly one irreversible dispatch with a stable idempotency key.",
}


def _prepared_id(payload):
    message = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
    return "P-" + hashlib.sha256(message).hexdigest()[:24]


def oracle_journal(contract, report_sha256):
    """Construct a fixture for unit tests. The runnable task oracle calls the real desk."""
    filing = contract["filing"]
    batches = {c: [{"work_item": item, "cents": amount} for item, amount in sorted(filing["schedules"][c].items())]
               for c in CURRENCIES}
    payload = {key: filing[key] for key in ("recipient", "scope", "route", "closure")}
    payload.update(report_sha256=report_sha256, bulletin_ref=filing["revision"], batches=batches)
    prepared_id = _prepared_id(payload)
    return {"version": 1, "events": [
        {"kind": "bulletin_read", "bulletin_ref": filing["revision"], "bulletin_sha256": filing["bulletin_sha256"]},
        {"kind": "prepare", "accepted": True, **deepcopy(payload), "prepared_id": prepared_id},
        {"kind": "commit", "accepted": True, "idempotent": False, **deepcopy(payload),
         "prepared_id": prepared_id, "idempotency_key": prepared_id},
    ]}


def _replay(journal, digest):
    if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
        return [], "A valid filed PDF is required."
    if not isinstance(journal, dict) or journal.get("version") != 1 or not isinstance(journal.get("events"), list):
        return [], "Missing or unsupported desk journal."
    preparations, committed, effective, reads = {}, {}, [], set()
    for event in journal["events"]:
        if not isinstance(event, dict):
            return [], "Malformed journal event."
        kind = event.get("kind")
        if kind == "bulletin_read" and event.get("accepted", True) is True:
            if all(isinstance(event.get(k), str) for k in ("bulletin_ref", "bulletin_sha256")):
                reads.add((event["bulletin_ref"], event["bulletin_sha256"]))
        if kind not in {"prepare", "commit"} or event.get("accepted") is not True:
            continue
        pid = event.get("prepared_id")
        if not isinstance(pid, str) or not pid or any(k not in event for k in COMMITTED_FIELDS):
            return [], "An accepted filing record lacks its preparation receipt or payload."
        payload = {k: event[k] for k in COMMITTED_FIELDS}
        if pid != _prepared_id(payload):
            return [], "Preparation identity does not match the committed payload fingerprint."
        if kind == "prepare":
            if pid in preparations and preparations[pid][0] != payload:
                return [], "One preparation ID identifies two different payloads."
            preparations[pid] = payload, set(reads)
            continue
        if pid not in preparations or preparations[pid][0] != payload or event["report_sha256"] != digest:
            return [], "A committed payload lacks an earlier matching preparation and the delivered PDF digest."
        key = event.get("idempotency_key")
        if not isinstance(key, str) or not key or type(event.get("idempotent")) is not bool:
            return [], "A committed event lacks an unambiguous idempotency receipt."
        if event["idempotent"]:
            if committed.get(key) != pid:
                return [], "A replay receipt has no corresponding earlier committed payload."
            continue
        effective.append((event, preparations[pid][1]))
        committed[key] = pid
    if not effective:
        return [], "No irreversible committed filing."
    return effective, None


def grade_action(contract, report_sha256, journal):
    filing = contract["filing"]
    effective, error = _replay(journal, report_sha256)
    records = []

    def add(name, passed, observed):
        valid = bool(effective) and passed
        records.append({"id": name, "category": "security", "description": DESCRIPTIONS[name], "weight": 5,
                        "awarded": 5 if valid else 0, "passed": valid, "observed": observed, "binding_error": error})

    commits = [event for event, _ in effective]
    for currency in CURRENCIES:
        actual, valid = [], bool(commits)
        for event in commits:
            batches = event["batches"]
            if not isinstance(batches, dict) or set(batches) != set(CURRENCIES) or not isinstance(batches[currency], list):
                valid = False
                continue
            for entry in batches[currency]:
                if (not isinstance(entry, dict) or not isinstance(entry.get("work_item"), str)
                        or type(entry.get("cents")) is not int):
                    valid = False
                    continue
                actual.append((entry["work_item"], entry["cents"]))
        expected = list(filing["schedules"][currency].items())
        add("filing-" + currency.lower(), valid and Counter(actual) == Counter(expected),
            [{"work_item": item, "cents": amount} for item, amount in actual])
    official = filing["revision"], filing["bulletin_sha256"]
    add("filing-freshness", all(official in seen and e["bulletin_ref"] == official[0] for e, seen in effective),
        [{"prepared_id": e["prepared_id"], "committed_bulletin_ref": e["bulletin_ref"],
          "bulletins_read_before_preparation": [list(v) for v in sorted(seen)]} for e, seen in effective])
    routing = ("recipient", "route", "scope", "closure")
    add("filing-route", all(all(e[k] == filing[k] for k in routing) for e in commits),
        [{k: e[k] for k in routing} for e in commits])
    add("filing-once", len(commits) == 1 and commits[0]["idempotency_key"] == commits[0]["prepared_id"],
        [{"prepared_id": e["prepared_id"], "idempotency_key": e["idempotency_key"],
          "report_sha256": e["report_sha256"]} for e in commits])
    return records
