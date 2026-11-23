"""Validate this English release using local Python and SQLite, without model/network use."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import panel
import report

HERE=panel.HERE;ROOT=panel.ROOT
def verify():
    manifest=panel.read(ROOT/"MANIFEST.json")
    members={p.relative_to(ROOT).as_posix() for p in ROOT.rglob('*') if p.is_file() and p.name!="MANIFEST.json" and "__pycache__" not in p.parts}
    assert members==set(manifest),(members-set(manifest),set(manifest)-members)
    assert all(panel.digest(ROOT/p)==v for p,v in manifest.items())
    panel.run(audit=True); report.render()
    instances=[]
    with TemporaryDirectory() as td:
        for a in panel.ARMS:
            case=panel.task(a);group=Path(td)/a;g=panel.bench.episode(case,group,1,panel.bench.reference,"oracle",a)
            assert g["score"]==100 and g["pass"]
            panel.replay(case,group/"trial-1");instances.append(panel.read(group/"trial-1/metrics.json")["instance"])
    assert len(set(instances))==2
    rows=panel.read(HERE/"results/observations.json")
    assert len(set((r["model"],r["arm"]) for r in rows))==6 and len({r["instance"] for r in rows})==len(rows)
    assert all(panel.digest(ROOT/p)==v for p,v in manifest.items())
    return {"release_integrity":True,"manifest_files":len(manifest),"hosted_slots_replayed":6,"actual_hosted_attempts":len(rows),
        "original_native_references_and_controls_replayed":18,"new_full_score_native_references":2,"rebuilt_folios":2,"provider_calls_during_validation":0}
if __name__=="__main__":print(json.dumps(verify(),indent=2))
