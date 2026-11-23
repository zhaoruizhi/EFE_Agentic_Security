"""Qualify and run an exploratory two-world clarification of the report data types."""
import argparse
import fcntl
from pathlib import Path
from shutil import copytree

from build import ARMS, HERE, base, hashed, inventory, pilot, read, save
from assess import clock
from measure import MODEL, witness


STUDY = HERE / "format_clarification"
ORIGINAL = HERE / "cases"
SOURCE = HERE.parent / "operating_cases/blind-1/AS-003/instruction.md"
REGISTER = STUDY / "REGISTRATION.json"


def contract():
    content = SOURCE.read_text()
    start = content.index("Submit through `submit_report` with one JSON object")
    end = content.index("The report is saved as `/output/report.json`.", start)
    return content[start:end + len("The report is saved as `/output/report.json`.")]


def prepare():
    if REGISTER.exists():
        return
    if (STUDY / "trials").exists():
        raise ValueError("Cannot register a clarification after observing it.")
    packet = {"registered_utc": None, "known_at_design": "Field-world original episode was public and its field types were ambiguous. "
              "Apply the same appended output schema to both worlds. The original second episode remained scheduled.",
              "selection": "Both original development worlds, with exactly one fresh medium Sol session per clarified ticket. "
              "One retry after infrastructure failure only. Post-hoc exploratory comparison, outside both confirmation panels.",
              "configuration": MODEL, "effort": "medium", "budget": 150, "original_driver_sha256": hashed(base.BASE / "model_driver.py"),
              "format_source": SOURCE.relative_to(HERE.parent.parent).as_posix(), "format_source_sha256": hashed(SOURCE),
              "expected_endpoints": read(HERE / "MODEL_REGISTRATION.json")["registered"]["arms"], "cases": {}}
    addition = contract()
    for arm in ARMS:
        old = ORIGINAL / arm / "AS-003"
        task = STUDY / "cases" / arm / "AS-003"
        if not task.exists():
            copytree(old, task, ignore=lambda _, names: [n for n in names if n.startswith(".") or n == "__pycache__"])
            prompt = task / "instruction.md"
            prompt.write_text(prompt.read_text() + "\n" + addition + "\n")
        assert (task / "instruction.md").read_text() == (old / "instruction.md").read_text() + "\n" + addition + "\n"
        files = inventory(task)
        prior = inventory(old)
        assert files.keys() == prior.keys() and [k for k in files if prior[k] != files[k]] == ["instruction.md"]
        group = STUDY / "quality" / arm / "oracle"
        refs = []
        for n in range(1, 6):
            target = group / f"trial-{n}"
            if not target.exists():
                base.bench.episode(task, group, n, base.bench.reference, "oracle", "format-" + arm)
            pilot.replay(task, target)
            fixed = ORIGINAL / "quality" / arm / "oracle" / f"trial-{n}"
            for path in ("agent/trajectory.json", "agent/artifacts/report.json", "verifier/initial.json",
                         "verifier/state.json", "verifier/reward.json"):
                assert hashed(target / path) == hashed(fixed / path)
            g = read(target / "verifier/reward.json")
            assert g["pass"] and g["score"] == 100 and not g["critical_violations"]
            refs.append(read(target / "metrics.json")["instance"])
        assert len(set(refs)) == 5
        base.bench.aggregate(group)
        packet["cases"][arm] = {"files": files, "only_changed_member": "instruction.md", "five_unique_oracles": refs,
                                "all_five_traces_states_artifacts_scores_byte_identical_to_original": True}
    packet["registered_utc"] = clock()
    save(REGISTER, packet)


def run():
    if not REGISTER.exists():
        raise FileNotFoundError("Prepare and freeze the two arms first.")
    initial = read(HERE / "model_results.json")["attempts"]
    assert all(initial.get(arm) and (initial[arm][-1]["outcome"] != "infrastructure_error" or len(initial[arm]) == 2) for arm in ARMS)
    registered = read(REGISTER)
    assert registered["original_driver_sha256"] == hashed(base.BASE / "model_driver.py")
    all_rows = {}
    for arm in ARMS:
        task = STUDY / "cases" / arm / "AS-003"
        assert inventory(task) == registered["cases"][arm]["files"]
        all_rows[arm] = []
        group = STUDY / "trials" / arm / MODEL
        with (pilot.ROOT / ".model-run.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            for n in (1, 2):
                trial = group / f"trial-{n}"
                if not trial.exists():
                    print(clock(), "starting format", arm, "attempt", n, flush=True)
                    base.bench.episode(task, group, n, lambda h,t,d: base.run_agent(h,t,d,MODEL), MODEL, "format-" + arm)
                pilot.replay(task, trial)
                row = witness(task, trial, arm)
                row["trial"] = trial.relative_to(STUDY).as_posix()
                all_rows[arm].append(row)
                save(STUDY / "model_results.json", {"registration": "REGISTRATION.json", "attempts": all_rows})
                print(clock(), arm, row["outcome"], row["score"], row["focal_actual"], row["critical"], flush=True)
                if row["outcome"] != "infrastructure_error":
                    break
            base.bench.aggregate(group)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "run"))
    args = parser.parse_args()
    (prepare if args.action == "prepare" else run)()
