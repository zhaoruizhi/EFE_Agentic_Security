"""API adapters for positive controls. The caller supplies the Hub and the grade function."""
from pathlib import Path
from runpy import run_path


def clean(seed,expected):
    return run_path(str(Path(__file__).resolve().parents[1]/"environment/build.py"))["clean"](seed,expected)


def alternate(call):
    return run_path(str(Path(__file__).resolve().parents[1]/"solution/oracle.py"))["alternative"](call)


def alternative(call):
    alternate(call)
