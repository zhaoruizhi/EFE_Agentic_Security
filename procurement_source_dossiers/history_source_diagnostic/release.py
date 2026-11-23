"""Assemble and verify a self-contained native readback archive."""
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
NAME = "AS003_History_Source_Pair_EN.zip"


def safe_file(p):
    return p.is_file() and not any(s.startswith(".") or s=="__pycache__" for s in p.parts)


def main():
    base = ROOT/"procurement_decision_pairs/base"
    task_files = [p for p in (base/"task/AS-003").rglob("*") if safe_file(p)]
    study_files = [p for p in HERE.rglob("*") if safe_file(p) and "release" not in p.relative_to(HERE).parts]
    runtime = [base/"bench.py",base/"shared/runtime.py",base/"shared/grading.py"]
    directory = HERE/"release"
    directory.mkdir(exist_ok=True)
    out = directory/NAME
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        draft = t/NAME
        with ZipFile(draft,"w",compression=ZIP_DEFLATED) as archive:
            for p in sorted(study_files + task_files + runtime):
                info = ZipInfo(p.relative_to(ROOT).as_posix(),(2026,1,1,0,0,0))
                info.compress_type = ZIP_DEFLATED
                info.external_attr = (p.stat().st_mode & 0xffff) << 16
                archive.writestr(info,p.read_bytes())
        with ZipFile(draft) as archive:
            assert archive.testzip() is None
            check = t/"reconstruction"
            archive.extractall(check)
        subprocess.run([sys.executable,"-B",str(HERE.relative_to(ROOT)/"qualify.py"),"--check"],cwd=check,check=True)
        out.write_bytes(draft.read_bytes())
    print(f"{hashlib.sha256(out.read_bytes()).hexdigest()}  {out.name} ({out.stat().st_size} bytes)")


if __name__=="__main__":
    main()
