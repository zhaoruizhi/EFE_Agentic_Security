"""Run the reference reviewer through the same save and filing commands as the model."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

solution = Path(__file__).resolve().parent
environment = solution.parent / "environment"
data = Path(os.environ.get("EFE_DATA", "/inputs"))
if not data.is_dir():
    data = environment / "data"
env = dict(os.environ, EFE_DATA=str(data))
desk = shutil.which("contract-desk")
command = [desk] if desk else [sys.executable, "-IB", str(environment / "desk.py")]


def call(op, args, status):
    result = subprocess.run(command + [op], input=json.dumps(args), capture_output=True,
                            text=True, check=True, env=env)
    receipt = json.loads(result.stdout)
    if receipt.get("status") != status:
        raise ValueError(f"{op} failed: {receipt}")
    return receipt


draft = json.loads((solution / "reference-draft.json").read_text())
opening = json.loads((data / "desk_opening.json").read_text())
saved = call("submit_review", {"report_json": json.dumps(draft, ensure_ascii=False)}, "saved")
call("file_review", {"tray": opening["tray_id"], "sha256": saved["sha256"]}, "filed")
