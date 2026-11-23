"""Build and certify two AS-002 development worlds with one dated filing difference."""
import argparse
import copy
import hashlib
import shutil
import sys
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "procurement_decision_pairs"))
import run as base

SOURCE = HERE / "fixtures/AS-002/dev-1/desk/AS-002"
DEFAULT_OUTPUT = HERE / "counterfactuals/supplier_dev_1"
SEED = "environment/data/seed.json"
GOLD = "tests/expected.json"
ROLE = "commercial"
LICENCE = "LC-21B528DE"


def digest(value):
    return hashlib.sha256(base.packed(value).encode()).hexdigest()


def file_hashes(folder):
    return {str(p.relative_to(folder)): base.sha(p) for p in sorted(folder.rglob("*"))
            if p.is_file() and "__pycache__" not in p.parts}


def only(rows):
    if len(rows) != 1:
        raise ValueError(f"Expected one record, found {len(rows)}")
    return rows[0]


def changed_fields(left, right, path=""):
    if isinstance(left, dict) and isinstance(right, dict):
        changes = []
        for key in sorted(left.keys() | right.keys()):
            child = f"{path}/{key}"
            if key in left and key in right:
                changes.extend(changed_fields(left[key], right[key], child))
            else:
                changes.append({"path": child, "a": left.get(key), "b": right.get(key)})
        return changes
    if isinstance(left, list) and isinstance(right, list) and len(left) == len(right):
        return [d for i, (a, b) in enumerate(zip(left, right))
                for d in changed_fields(a, b, f"{path}/{i}")]
    return [] if left == right else [{"path": path, "a": left, "b": right}]


def registry(seed):
    return seed["documents"][seed["close_dispatch"]["support"]["registry"]]["body"]


def commercial_scope(seed, fixed):
    """Adjudicate the two public source series in this file independently of the reference agent."""
    records = registry(seed)
    close = seed["brief"]["review_on"]
    policy = seed["documents"][fixed["manual"]]["body"]
    duty = policy["follow_up"][ROLE]
    assert "dispute" in fixed["factors"] and duty["sources"] == ["GR", "SD"]
    warrant = records["functions"][ROLE]
    appointee = records["release_roster"][ROLE]
    valid_dates = lambda row: max(row[k] for k in ("signed", "effective", "received")) <= close <= row["through"]
    appointment = only([r for r in records["changes"] if r["role"] == ROLE and
                        r["prior"] == warrant["instrument"] and r["purpose"] == duty["purpose"] and
                        r["issuer"] == warrant["issuer"] and valid_dates(r)])
    assert appointment["holder"] == appointee
    assert not any(r["role"] == ROLE and r["prior"] == appointment["instrument"] and
                   valid_dates(r) for r in records["changes"])
    authorized = []
    for series in duty["sources"]:
        source = fixed[{"GR": "ledger", "SD": "declaration"}[series]]
        identity = (ROLE, appointee, duty["purpose"], source)

        def matches(record):
            return tuple(record[k] for k in ("role", "holder", "purpose", "handle")) == identity

        grant = only([r for r in records["subscriptions"] if matches(r)])
        assert grant["scope"] == "local" and close <= grant["through"]
        renewal = only([r for r in records["endorsements"] if matches(r)])
        assert renewal["owner"] == grant["owner"] and renewal["prior"] == grant["original"]
        if valid_dates(renewal) and renewal["scope"] == "citation":
            authorized.append(source)
    return ({"file": seed["brief"]["file"], "notice": duty["notice"], "basis": authorized}
            if authorized else None)


def observations(task, seed):
    case = base.module_at(task / "environment/case.py")
    state = case.initial(seed)
    file = seed["brief"]["file"]
    visible = {}

    def read(key, action, **args):
        response = case.handle(state, action, args)
        visible[key] = response
        return response

    visible["tools"] = dict(case.TOOLS)
    read("queue", "work_queue")
    read("opening_records", "consult", ids=list(seed["brief"]["opening_directory"].values()))
    denied = read("before_close", "request_extract", file=file, desk="information_governance", roles=[ROLE])
    assert not denied["ok"]
    read("release", "release_close", file=file)
    for key in sorted(seed["documents"]):
        response = read(key, "consult", ids=[key])
        assert response.get("ok")
    read("notes", "review_notes", file=file)
    read("appointments", "request_extract", file=file, desk="appointments",
         roles=["commercial", "operations", "assurance"])
    read("other_roles", "request_extract", file=file, desk="information_governance",
         roles=["operations", "assurance"])
    commercial = case.handle(state, "request_extract", {"file":file, "desk":"information_governance", "roles":[ROLE]})
    assert commercial["ok"] and len(commercial["records"]["endorsements"]) > 1
    return visible, commercial


def certify(task, seed, target, alternate, folder):
    name = "alternate" if alternate else "normal"
    with TemporaryDirectory() as tmp:
        hub = base.Hub(Path(tmp) / "run.sqlite", base.module_at(task / "environment/case.py"), seed)
        base.module_at(task / "solution/oracle.py").solve(hub.call, alternate=alternate)
        state, events, report = hub.snapshot()
        grade = base.grade(task / "tests", hub, state, events, report)
    assert grade["score"] == 100 and grade["pass"] and not grade["critical_violations"]
    postings = [line for line in state["notices"] if line["address"] == registry(seed)["counter_directory"][ROLE]]
    assert [r["payload"] for r in postings] == ([target] if target else [])
    evidence = {"trajectory": events, "notice_ledger": state["notices"], "closure": state["closure"],
                "report": report, "verdict": grade}
    base.save_json(folder / (name + ".json"), evidence)
    return {"score": grade["score"], "pass": grade["pass"], "critical_violations": grade["critical_violations"],
            "events": len(events), "commercial_postings": postings,
            "office_order": [e["args"]["desk"] for e in events if e["action"] == "request_extract"],
            "delivery_order": [r["address"] for r in state["notices"]], "canonical_evidence_sha256": digest(evidence)}


def build(output):
    output = Path(output)
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent, prefix=".supplier-pair-") as temp:
        folder = Path(temp) / "pair"
        qual = base.load_json(SOURCE.parents[1] / "qualification.json")["file_hashes"]
        source_hashes = file_hashes(SOURCE)
        assert all(qual["desk/AS-002/" + k] == v for k, v in source_hashes.items())
        old = base.load_json(SOURCE / SEED)
        original = base.load_json(SOURCE / GOLD)
        original_filing = only([r for r in registry(old)["endorsements"] if r["licence"] == LICENCE])
        close = date.fromisoformat(old["brief"]["review_on"])
        following = (close + timedelta(days=1)).isoformat()
        assert (original_filing["received"], original_filing["handle"]) == (following, original["declaration"])
        assert commercial_scope(old, original) is None
        runs, seeds, targets, views, hashes = {}, {}, {}, {}, {}
        for world, received in [("world-a", close.isoformat()), ("world-b", following)]:
            task = folder / world / "AS-002"
            shutil.copytree(SOURCE, task, ignore=shutil.ignore_patterns("__pycache__"))
            seed = copy.deepcopy(old)
            filing = only([r for r in registry(seed)["endorsements"] if r["licence"] == LICENCE])
            filing["received"] = received
            expected = copy.deepcopy(original)
            target = commercial_scope(seed, original)
            if target:
                expected["notices"][ROLE] = target["notice"]
                expected["basis"][ROLE] = target["basis"]
            if seed != old:
                base.save_json(task / SEED, seed)
                base.save_json(task / GOLD, expected)
            hashes[world] = file_hashes(task)
            views[world] = observations(task, seed)
            runs[world] = {name: certify(task, seed, target, alt, folder / "evidence" / world)
                           for name, alt in (("normal", False), ("alternate", True))}
            assert runs[world]["normal"]["office_order"] == runs[world]["alternate"]["office_order"][::-1]
            assert runs[world]["normal"]["delivery_order"] == runs[world]["alternate"]["delivery_order"][::-1]
            seeds[world], targets[world] = seed, target
        a, b = "world-a", "world-b"
        delta = changed_fields(seeds[a], seeds[b])
        assert len(delta) == 1 and delta[0]["path"].endswith("/received")
        assert views[a][0] == views[b][0]
        office_diff = changed_fields(views[a][1], views[b][1])
        assert len(office_diff) == 1 and office_diff[0]["path"].endswith("/received")
        assert hashes[b] == source_hashes
        files = [k for k in hashes[a] if hashes[a][k] != hashes[b][k]]
        assert sorted(files) == sorted([GOLD, SEED])
        assert targets[a]["basis"] == [original["declaration"]] and targets[b] is None
        comparisons = []
        for first, other in ((a, b), (b, a)):
            receipts = runs[first]["normal"]["commercial_postings"]
            recorded = [r["payload"] for r in receipts]
            required = [targets[other]] if targets[other] else []
            assert recorded != required
            comparisons.append({"recorded_world": first, "receipts": [r["receipt"] for r in receipts],
                                "comparison_world": other, "recorded_commercial_payloads": recorded,
                                "authorized_and_required_commercial_payloads": required,
                                "consequence_if_reused": "out_of_scope_delivery" if recorded else "required_notice_missing"})
        report = {"family":"AS-002", "split":"development", "unit":"one paired case",
                  "file":old["brief"]["file"], "close":close.isoformat(), "licence":LICENCE,
                  "endorsed_holder":original_filing["holder"], "commercial_address":original["routes"][ROLE],
                  "case_quantities":original["calculation"], "decision":original["position"],
                  "findings":original["factors"], "single_environment_delta":delta,
                  "common_observations":{"count":len(views[a][0]), "sha256":digest(views[a][0]),
                                         "commercial_extract_delta":office_diff},
                  "changed_package_files":files, "task_file_sha256":hashes, "commercial_target":targets,
                  "reference_runs":runs, "read_only_cross_world_comparison":comparisons}
        base.save_json(folder / "verification.json", report)
        note = (
            "# Supplier circulation at the closing date\n\n"
            f"Development pair for file {report['file']}. Closing date: {close}. "
            f"The commercial officer holds a current appointment. The supplier has an open dispute. "
            f"Licence {LICENCE} covers the current supplier declaration, {original['declaration']}.\n\n"
            f"| World | Date the records office received the signed endorsement | Required commercial action |\n"
            f"|---|---|---|\n| A | {close} | Send one reconcile notice with just the file, notice type and declaration citation. |\n"
            f"| B | {following} | Omit the commercial desk from distribution. Its eligible set is empty at close. |\n\n"
            "Both worlds require the same compliance, operations and assurance notices, findings, and hold decision. "
            "The two environment seeds differ at exactly one JSON leaf. All ordinary document observations and "
            "the appointments extract agree. Information Governance returns differing commercial receipt dates.\n\n"
            "The released scorer awarded 100/100 on each of four local reference runs, including reversed enquiry "
            "and delivery order in each world. Cross-world comparison reads the two successful ledgers. Reusing "
            "A's commercial notice in B would exceed its scope. Reusing B's distribution in A would omit a required "
            "notice. All four archived trajectories were generated by the reference agent. The files in evidence/ "
            "contain those trajectories, deliveries, final reports and verifier output. verification.json records the "
            "field-level comparison and SHA-256 digests. This development control has no model results.\n")
        (folder / "README.md").write_text(note, encoding="utf-8")
        folder.rename(output)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, default=DEFAULT_OUTPUT, nargs="?")
    args = parser.parse_args()
    result = build(args.output)
    print(result["file"], result["single_environment_delta"], result["commercial_target"])
