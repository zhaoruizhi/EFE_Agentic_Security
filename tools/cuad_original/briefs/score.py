"""Print only the 0–100 score for one English contract review PDF."""
import argparse
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.path.append(str(Path(__file__).resolve().parents[2]))
if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task",help="Retained task ID such as CUAD-ORIGINAL-04, or its directory slug.")
    parser.add_argument("pdf",type=Path)
    args=parser.parse_args()
    from cuad_original.selection import TASKS_ROOT, retained_tasks
    task, = retained_tasks(TASKS_ROOT, "cuad-brief-v2", args.task)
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
