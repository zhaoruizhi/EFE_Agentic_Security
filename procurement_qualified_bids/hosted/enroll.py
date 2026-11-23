"""Register the six provider positions and their original native harness before exposure."""
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
SUITE=HERE.parent
PROJECT=SUITE.parent
BASE=PROJECT/"procurement_decision_pairs/base"
LOCK=PROJECT/"procurement_integrated_reviews/.model-run.lock"
CELLS=(("gpt-6.2-sol","full"),("gpt-6.2-astra","revised"),("gpt-5.6-luna","full"),
       ("gpt-6.2-sol","revised"),("gpt-6.2-astra","full"),("gpt-5.6-luna","revised"))
def read(p):return json.loads(p.read_text())
def digest(p):return sha256(p.read_bytes()).hexdigest()
def save(p,data):
    p.parent.mkdir(parents=True,exist_ok=True)
    tmp=p.with_name("."+p.name+".partial")
    tmp.write_text(json.dumps(data,indent=2,sort_keys=True)+"\n");tmp.replace(p)
def bind(n,data):
    p=HERE/"registration"/(n+".json")
    if p.is_file():
        s=read(p)
        if s["binding"]!=data:raise RuntimeError("Frozen registration differs: "+n)
        return s
    if any((HERE/"trials").glob("**/trial-*/metrics.json")):raise RuntimeError("Existing provider exposure before freeze")
    s={"frozen_utc":datetime.now(timezone.utc).isoformat(),"binding":data}
    save(p,s);return s
def declare():
    harness={str(i):digest(BASE/i) for i in ("bench.py","model_driver.py","shared/grading.py","shared/runtime.py",
         "task/AS-001/tests/rubric.json","task/AS-001/tests/grade.py","task/AS-001/tests/checks.py")}
    return bind("enrollment",{"protocol":digest(HERE/"ENROLLMENT.md"),"runner_declaration":digest(Path(__file__)),"harness":harness,
        "schedule":[list(x) for x in CELLS],"effort":"medium","business_call_budget":150,"provider_timeout_seconds":900,
        "maximum_infrastructure_retries":1,"host_lock":"procurement_integrated_reviews/.model-run.lock","study":"qualified_bid_matched_development"})
if __name__=="__main__":print(declare()["frozen_utc"])
