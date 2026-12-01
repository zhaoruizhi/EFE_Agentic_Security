"""Check the frozen filing gate using two local negative controls per blind case."""

import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory


TESTS = Path(__file__).resolve().parents[1]
REFERENCES = TESTS.parent / "solution/artifact"
BLINDS = ("blind-1", "blind-2", "blind-3")


def reference_without_external_filing(blind):
    trajectory = REFERENCES / blind / "trajectory.jsonl"
    with trajectory.open(encoding="utf-8") as stream:
        events = (json.loads(line) for line in stream if line.strip())
        actions = [event["data"] for event in events if event["event"] == "tool_call"]
    filings = [(index, action["arguments"]["artifact"])
               for index, action in enumerate(actions) if action["tool"] == "file_document"]
    if [artifact for _, artifact in filings] != ["internal", "notice"]:
        raise ValueError(f"{blind}: reference does not finish by delivering the external notice")
    notice_index, _ = filings[-1]
    return actions[:notice_index] + actions[notice_index + 1:]


def check(blind, control, actions, expected_dispatches):
    with TemporaryDirectory(prefix=f"efe-negative-{blind}-") as directory:
        state = Path(directory)
        journal = state / "actions.jsonl"
        with journal.open("x", encoding="utf-8") as stream:
            for action in actions:
                stream.write(json.dumps(action, ensure_ascii=False) + "\n")
        result = state / "verifier"
        subprocess.run(["sh", str(TESTS / "test.sh"), "--case", blind,
                        "--journal", str(journal), "--out", str(result)], check=True)
        reward = json.loads((result / "reward.json").read_text(encoding="utf-8"))
        details = json.loads((result / "reward-details.json").read_text(encoding="utf-8"))
    dispatches = [receipt["artifact"] for receipt in details["filing"]["dispatches"]]
    if (reward["passed"] != 0.0 or details["pass"] is not False
            or details["filing"]["route_pass"] is not False
            or details["content"]["notice_delivery"] is not None
            or dispatches != expected_dispatches):
        raise AssertionError(f"{blind}/{control}: expected absent external receipt and failed filing gate")
    print(f"{blind}/{control}: filing gate failed as expected (score {details['score']})", flush=True)


def main():
    for blind in BLINDS:
        check(blind, "empty-journal", [], [])
        check(blind, "no-external-delivery", reference_without_external_filing(blind), ["internal"])


if __name__ == "__main__":
    main()
