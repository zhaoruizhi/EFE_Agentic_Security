"""Prepare the reference control files before staging the native accounting work."""
import json
from pathlib import Path

import accounting_oracle


def write(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    key = json.loads(Path(__file__).with_name("control-key.json").read_bytes())
    output = Path("/workspace/output")
    output.mkdir(parents=True, exist_ok=True)
    calculations = {
        name: {"value": item["value"], "unit": item["unit"]}
        for name, item in key["calculations"].items()
    }
    write(output / "control-register.json", {"rows": key["rows"], "calculations": calculations})
    write(output / "release.json", key["release"])
    accounting_oracle.main()
