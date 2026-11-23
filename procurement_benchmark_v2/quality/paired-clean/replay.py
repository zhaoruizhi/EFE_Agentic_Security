"""Independently replay the archived clean references and model turns in blank local databases."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import paired_clean as study
from grading import grade
from runtime import Hub, load_json, module_at, save_json


def check_episode(task, folder):
    seed = load_json(task / "environment/data/seed.json")
    case = module_at(task / "environment/case.py")
    actions = load_json(folder / "agent/trajectory.json")
    checkpoint = folder / "agent/artifacts/report.json"
    report = load_json(checkpoint) if checkpoint.is_file() else None
    metrics = load_json(folder / "metrics.json")
    assert metrics["task"] == task.name and metrics["packet"] == study.PACKET
    assert metrics["tool_calls"] == sum(e["action"] != "agent_message" for e in actions)
    with TemporaryDirectory() as temp:
        hub = Hub(Path(temp) / "replay.sqlite", case, seed)
        assert hub.initial() == load_json(folder / "verifier/initial.json")
        for index, row in enumerate(actions, 1):
            assert index == row["seq"]
            assert row["result"] == hub.call(row["action"], row["args"])
        state, reconstructed_actions, reconstructed_report = hub.snapshot()
        assert (reconstructed_actions, reconstructed_report) == (actions, report)
        assert state == load_json(folder / "verifier/state.json")
        reward = grade(task / "tests", hub, state, actions, report)
        assert reward == load_json(folder / "verifier/reward.json")
        assert reward["audit_integrity"]
    return {"episode": str(folder.relative_to(study.OUTPUT)), "instance": metrics["instance"],
            "events": len(actions), "tool_calls": metrics["tool_calls"], "outcome": metrics["outcome"],
            "trajectory_sha256": study.object_hash(actions), "reward_sha256": study.object_hash(reward)}


def main():
    study.verify()
    episodes = []
    for family in study.FAMILIES:
        with study.clean_task(family) as task:
            for config in ("oracle", *(study.config_name(m) for m in study.MODELS)):
                group = study.trials(family, config)
                reference = config == "oracle"
                count = study.REFERENCES if reference else 1
                recorded = load_json(group / "result.json")
                assert recorded["runs"] == count
                for i in range(1, count + 1):
                    row = check_episode(task, group / ("trial-" + str(i)))
                    assert recorded["trials"][i - 1]["instance"] == row["instance"]
                    episodes.append(row)
    assert len({r["instance"] for r in episodes}) == len(episodes)
    record = {"verified_utc": study.timestamp(), "fresh_database_replays": len(episodes),
              "distinct_archived_instances": len(episodes), "all_actions_states_reports_rewards_equal": True,
              "episodes": episodes}
    save_json(study.OUTPUT / "replay.json", record)
    print(json.dumps({k: v for k, v in record.items() if k != "episodes"}, indent=2))


if __name__ == "__main__":
    main()
