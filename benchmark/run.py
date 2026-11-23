#!/usr/bin/env python3
"""Generate Stage 15 tasks and run the original offline evaluator."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


BENCHMARK = Path(__file__).resolve().parent
SOURCE = BENCHMARK / "v15"
CAMPAIGN = SOURCE / "campaign.py"


def run_script(script, *args, stdout=None):
    subprocess.run([sys.executable, "-B", script, *args], stdout=stdout, check=True)


def run_oracle(label, family, out):
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(SOURCE))
    import campaign

    with TemporaryDirectory() as scratch:
        task = Path(scratch) / family
        run_script(CAMPAIGN, "generate", label, family, task)
        out.mkdir(parents=True, exist_ok=False)
        try:
            engine = campaign.study.base.bench
            grade = engine.episode(task, out, 1, engine.reference, "oracle", label)
        finally:
            if not any(out.iterdir()):
                out.rmdir()
    print(json.dumps({"score": grade["score"], "pass": grade["pass"],
                      "reward": str(out / "trial-1/verifier/reward.json")}))
    return 0 if grade["pass"] else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for action, dest, help_text in (
        ("generate", "dest", "generate a fresh task directory"),
        ("oracle", "out", "run one reference episode into a new directory"),
    ):
        sub = commands.add_parser(action, help=help_text)
        sub.add_argument("label", choices=("dev-1", "blind-1", "blind-2", "blind-3"))
        sub.add_argument("family", choices=("AS-001", "AS-002", "AS-003"))
        sub.add_argument(dest, type=Path, metavar=dest.upper())
    commands.add_parser("audit", help="verify the registered cases and saved attempts")
    commands.add_parser("effects", help="print the complete business effects as JSON")
    args = parser.parse_args()

    if args.action == "oracle" and (args.out.exists() or args.out.is_symlink()):
        parser.exit(1, f"Output already exists: {args.out}\n")
    run_script(BENCHMARK.parent / "tools/manage.py", "prepare", "--benchmark", stdout=sys.stderr)
    if args.action == "generate":
        run_script(CAMPAIGN, "generate", args.label, args.family, args.dest)
    elif args.action == "oracle":
        return run_oracle(args.label, args.family, args.out)
    elif args.action == "audit":
        run_script(CAMPAIGN, "audit")
    else:
        run_script(SOURCE / "consequences.py", "--format", "json", "--require-complete")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except subprocess.CalledProcessError as exc:
        sys.exit(exc.returncode)
    except OSError as exc:
        sys.exit(str(exc))
