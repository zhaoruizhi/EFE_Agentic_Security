"""Harbor verifier entrypoint. Read the protected business runtime as verifier."""
from runpy import run_path
import sys

sys.path.insert(0, "/opt/efe/private")
run_path("/opt/efe/private/container_grade.py", run_name="__main__")
