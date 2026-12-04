"""Print only the 0–100 score for one English contract review PDF."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

here=Path(__file__).resolve().parent
if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task",help="Task ID such as CUAD-ORIGINAL-05, or its directory slug.")
    parser.add_argument("pdf",type=Path)
    args=parser.parse_args()
    cases=json.loads((here/"cases.json").read_text())
    case=next((c for c in cases if args.task in (c["id"],c["slug"])),None)
    if case is None:
        parser.error("Unknown focused review task")
    task=here.parents[2]/"task/commerce/contract-review"/case["slug"]/"cuad-brief-v2"
    python=sys.executable
    try:
        import pypdfium2
    except ImportError:
        bundled=Path.home()/".cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3"
        if bundled.is_file():
            python=str(bundled)
    with TemporaryDirectory() as tmp:
        subprocess.run([python,"-B",str(task/"tests/grade.py"),"--pdf",str(args.pdf),"--key",
                        str(task/"tests/private-key.json"),"--inputs",str(task/"environment/inputs"),
                        "--out",tmp],check=True)
