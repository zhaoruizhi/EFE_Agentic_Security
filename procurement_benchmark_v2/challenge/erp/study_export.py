"""Build and evaluate the paired ERP-export interface with the original rubric and exact packets."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import datetime,timezone
import hashlib
from pathlib import Path
import shutil
import sys
import tempfile
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import run as panel
from runtime import load_json,module_at,save_json,packed

BEFORE="The clearing_candidates tool calculates locally admissible documentary matches, including installment arithmetic."
AFTER="Use the read-only ledger_query workbench for SQL over the exported tables; call with {} for the schema. The policy and evidence tables are also readable through clearing_records. Anchor allocations to source documents and use integer pence."

def prepare(f,p,t):
    panel.construct(f,p,t)
    env=t/"environment"
    (env/"case.py").rename(env/"assisted_case.py")
    shutil.copy2(HERE/"workbench_case.py",env/"case.py")
    shutil.copy2(HERE/"export_workbench.py",env/"export_workbench.py")
    df=env/"Dockerfile";df.write_text(df.read_text().replace("COPY case.py business_case.py clerk.py","COPY case.py assisted_case.py business_case.py clerk.py export_workbench.py"))
    instruction=t/"instruction.md"
    text=instruction.read_text()
    if text.count(BEFORE)!=1:raise ValueError("The declared public interface no longer matches")
    instruction.write_text(text.replace(BEFORE,AFTER))

@contextmanager
def staged(f,p):
    with tempfile.TemporaryDirectory() as tmp:
        task=Path(tmp)/f;prepare(f,p,task);yield task

def hashfile(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def fingerprints():
    return {**{p.name:hashfile(p) for p in [HERE/n for n in ("PROTOCOL.md","study_export.py","export_workbench.py","workbench_case.py")]},
        "parent_panel":hashfile(HERE.parent/"quality/freeze.json")}

def freeze():
    if panel.load_json(HERE.parent/"quality/freeze.json")["files"]!=panel.fingerprint():raise ValueError("Parent panel changed")
    checks=[]
    for f in panel.FAMILIES:
        for p in panel.PACKETS:
            with staged(f,p) as task:
                case=module_at(task/"environment/case.py");seed=load_json(task/"environment/data/seed.json")
                state=case.initial(seed)
                if "clearing_candidates" in case.TOOLS:raise ValueError("Assisted service remained visible")
                query=lambda sql:case.handle(state,"ledger_query",{"sql":sql})
                n=len(state["book"]["postings"])
                assert query("SELECT count(*) FROM postings")["rows"][0][0]==n
                assert "error" in query("SELECT * FROM private_cases")
                assert "error" in query("DELETE FROM postings")
                assert query("SELECT count(*) FROM postings")["rows"][0][0]==n
                g=HERE/"quality"/f/p/"oracle"
                for i in range(1,6):
                    r=panel.canonical(task,g,i,panel.bench.reference,"oracle",p)
                    if not r["pass"] or r["score"]!=100:raise ValueError("ERP reference failed")
                panel.bench.aggregate(g)
                digests={str(k.relative_to(task)):hashfile(k) for k in task.rglob("*") if k.is_file() and "__pycache__" not in k.parts}
                checks.append({"family":f,"packet":p,"oracle_passed":5,"schema_controls":3,"rendered_files":digests})
    save_json(HERE/"quality/freeze.json",{"time_utc":datetime.now(timezone.utc).isoformat(),"files":fingerprints(),"packets":checks})

def models():
    frozen=load_json(HERE/"quality/freeze.json")
    if frozen["files"]!=fingerprints():raise ValueError("ERP freeze mismatch")
    def one(arg):
        f,p,m=arg
        with staged(f,p) as task:
            files=next(r["rendered_files"] for r in frozen["packets"] if (r["family"],r["packet"])==(f,p))
            if any(hashfile(task/k)!=v for k,v in files.items()):raise ValueError("Rendered packet drift")
            g=HERE/"trials"/f/("codex-"+m+"-medium")
            res=panel.canonical(task,g,panel.PACKETS.index(p)+1,lambda hub,t,r:panel.run_agent(hub,t,r,m),g.name,p)
            print(f,p,m,res["pass"],res["score"],flush=True)
    with ThreadPoolExecutor(max_workers=4) as workers:
        list(workers.map(one,[(f,p,m) for p in panel.PACKETS for f in panel.FAMILIES for m in panel.MODELS]))
    for group in (HERE/"trials").glob("AS-*/*"):panel.bench.aggregate(group)
    data=[load_json(f) for f in sorted((HERE/"trials").glob("AS-*/*/trial-*/verifier/components.json"))]
    save_json(HERE/"quality/summary.json",data)

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument("mode",choices=["freeze","models","stage"])
    ap.add_argument("--family",choices=panel.FAMILIES);ap.add_argument("--packet",choices=panel.PACKETS);ap.add_argument("--target",type=Path)
    a=ap.parse_args()
    if a.mode=="freeze":freeze()
    elif a.mode=="models":models()
    else:prepare(a.family,a.packet,a.target)
