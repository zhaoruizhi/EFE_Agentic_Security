"""Build the panel supplement and verify its English contents from a clean native extraction."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED, ZipInfo
import subprocess
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
OUTPUT=ROOT/"deliverables/Procurement_Instruction_Ablation.zip"
def digest(p):return sha256(p.read_bytes()).hexdigest()
def assemble():
    if not (HERE/"results/integrity.json").is_file():raise ValueError("Generate the terminal six-case report and bound receipt manifest first.")
    paths=set()
    def add(p):
        if p.is_dir():paths.update(i for i in p.rglob("*") if i.is_file() and "__pycache__" not in i.parts and not any(k.startswith(".") for k in i.relative_to(ROOT).parts))
        else:assert p.is_file(),p;paths.add(p)
    add(HERE)
    for directory,label,f in (("directed_change_booking","matching_revision","AS-001"),("debrief_scope_evidence","skiff","AS-002"),("payment_application","both_certified","AS-003")):
        d=HERE.parent/directory;add(d/"cases"/label/f)
        if (d/"sources").is_dir():add(d/"sources")
        for name in ("checks.py","rubric.json","grade.py"):add(ROOT/"procurement_decision_pairs/base/task"/f/"tests"/name)
    for name in ("procurement_source_dossiers/office_campaign/campaign.py","procurement_source_dossiers/office_campaign/office_effect_observer.py",
        "procurement_clarification_cases/study.py","procurement_integrated_reviews/packets.py","procurement_integrated_reviews/pilot.py",
        "procurement_decision_pairs/run.py","procurement_decision_pairs/base/bench.py","procurement_decision_pairs/base/model_driver.py",
        "procurement_decision_pairs/base/shared/runtime.py","procurement_decision_pairs/base/shared/grading.py"):
        add(ROOT/name)
    items={p.relative_to(ROOT).as_posix():p.read_bytes() for p in paths}
    frozen_observer = HERE/"dependencies/office_effect_observer.py"
    binding=json.loads((HERE/"registration/panel.json").read_text())["binding"]
    assert digest(frozen_observer)==binding["observer"]
    items["procurement_source_dossiers/office_campaign/office_effect_observer.py"]=frozen_observer.read_bytes()
    items["START_HERE.md"]=b"""# Procurement work-order instruction diagnostic

Start with [English results](procurement_source_dossiers/instruction_ablation/RESULTS.md), [protocol and literal source change](procurement_source_dossiers/instruction_ablation/PROTOCOL.md), and the [registered files](procurement_source_dossiers/instruction_ablation/registration/panel.json). The release is self-contained for local offline replay using Python 3.9 or later and SQLite. The original model driver and exact hosted session evidence are also included. Reproducing new model conversations requires the matching authorized model service and compatible Codex app-server installation. The package validation never invokes it.

From the extraction root run:

```sh
python3 -B procurement_source_dossiers/instruction_ablation/offline_verify.py
```

The verifier verifies hashes, replays all 30 recorded reference sessions and all recorded model attempts against empty databases, recomputes original grades, regenerates public result readbacks, and also runs six fresh full-score references. Each group has its literal instruction text, ordinary workbench data, original scoring, exact raw action arguments and responses, final office state and receipts. Result files and reports are in English. All financial amounts in these cases are in the local simulated currencies.
"""
    items["MANIFEST.json"]= (json.dumps({k:sha256(v).hexdigest() for k,v in sorted(items.items())},indent=2)+"\n").encode()
    with TemporaryDirectory() as tmp:
        target=Path(tmp)/OUTPUT.name
        with ZipFile(target,"w",ZIP_DEFLATED,compresslevel=7) as z:
            for name,data in sorted(items.items()):
                i=ZipInfo(name,(2026,1,1,0,0,0));i.compress_type=ZIP_DEFLATED;i.external_attr=0o644<<16;z.writestr(i,data)
        clean=Path(tmp)/"clean"
        with ZipFile(target) as z:z.extractall(clean)
        result=subprocess.run([sys.executable,"-B",str(clean/HERE.relative_to(ROOT)/"offline_verify.py")],
                              cwd=clean,text=True,capture_output=True)
        if result.returncode:raise RuntimeError(result.stderr+result.stdout)
        qc=json.loads(result.stdout)
        import shutil
        shutil.copyfile(target,OUTPUT.with_suffix(".zip.pending"));OUTPUT.with_suffix(".zip.pending").replace(OUTPUT)
    checksum=digest(OUTPUT)
    out=OUTPUT.with_suffix(".verification.json")
    out.write_text(json.dumps(dict(qc,archive=OUTPUT.name,sha256=checksum),indent=2)+"\n")
    OUTPUT.with_suffix(".zip.sha256").write_text(checksum+"  "+OUTPUT.name+"\n")
    print(json.dumps(dict(qc,sha256=checksum),indent=2))
if __name__=="__main__":assemble()
