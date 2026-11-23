"""Rebind paths to canonical trial locations and rerun the original frozen analysis."""
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_text())


def verify_effects(index, enrollment):
    with tempfile.TemporaryDirectory() as work:
        top = Path(work)
        (top/"results").mkdir()
        (top/"results/observations.json").symlink_to(ROOT/"registered/observations.json")
        for row in index:
            original = top/row["source"]
            original.parent.mkdir(parents=True, exist_ok=True)
            original.symlink_to(ROOT/row["archived"],target_is_directory=True)
        rows = enrollment["cells"]
        families = enrollment["families"]
        panel = SimpleNamespace(HERE=top,TOP=top,READ=read,FAMILIES=families,MODELS=list(dict.fromkeys(r[0] for r in rows)),
                                case=lambda family: ROOT/"task"/family,enrollment=lambda:[tuple(r) for r in rows])
        sys.modules["panel"] = panel
        sys.path.insert(0,str(ROOT/"registered"))
        spec = importlib.util.spec_from_file_location("frozen_analysis", ROOT/"registered/report.py")
        report = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(report)
        result = report.summarize()
        assert result == read(ROOT/"registered/EFFECTS.json")
        rendered = report.markdown(result)
        for row in index:
            rendered = rendered.replace("("+row["source"]+"/","("+row["archived"]+"/")
        assert rendered == (ROOT/"RESULTS.md").read_text()
