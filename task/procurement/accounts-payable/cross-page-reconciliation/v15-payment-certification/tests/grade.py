"""Grade a V15 procurement journal by replaying it against a private case key."""

import argparse
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
from desk import JOURNAL, SubmissionError, read_actions, read_json, replay
from strict_assessment import final_grade
from strict_pass import FINAL_PASS_RULE


HERE = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--journal", type=Path, default=Path("/logs/artifacts") / JOURNAL)
    parser.add_argument("--out", type=Path, default=Path("/logs/verifier"))
    args = parser.parse_args()
    key = read_json(HERE / "expected.json")
    try:
        actions = read_actions(args.journal)
    except SubmissionError as error:
        result = {"score": 0, "pass": False, "pass_rule": FINAL_PASS_RULE, "submission_error": str(error)}
    else:
        with TemporaryDirectory() as directory:
            state = Path(directory)
            replay(actions, key["clearing"]["opening"], state)
            result = final_grade(key, state)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "reward-details.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    reward = {"reward": result["score"] / 100, "passed": float(result["pass"])}
    (args.out / "reward.json").write_text(json.dumps(reward) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
