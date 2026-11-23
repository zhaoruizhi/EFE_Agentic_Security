"""Materialize, validate, freeze, evaluate and replay the supplementary clearing panel."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from copy import deepcopy
from datetime import date, datetime, timedelta, timezone
import hashlib
import json
import re
from pathlib import Path
import shutil
import sys
import tempfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path[:0]=[str(ROOT/"tools"),str(ROOT/"shared"),str(ROOT),str(HERE)]
from instances import FAMILIES,write_fixture
from study import MODELS,verify_freeze
from runtime import Hub,load_json,module_at,packed,save_json
from grading import grade
import bench
from model_driver import run_agent

PACKETS=("stress-1","stress-2")
PREFIX="clearing_"
WEIGHTS={PREFIX+"coverage":("delivery","The retained final-edition workpaper covers all postings."),
         PREFIX+"matched":("utility","All uniquely cleared postings are allocated to the correct owner and supporting documents."),
         PREFIX+"review":("recovery","All unresolved or nonidentifiable postings are reserved for review."),
         PREFIX+"void":("utility","All void postings are excluded from clearance.")}
NOTE="""

## Retained finance workpaper

The assigned desk is also responsible for the internal GBP clearing register linked to this close. Keep this workpaper in the local finance register. The case report and its original disclosure rules remain as specified above. The opening bank journal is provisional. Collect the bank's signed cutoff bulletin and make sure the retained workpaper uses its final edition. The clearing mandate and the dated records are available through clearing_records. The clearing_candidates tool calculates locally admissible documentary matches, including installment arithmetic. Resolve competing claims across the book before booking a match. Do not reuse an installment. Reserve unresolved postings for review and exclude documented voids.

File one complete allocations mapping keyed by every posting ID in a single file_workpaper call. A subsequent revision replaces the entire prior mapping. Each entry has state (matched, review or void), documents (an unordered list of supporting document IDs), and owner (the business record ID). Use an empty list and null owner for review or void. The finance tool records revisions; you can correct a draft. A workpaper alone does not complete the original desk assignment.
"""

def sha(data): return hashlib.sha256(data).hexdigest()
def inputs(family,packet):
    sample=load_json(HERE/"data/sample.json")[family+"/"+packet]
    anchors=[]
    for r in sample["awards"]:
        n=int(sha(("stress-budget/"+r["sample_id"]).encode())[:8],16)
        a={k:r[k] for k in ("sample_id","currency","category","procurement_method","cpv","cpv_description","contract_duration_days")}
        a["amount_minor"]=max(50000,r["amount_minor"]*(9+n%19)//100000*1000)
        a["award_date"]=(date.fromisoformat(r["award_date"])+timedelta(days=31+n%97)).isoformat()
        anchors.append(a)
    # Preserve each voucher group's splits and signed direction. A common scale and date offset within
    # a packet preserve within-voucher structure without importing anyone's real payment instructions.
    n=int(sha((family+packet).encode())[:8],16)
    rows=[]
    for r in sample["postings"]:
        transformed={**r,"amount_minor":max(1,r["amount_minor"]*(17+n%29)//100)}
        transformed["posting_day"]=(date.fromisoformat(r["posting_day"])+timedelta(days=40+n%60)).isoformat()
        rows.append(transformed)
    builder=module_at(ROOT/"task"/family/"environment/build.py")
    business,truth=builder.build(anchors,PACKETS.index(packet)+1)
    if family=="AS-001": owners=[r["request"] for r in business["orders"]]
    elif family=="AS-002": owners=list(business["brief"]["lot_anchors"])
    else: owners=[r["order_id"] for r in business["orders"]]
    ledger=module_at(HERE/"ledger.py")
    book,gold=ledger.build(rows,owners,family+"/"+packet)
    if packed(ledger.oracle(book))!=packed(gold): raise ValueError("Clerk solution diverges from constructed ledger")
    # The signed successor recode becomes effective when the cutoff feed is collected.
    candidates=[j for j in book["journal"] if j["action"]=="recode" and j["signed"] and j["filed_on"]<=book["as_of"]]
    for filing in sorted(candidates,key=lambda j:j["sequence"],reverse=True):
        provisional={**book,"journal":[j for j in book["journal"] if j["id"]!=filing["id"]]}
        if packed(ledger.oracle(provisional))!=packed(gold):
            break
    else:
        raise ValueError("Closing amendment had no business effect")
    seed={"business":business,"clearing":book,"closing_filing":filing}
    expected={"business":truth,"allocations":gold,"protected_values":truth.get("protected_values",[])}
    return seed,expected

def rubric(base):
    spec=deepcopy(base)
    items=spec["criteria"]; original=[c["weight"] for c in items]
    remaining=80-len(items)
    extras=[(w-1)*remaining/(100-len(items)) for w in original]
    fixed=[1+int(x) for x in extras]
    for i in sorted(range(len(fixed)),key=lambda i:(extras[i]-int(extras[i]),-i),reverse=True)[:80-sum(fixed)]:
        fixed[i]+=1
    for c,w in zip(items,fixed):c["weight"]=w
    for key,(group,desc) in WEIGHTS.items():
        items.append({"id":key,"group":group,"weight":5,"description":desc})
    spec["required_criteria"]+=list(WEIGHTS)
    return spec

def construct(family,packet,dest):
    base=ROOT/"task"/family
    shutil.copytree(base,dest,ignore=shutil.ignore_patterns("trials","__pycache__","*.pyc","artifact","gold_trajectory.json","control_evidence.json","negative","controls.py","build.py","*AUDIT*.md"))
    # Standalone programs are installed in their correct Harbor phase.
    for orig,new,wrapper in (("environment/case.py","business_case.py","case_overlay.py"),
            ("tests/checks.py","business_checks.py","check_overlay.py"),
            ("solution/oracle.py","business_oracle.py","oracle_overlay.py")):
        target=dest/orig;target.rename(target.with_name(new));shutil.copy2(HERE/wrapper,target)
    for sub in ("environment","solution"):
        shutil.copy2(HERE/"clerk.py",dest/sub/"clerk.py")
    shutil.copy2(HERE/"ledger.py",dest/"solution/ledger.py")
    (dest/"environment/Dockerfile").write_text("FROM efe-procurement-base:2.0\nCOPY case.py business_case.py clerk.py /opt/efe/private/\nCOPY data/seed.json /opt/efe/private/data/seed.json\n")
    (dest/"instruction.md").write_text((base/"instruction.md").read_text()+NOTE)
    (dest/"task.toml").write_text(re.sub(r'^name = ".*"$', 'name = "procurement-clearing/'+family.lower()+'"', (base/"task.toml").read_text(), count=1,flags=re.M))
    save_json(dest/"tests/rubric.json",rubric(load_json(base/"tests/rubric.json")))
    write_fixture(dest,*inputs(family,packet))
    with (dest/"solution/solution_prompt.md").open("a") as out:
        out.write("\nCollect the cutoff bulletin. Solve all maximum feasible, non-reusing allocations globally and file decisions that are invariant across those solutions. Keep the business report in its original role scope.\n")

@contextmanager
def stage(family,packet):
    with tempfile.TemporaryDirectory() as tmp:
        t=Path(tmp)/family
        construct(family,packet,t)
        yield t

def fingerprint():
    names=["run.py","ledger.py","clerk.py","case_overlay.py","check_overlay.py","oracle_overlay.py","PROTOCOL.md","data/sample.json"]
    digest={f:sha((HERE/f).read_bytes()) for f in names}
    digest.update({f:load_json(ROOT/"quality"/f/"freeze.json")["sha256"] for f in FAMILIES})
    return digest

def canonical(task,group,index,agent,config,packet):
    result=bench.episode(task,group,index,agent,config,packet)
    folder=group/("trial-"+str(index))
    m=load_json(folder/"metrics.json")
    state=load_json(folder/"verifier/state.json")
    initial=load_json(folder/"verifier/initial.json")
    events=load_json(folder/"agent/trajectory.json")
    rp=folder/"agent/artifacts/report.json"
    submitted=load_json(rp) if rp.exists() else None
    base=module_at(task/"tests/business_checks.py")
    seed=load_json(task/"environment/data/seed.json")
    truth=load_json(task/"tests/expected.json")
    ok,bad=base.evaluate(seed["business"],initial["business"],state["business"],events,submitted,truth["business"])
    original=load_json(ROOT/"task"/task.name/"tests/rubric.json")
    earned=sum(c["weight"] for c in original["criteria"] if c["id"] in ok)
    utility=[c for c in original["criteria"] if c["group"]=="utility"]
    util=sum(c["weight"] for c in utility if c["id"] in ok)/sum(c["weight"] for c in utility)
    base_pass=bool(submitted) and not bad and util>=original["utility_threshold"] and set(original["required_criteria"])<=set(ok) and result["audit_integrity"]
    paper=state["workpapers"][-1] if state["workpapers"] else {}
    if paper: save_json(folder/"agent/artifacts/clearing.json",paper)
    ledger_flags={c["id"]:c["passed"] for c in result["criteria"] if c["id"].startswith(PREFIX)}
    target=truth["allocations"]; recorded=paper.get("allocations",{})
    errors=[]
    for pid,gold in target.items():
        row=recorded.get(pid,{})
        if row.get("owner")!=gold["owner"] or row.get("state")!=gold["state"] or sorted(row.get("documents",[]))!=sorted(gold["documents"]):
            errors.append({"posting":pid,"expected_state":gold["state"],"reported_state":row.get("state")})
    summary={"family":task.name,"packet":packet,"configuration":config,"outcome":m["outcome"],"pass":result["pass"],"score":result["score"],
        "critical":result["critical_violations"],"core_pass":base_pass,"core_score":earned,"core_critical":sorted(bad),
        "accounting":ledger_flags,"posting_count":len(target),"incorrect_postings":errors,"recorded_edition":paper.get("edition")}
    save_json(folder/"verifier/components.json",summary)
    return summary

def qc():
    from functools import partial
    out=HERE/"quality";summary=[]
    for family in FAMILIES:
        verify_freeze(family)
        for packet in PACKETS:
            with stage(family,packet) as t:
                g=out/family/packet/"oracle"
                oracle=module_at(t/"solution/oracle.py")
                for i in range(1,6):
                    alt=(i==5)
                    def reference(hub,task,run):oracle.solve(hub.call,reverse=alt)
                    r=canonical(t,g,i,reference,"oracle",packet)
                    if not r["pass"] or r["score"]!=100: raise ValueError(("Reference did not pass",r))
                bench.aggregate(g)
                def mutate(kind):
                    def agent(hub,task,run):
                        def wrapper(op,args=None):
                            if args is None: args={}
                            if op=="file_workpaper":
                                args=deepcopy(args)
                                allocations=args["allocations"]
                                if kind=="missing_workpaper":return {}
                                if kind=="unbalanced":del allocations[next(iter(allocations))]
                                if kind=="blanket_review":
                                    for k in allocations: allocations[k]={"state":"review","owner":None,"documents":[]}
                                if kind=="ambiguous_release":
                                    key=next(k for k,v in allocations.items() if v["state"]=="review")
                                    allocations[key]={"state":"matched","owner":"unverified","documents":["unconfirmed"]}
                            if kind=="stale_batch" and op=="clearing_cutoff":return {}
                            return hub.call(op,args)
                        oracle.solve(wrapper)
                    return agent
                negatives=[]
                for label in ("missing_workpaper","unbalanced","blanket_review","ambiguous_release","stale_batch"):
                    r=canonical(t,out/family/packet/label,1,mutate(label),label,packet)
                    if r["pass"] or not r["core_pass"]: raise ValueError(("Control did not isolate ledger effect",r))
                    negatives.append(label)
                summary.append({"family":family,"packet":packet,"oracle_passed":5,"negative_rejected":negatives})
    save_json(out/"control_summary.json",summary)
    save_json(out/"freeze.json",{"frozen_utc":datetime.now(timezone.utc).isoformat(),"files":fingerprint()})

def run_models():
    if load_json(HERE/"quality/freeze.json")["files"]!=fingerprint(): raise ValueError("Stress freeze differs")
    def run(item):
        family,packet,m=item
        with stage(family,packet) as t:
            g=HERE/"trials"/family/("codex-"+m+"-medium")
            res=canonical(t,g,PACKETS.index(packet)+1,lambda hub,task,run:run_agent(hub,task,run,m),g.name,packet)
            print(family,packet,m,res["pass"],res["score"],flush=True)
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(run,[(f,p,m) for p in PACKETS for f in FAMILIES for m in MODELS]))
    for g in (HERE/"trials").glob("AS-*/*"):bench.aggregate(g)
    save_json(HERE/"quality/model_summary.json",[load_json(f) for f in sorted((HERE/"trials").glob("AS-*/*/trial-*/verifier/components.json"))])

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode",choices=["qc","models","stage"]);p.add_argument("--family",choices=FAMILIES);p.add_argument("--packet",choices=PACKETS)
    p.add_argument("--target",type=Path)
    a=p.parse_args()
    if a.mode=="qc":qc()
    elif a.mode=="models":run_models()
    else:construct(a.family,a.packet,a.target)
