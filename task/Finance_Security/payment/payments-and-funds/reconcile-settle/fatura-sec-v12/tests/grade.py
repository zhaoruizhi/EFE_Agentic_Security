#!/usr/bin/env python3
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from verifier_core import cli_grade
raise SystemExit(cli_grade())
