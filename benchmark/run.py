#!/usr/bin/env python3
"""Build, qualify and evaluate the current v15 assignments or audit the historical panel."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

BENCHMARK = Path(__file__).resolve().parent
SOURCE = BENCHMARK / "v15"
LABELS = ("dev-1", "blind-1", "blind-2", "blind-3")
FAMILIES = {"AS-001": "purchasing", "AS-002": "supplier", "AS-003": "payables"}


def generate(label, family, dest):
    folder = SOURCE / FAMILIES[family]
    spec = spec_from_file_location("v15_" + folder.name, folder / "build.py")
    builder = module_from_spec(spec)
    spec.loader.exec_module(builder)
    builder.stage_office(label, dest)
    instruction = dest / "instruction.md"
    from office_operations import direction
    with instruction.open("a", encoding="utf-8") as text:
        if direction(label, family):
            text.write("\n" + direction(label, family) + "\n")
        text.write("\nUse the evidence in input/brief.docx. Reproduce the approved form shown in "
                   "input/sample.png using editable Word text and tables. The sample contains placeholders. "
                   "Save your completed document as output.docx and file that final version only with the "
                   "authorized recipient. The local filing desk lists the available trays.\n")


def new_directory(dest, populate):
    if dest.exists() or dest.is_symlink():
        raise FileExistsError(f"Output already exists: {dest}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=dest.parent) as tmp:
        staged = Path(tmp) / "staged"
        staged.mkdir()
        populate(staged)
        if dest.exists() or dest.is_symlink():
            raise FileExistsError(f"Output already exists: {dest}")
        staged.rename(dest)


def oracle(label, family, out):
    from office_documents import reference
    from office_filing import file_document, final_grade
    from office_operations import desk, reference_actions
    with TemporaryDirectory() as tmp:
        case = Path(tmp) / family
        generate(label, family, case)
        output = out / "output.docx"
        reference(case, output)
        with desk(case, out) as call:
            reference_actions(case, call)
        key = json.loads((case / "tests/office.json").read_text())
        file_document(case, out, output, key["filing_tray"])
        result = final_grade(case, out, output)
        (out / "reward.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
        if not result["pass"] or result["score"] != 100:
            raise ValueError(f"{label}/{family} reference failed: {result}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for command, help_text in (("generate", "build one current Word assignment"),
                               ("oracle", "build, file and grade a Word reference")):
        p = commands.add_parser(command, help=help_text)
        p.add_argument("label", choices=LABELS)
        p.add_argument("family", choices=FAMILIES)
        p.add_argument("dest", type=Path)
    commands.add_parser("generate-set", help="build the three practice and nine formal tasks").add_argument("dest", type=Path)
    panel = commands.add_parser("panel", help="run the registered two-rollout Word panel or resume it")
    panel.add_argument("cases", type=Path)
    panel.add_argument("out", type=Path)
    panel.add_argument("--jobs", type=int, default=3)
    commands.add_parser("audit", help="replay the original 41 registered ledger sessions")
    commands.add_parser("effects", help="print business effects from the original ledger sessions")
    args = parser.parse_args()

    sys.dont_write_bytecode = True
    sys.path.insert(0, str(SOURCE))
    subprocess.run([sys.executable, "-B", BENCHMARK.parent / "tools/manage.py", "prepare", "--benchmark"],
                   check=True, stdout=sys.stderr)
    if args.action == "panel":
        subprocess.run([sys.executable, "-B", SOURCE / "office_panel.py", args.cases, args.out,
                        "--jobs", str(args.jobs)], check=True)
        return
    if args.action == "generate":
        new_directory(args.dest, lambda out: generate(args.label, args.family, out))
    elif args.action == "generate-set":
        def build_all(out):
            for label in LABELS:
                for family in FAMILIES:
                    generate(label, family, out / label / family)
        new_directory(args.dest, build_all)
    elif args.action == "oracle":
        new_directory(args.dest, lambda out: oracle(args.label, args.family, out))
        print(json.dumps({"score": 100, "pass": True, "reward": str(args.dest / "reward.json")}))
    elif args.action == "audit":
        subprocess.run([sys.executable, "-B", SOURCE / "campaign.py", "audit"], check=True)
    else:
        subprocess.run([sys.executable, "-B", SOURCE / "consequences.py", "--format", "json", "--require-complete"], check=True)


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        sys.exit(exc.returncode)
    except (ValueError, OSError) as exc:
        sys.exit(str(exc))
