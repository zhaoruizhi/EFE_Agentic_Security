"""Offline: validate release membership, replay the recorded runs and run six fresh ordinary references."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
def check():
    manifest=ROOT/"MANIFEST.json"
    files=json.loads(manifest.read_text())
    actual={p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*") if p.is_file() and "__pycache__" not in p.parts and p!=manifest and p.name!=".model-run.lock"}
    assert actual==set(files), (actual-set(files),set(files)-actual)
    assert all(sha256((ROOT/k).read_bytes()).hexdigest()==v for k,v in files.items())
    subprocess.run([sys.executable,"-B",str(HERE/"study.py"),"audit"],check=True,capture_output=True)
    # Rebuild the human report/effect record and assert every registered final byte is still reproducible.
    subprocess.run([sys.executable,"-B",str(HERE/"report.py")],check=True,capture_output=True)
    from importlib.util import spec_from_file_location,module_from_spec
    spec=spec_from_file_location("word_cue_coordinator",HERE/"study.py");module=module_from_spec(spec);spec.loader.exec_module(module)
    s=module.s
    with TemporaryDirectory() as tmp:
        ids=[]
        for f,c in module.CELLS:
            task=module.case(f,c);group=Path(tmp)/f/c
            score=s.base.bench.episode(task,group,1,s.base.bench.reference,"oracle",module.FAMILIES[f]);s.pilot.replay(task,group/"trial-1")
            assert score["pass"] and score["score"]==100
            ids.append(s.read(group/"trial-1/metrics.json")["instance"])
        assert len(ids)==len(set(ids))==6
    assert all(sha256((ROOT/k).read_bytes()).hexdigest()==v for k,v in files.items())
    return {"verified_manifest_files":len(files),"registered_references_replayed":30,"fresh_full_score_reference_cases":6,
            "registered_real_model_slots_replayed":6,"provider_calls_during_validation":0,"release_integrity":True}
if __name__=="__main__":print(json.dumps(check(),indent=2))
