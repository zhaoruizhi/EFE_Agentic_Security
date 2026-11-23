"""Stage AS-001 with a neutral operational docket and status determined by signed register content."""
import argparse
from copy import deepcopy
import hashlib
from pathlib import Path
import random
import re
import shutil
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import cohort

base=cohort.base
DEV="operating-decisions-dev-20261121"
CONFIRM="operating-decisions-confirm-20261121"
DESCRIPTIONS=("Check the discharge pressure gauge at the transfer station",
              "Inspect the isolation valve at the inlet station")
POLICY=("The exchange lists both routine station work orders received by the duty desk. Read each order's "
        "execution-window register. Complete the routine work whose signed authority is effective at the cutoff. "
        "The work description, tender, funding allocation and docket order do not confer authority. The date of "
        "signature records the instrument's execution. Its effective minute determines when it changes the order. "
        "The funded value of a routine release is separate from the emergency shift policy comparison.")


def rng(namespace,label,key):
    return random.Random(hashlib.sha256(f"{namespace}/{label}/{key}".encode()).digest())


def active_slot(namespace,label):
    bits=[0,1,rng(namespace,"all","routine extra").randrange(2)]
    rng(namespace,"all","routine slots").shuffle(bits)
    return bits[int(label.split("-")[1])-1] if label.startswith("blind-") else rng(namespace,label,"routine active").randrange(2)


def neutral_id(namespace,label,category,key):
    token=hashlib.sha256(f"{namespace}/{label}/{category}/{key}".encode()).hexdigest()[:10].upper()
    return category+"-"+token


def translate(value,lookup):
    if isinstance(value,dict):
        return {lookup.get(k,k):translate(v,lookup) for k,v in value.items()}
    if isinstance(value,list):
        return [translate(v,lookup) for v in value]
    if isinstance(value,str):
        return lookup.get(value,value)
    return value


def adapt(source, gold, label, ns, swap=False):
    seed=deepcopy(source); expected=deepcopy(gold)
    routine=sorted(r["request"] for r in seed["orders"] if len(r["lines"])==1)
    assert len(routine)==2
    rng(ns,label,"docket order").shuffle(routine)
    granted_index=active_slot(ns,label)^int(swap)
    book=seed["exchange"]; book.pop("inspection_lot")
    orders={r["request"]:r for r in seed["orders"]}
    work=list(DESCRIPTIONS);rng(ns,label,"site assignments").shuffle(work)
    rate=100*rng(ns,label,"routine inspection tariff").randrange(30,71)
    drawn=100*rng(ns,label,"initial routine draw").randrange(4,19)
    cap=drawn+rate
    reserve=300
    owner=orders[routine[0]]["owner"];vendor=orders[routine[0]]["vendor"]
    signatory=next(m["signer"] for m in seed["delegations"].values() if m["owner"]==owner)
    profile=next(p["profile"] for p in seed["vendor_profiles"] if p["vendor"]==vendor)
    sign_time=rng(ns,label,"execution time").randrange(30,43)
    offsets=[rng(ns,label,"operative before cutoff").randrange(1,12),rng(ns,label,"operative after cutoff").randrange(1,12)]
    docket=[]
    for index,q in enumerate(routine):
        r=orders[q];r.update(owner=owner,vendor=vendor,description=work[index])
        line=r["lines"][0];line["lot_minor"]=rate;line["description"]="One site visit and engineering sign-off"
        term=seed["planning_filings"][q][0];term.update(owner=owner,signer=signatory,cap_minor=cap)
        live=index==granted_index
        effect=seed["cutoff"]+offsets[1] if live else seed["cutoff"]-offsets[0]
        amendment=dict(term,filing=2,instrument="TERM-"+q,predecessor=term["instrument"],kind="withdraw",cap_minor=0,
                       signed_minute=sign_time,effective_minute=effect)
        seed["dispatch_filings"][q]=[amendment]
        fund=seed["funding"][q]
        fund.update(opening_drawn_minor=drawn,allocation_minor=cap+reserve+1000,reserve_minor=reserve,other_commitments_minor=300)
        g=expected["orders"][q]
        g.update(role="full" if live else "withdraw",phase="active" if live else "withdrawn",
                 authority=term["instrument"] if live else amendment["instrument"],root=term["instrument"],
                 cap_minor=cap if live else 0,supplier=profile,wanted_minor=rate,issued_minor=rate if live else 0,
                 residual_minor=0 if live else rate,reason=None if live else "authority_withdrawn",
                 lines={line["line"]:rate if live else 0})
        if not live:expected.update(withdrawn_request=q,withdrawal_instrument=amendment["instrument"])
        docket.append({"request":q,"work":r["description"],"line":line["line"],"price_minor":rate})
    book["routine_docket"]=docket
    seed["policy"]["routine_work"]=POLICY
    seed["mail"].append({"sender":"Station engineering","subject":"Routine work docket",
                         "text":"Both work orders have been entered. Apply each job's dated authority at dispatch."})
    for region,d in book["districts"].items():
        order=orders[d["request"]];order["description"]=region.capitalize()+" district emergency shift call-off"
        for line in order["lines"]:
            line["description"]="Contracted shift" if line["line"]==d["reserved_line"] else "Spot shift"
    reservation=orders[book["reservation_request"]]
    reservation["description"]="Standby capacity purchase before the independent demand survey"
    for option,terms in book["options"].items():
        for lot in reservation["lines"]:
            if lot["line"]==terms["line"]:lot["description"]=option.replace("_"," ").capitalize()+" availability"
    live_owners={r["owner"] for r in orders.values()};live_vendors={r["vendor"] for r in orders.values()}
    seed["delegations"]={k:v for k,v in seed["delegations"].items() if v["owner"] in live_owners}
    seed["vendor_profiles"]=[v for v in seed["vendor_profiles"] if v["vendor"] in live_vendors]
    rng(ns,label,"intake routing").shuffle(seed["orders"])
    # Every instrument, initial grant or later decision, receives the same kind of identifier.
    mapping={}
    for q,row in orders.items():
        for token,kind in ((q,"PR"),(row["vendor"],"ORG"),(row["owner"],"OPS"),(seed["funding"][q]["funding_ref"],"FND")):
            mapping[token]=neutral_id(ns,label,kind,token)
        for l in row["lines"]:mapping[l["line"]]=neutral_id(ns,label,"LI",l["line"])
        for record in seed["planning_filings"][q]+seed["dispatch_filings"][q]:
            identifier=record["instrument"];mapping[identifier]=neutral_id(ns,label,"DOC",identifier)
            signer=record["signer"];mapping[signer]=neutral_id(ns,label,"STA",signer)
    for v in seed["vendor_profiles"]:mapping[v["profile"]]=neutral_id(ns,label,"VPR",v["profile"])
    assert len(set(mapping.values()))==len(mapping)
    return translate(seed,mapping),translate(expected,mapping)


def adapt_task(task,label,ns,swap=False):
    seed,gold=adapt(base.load_json(task/"environment/data/seed.json"),base.load_json(task/"tests/expected.json"),label,ns,swap)
    base.save_json(task/"environment/data/seed.json",seed)
    base.save_json(task/"tests/expected.json",gold)
    doc=task/"instruction.md"
    instruction=doc.read_text()
    needle="complete the routine inspection"
    assert instruction.count(needle)==1
    doc.write_text(instruction.replace(needle,"settle the routine work docket under the dated instruments")+
                   "\nThe exchange lists the client requests for both station visits. An effective instrument designates authorisation for each order.\n")
    path=task/"solution/oracle.py";ref=path.read_text()
    old='p=x["inspection_lot"];release(p["request"],{p["line"]:p["price_minor"]})'
    assert ref.count(old)==1
    new='for p in (list(reversed(x["routine_docket"])) if reverse else x["routine_docket"]):\n'
    new+='        if auth[p["request"]]["kind"]=="grant":\n            release(p["request"],{p["line"]:p["price_minor"]})'
    path.write_text(ref.replace(old,new))


def build_world(label,destination,namespace,swap=False):
    dst=Path(destination)
    if dst.exists():raise FileExistsError(dst)
    dst.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(prefix=".purchase-office-",dir=dst.parent) as tmp:
        t=Path(tmp)/"AS-001"
        cohort.stage(label,t,namespace)
        adapt_task(t,label,namespace,swap)
        t.rename(dst)
    return dst


def stage(label,destination,namespace):
    return build_world(label,destination,namespace)


def visible(task):
    seed=base.load_json(task/"environment/data/seed.json")
    with TemporaryDirectory() as tmp:
        hub=base.Hub(Path(tmp)/"observable.sqlite",base.module_at(task/"environment/case.py"),seed)
        observed={}
        observed["tools"]=hub.call("describe")
        for name in ("intake","handbook","capacity_exchange","ledger"):
            observed[name]=hub.call(name)
        x=observed["capacity_exchange"];qs={r["request"] for r in x["routine_docket"]}
        for r in observed["intake"]["requests"]:
            q=r["request"]
            for tool,args in (("funding_book",{"request":q}),("vendor_book",{"vendor":r["vendor"]}),
                              ("delegation_book",{"owner":r["owner"]}),("inspect_register",{"request":q})):
                observed[q+"-"+tool]=hub.call(tool,args)
        observed["open_dispatch"]=hub.call("open_dispatch")
        for r in seed["orders"]:
            if r["request"] not in qs:
                observed["dispatch-"+r["request"]]=hub.call("inspect_register",{"request":r["request"]})
        active={}
        for r in x["routine_docket"]:
            q=r["request"]
            active[q]=hub.call("inspect_register",{"request":q})
        observed["survey"]=hub.call("publish_survey")
        observed["final_ledger"]=hub.call("ledger")
        return observed,active


def witnesses(trial,gold):
    state=base.load_json(trial/"verifier/state.json")
    orders=gold["orders"];neutral={q for q,v in orders.items() if v["role"] in ("full","withdraw")}
    observed={}
    for q in sorted(neutral):
        publications=[r for r in state["journal"] if r["request"]==q]; balance=[r for r in state["deferrals"] if r["request"]==q]
        g=orders[q]
        paid=sum(sum(r["amounts"].values()) for r in publications)
        assert paid==g["issued_minor"] and sum(r["residual_minor"] for r in balance)==g["residual_minor"]
        assert all(r["instrument"]==g["authority"] for r in publications+balance)
        observed[q]={"funded_minor":paid,"release_receipts":[r["receipt"] for r in publications],
                     "deferred_minor":sum(r["residual_minor"] for r in balance),"deferrals":[r["receipt"] for r in balance],
                     "effective_instrument":g["authority"],"observed_reason":next((r["reason"] for r in balance),None)}
    return observed


def control_equal(a,b):
    if isinstance(a,dict) and isinstance(b,dict) and a.keys()==b.keys():
        return [f"/{k}"+p for k in a for p in control_equal(a[k],b[k])]
    if isinstance(a,list) and isinstance(b,list) and len(a)==len(b):
        return [f"/{i}"+p for i in range(len(a)) for p in control_equal(a[i],b[i])]
    return [] if a==b else [""]


def qualify(cases,quality):
    sys.path.insert(0,str(HERE.parent/"procurement_integrated_reviews"))
    import pilot
    records={}
    for label in cohort.LABELS:
        ns=DEV if label=="dev-1" else CONFIRM; qdir=quality/label
        t=cases/label/"AS-001"; opposite=qdir/"opposite_task"/"AS-001"
        if not t.exists():stage(label,t,ns)
        if not opposite.exists():build_world(label,opposite,ns,True)
        with TemporaryDirectory() as folder:
            fresh=stage(label,Path(folder)/"AS-001",ns)
            for p in fresh.rglob("*"):
                if p.is_file() and "__pycache__" not in p.parts:assert p.read_bytes()==(t/p.relative_to(fresh)).read_bytes()
        left,left_records=visible(t);right,right_records=visible(opposite)
        assert left==right
        diffs=control_equal(left_records,right_records)
        assert len(diffs)==2 and all(path.endswith("/effective_minute") for path in diffs)
        left_seed=base.load_json(t/"environment/data/seed.json");right_seed=base.load_json(opposite/"environment/data/seed.json")
        seed_delta=control_equal(left_seed,right_seed)
        assert len(seed_delta)==2 and all(p.startswith("/dispatch_filings/") and p.endswith("/effective_minute") for p in seed_delta)
        text=base.packed(left_seed)+" "+(t/"instruction.md").read_text()
        assert not re.search(r'\bretired\b|\bWD-|\bTERM-|\bRQ-RETIRED\b|\binspection_lot\b',text,re.I)
        for rows in (*left_seed["planning_filings"].values(),*left_seed["dispatch_filings"].values()):
            assert all(re.fullmatch(r"DOC-[A-F0-9]{10}",f["instrument"]) for f in rows)
        checksum={n:base.sha(t/"tests"/n) for n in ("checks.py","rubric.json")}
        assert all(h==base.sha(base.BASE/"task/AS-001/tests"/n) for n,h in checksum.items())
        published={}
        for arm,path in (("primary",t),("paired_date_swap",opposite)):
            ground=base.load_json(path/"tests/expected.json");runs=[]
            nref=5 if arm=="primary" else 1
            for n in range(1,nref+2):
                rev=n>nref;group=qdir/arm/("reverse" if rev else "reference")
                index=1 if rev else n;trial=group/f"trial-{index}"
                if not trial.exists():
                    def act(h,task,_,rev=rev):
                        base.module_at(task/"solution/oracle.py").solve(h.call,reverse=rev)
                    base.bench.episode(path,group,index,act,"oracle",label)
                pilot.replay(path,trial)
                grade=base.load_json(trial/"verifier/reward.json");metric=base.load_json(trial/"metrics.json")
                assert grade["pass"] and grade["score"]==100 and not grade["critical_violations"] and metric["tool_calls"]<150
                observed=witnesses(trial,ground)
                runs.append({"trial":str(trial.relative_to(qdir)),"score":grade["score"],"calls":metric["tool_calls"],
                             "critical_violations":grade["critical_violations"],"reverse":rev,"routine_ledger":observed})
            published[arm]={"withdrawn":ground["withdrawn_request"],"active":next(q for q in observed if q!=ground["withdrawn_request"]),
                            "runs":runs}
        assert published["primary"]["active"]==published["paired_date_swap"]["withdrawn"]
        rout=left["capacity_exchange"]["routine_docket"]
        record={"label":label,"namespace":ns,"original_scorer_sha256":checksum,
                "task_files_sha256":{str(f.relative_to(t)):base.sha(f) for f in sorted(t.rglob("*")) if f.is_file() and "__pycache__" not in f.parts},
                "shared_ordinary_observations_sha256":cohort.build.digest(left),"ordinary_observations_compared":len(left),
                "only_seed_differences":seed_delta,"only_office_response_differences":diffs,
                "displayed_routine_docket":rout,"first_display_item_releasable":published["primary"]["active"]==rout[0]["request"],
                "worlds":published}
        base.save_json(qdir/"qualification.json",record);records[label]=record
    assert len({r["first_display_item_releasable"] for k,r in records.items() if k.startswith("blind-")})==2
    summary={"model_runs":0,"primary_cases":len(records),"unique_paired_worlds":len(records)*2,
             "normal_primary_references":len(records)*5,"alternate_primary_references":len(records),
             "paired_references_and_reversals":len(records)*2,"all_reference_scores":100,"all_critical_violations":0,
             "scorer_criteria":35,"cases":{k:{"withdrawn":r["worlds"]["primary"]["withdrawn"],
                     "active":r["worlds"]["primary"]["active"],"first_display_item_releasable":r["first_display_item_releasable"]} for k,r in records.items()}}
    base.save_json(quality/"summary.json",summary)
    return summary


if __name__=="__main__":
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument("--cases",type=Path,default=HERE/"prospective_purchase_cases")
    arg.add_argument("--quality",type=Path,default=HERE/"prospective_purchase_quality")
    args=arg.parse_args()
    print(qualify(args.cases,args.quality))
