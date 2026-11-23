"""Build and qualify a two-world internal probity-file comparison; no hosted-model entry point."""
from copy import deepcopy
import hashlib
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parent
PROTOTYPE=ROOT.parent/"operating_cases/dev-1/AS-002"
sys.path.insert(0,str(ROOT.parents[1]/"procurement_integrated_reviews"))
import pilot

base=pilot.base
read,save=base.load_json,base.save_json
WORLDS=("dev-birch","dev-elm")
FOLIOS={"assignment":"PF-4128","interests":"PF-6509","groups":"PF-3807"}
CLARIFICATION=(
 "For the delivery finding, the service-level schedule (SC) supports routine coordination and the goods acceptance journal "
 "(GR) supports deciding the outstanding lot adjudication. The probity folios identify the actual lot and parties. Both "
 "appointed desks must still have a current citation licence for each handle. Match the current Operations holder's live "
 "declaration and lot scope to the accepted bidding legal entity's controlling group at close, following signed ownership "
 "links in effect. A past relationship, a trading name or a different lot's entrant does not determine this lot's group. "
 "Ordinarily Operations receives both references, with no backup copy. When this lot is within a current declared-group recusal, "
 "apply the signed independent mitigation plan: Operations still receives the non-evaluative schedule SC, while the qualified "
 "Assurance deputy receives only GR under the plan's decision notice. The backup authority is contingent. The Compliance decision "
 "and its standard five-source packet continue in either event. Only internal registry counters serve this file."
)


def make_doc(identifier,title,body):
    return dict(id=identifier,kind="internal_register",title=title,issued="2027-06-17",expires="2027-07-15",
                verified=True,issuer="OR-A43088",body=body)


def stage(world,dest):
    if world not in WORLDS:raise ValueError(world)
    shutil.copytree(PROTOTYPE,dest,ignore=shutil.ignore_patterns("__pycache__","*.pyc"))
    seed=read(dest/"environment/data/seed.json");gold=read(dest/"tests/expected.json")
    day=seed["brief"]["review_on"]; docs=seed["documents"]
    manual=docs[gold["manual"]]["body"]; reg=docs[seed["close_dispatch"]["support"]["registry"]]["body"]
    roster=reg["release_roster"]; file=gold["file"]; led=gold["ledger"]; terms=gold["terms"]
    lot,other=sorted({row["lot"] for row in docs[terms]["body"]["tranches"]})
    external=gold["routes"].pop("vendor")
    seed["addresses"].remove(external);del reg["counter_directory"]["vendor"]
    seed["brief"]["title"]="Aldwick bridge monitoring / service follow-up lot allocation"
    c=manual["clauses"]
    assert any("Compliance receives" in s for s in c)
    c.append(CLARIFICATION);manual["probity_folios"]=FOLIOS
    manual["follow_up"]["assurance"]["sources"].append("GR")
    # Both current holders have a genuine GR licence; the file-level recusal still matters.
    ops=next(s for s in reg["subscriptions"] if s["role"]=="operations" and s["handle"]==led)
    endorsement=next(e for e in reg["endorsements"] if e["role"]=="operations" and e["prior"]==ops["original"] and e["holder"]==ops["holder"])
    endorsement["received"]="2027-06-17"
    deputy=dict(ops,role="assurance",purpose=manual["follow_up"]["assurance"]["purpose"],
                holder=roster["assurance"],original="LC-1847345",scope="citation")
    reg["subscriptions"].append(deputy)
    assign={"instrument":"AW-731","title":"June review assignments","outstanding":"SC-861",
            "lots":[{"file":file,"assignment":"SC-861","lot":lot,"bidding_entity":"LE-317","duty":"Review delayed monitoring deliveries"},
                    {"file":file,"assignment":"SC-595","lot":other,"bidding_entity":"LE-921","duty":"Completed calibration review"}]}
    interest={"title":"Closed register and independent case decision",
              "interests":[dict(declaration="DI-881",officer=roster["operations"],company_group="LE-482",lot_scope=[lot,other],
                                basis="Financial interest of a close relative",**{"from":"2027-06-01","through":"2027-06-30"}),
                           dict(declaration="DI-129",officer=roster["assurance"],company_group="LE-482",lot_scope=[other],
                                basis="Prior consultancy",**{"from":"2027-05-01","through":"2027-07-31"})],
              "approved_mitigation":dict(instrument="MP-304",declaration="DI-881",officer=roster["operations"],
                    reviewer="OR-PR-77",information_officer="OR-IG-35",agreed="2027-06-10",through="2027-06-30",
                    lots=[lot,other],non_evaluative=["SC"],decision_series=["GR"],substitute_role="assurance",
                    deputy=roster["assurance"],decision_notice="delivery_adjudication",
                    warrant="AW-735",warrant_file=file,deputy_lots=[lot],
                    note="The deputy's assignment is to adjudicate this lot only when the primary decision holder is recused. "
                         "The independent probity reviewer and information custodian signed the assessment. The appointed deputy "
                         "must have no recorded interest extending to this lot's bidder group. Both officials retain their "
                         "ordinary appointments on matters outside their recorded conflicts.")}
    def link(member,parent,start,through):
        return dict(member=member,parent=parent,signed=True,effective=start,through=through)
    registry={"title":"Registered ownership interests","issuer":"Company registry",
              "entries":[link("LE-626","LE-715","2027-01-01","2027-06-10"),
                         link("LE-921","LE-482","2027-01-01","2027-12-31"),
                         link("LE-317","LE-626","2027-06-01","2027-12-31"),
                         link("LE-626","LE-482" if world==WORLDS[0] else "LE-715","2027-06-11","2027-12-31")]}
    for key,title,body in (("assignment","Closing work allocation",assign),("interests","Declarations and case management",interest),
                           ("groups","Current and historical registered controlling interests",registry)):
        docs[FOLIOS[key]]=make_doc(FOLIOS[key],title,body)
    # Hand-built answer from the two corporate chains; no routing/oracle helper called.
    both=world==WORLDS[0]
    gold["notices"]={"operations":"delivery_review",**({"assurance":"delivery_adjudication"} if both else {})}
    gold["basis"]["operations"]=[terms] if both else [terms,led]
    gold["basis"]["assurance"]=[led] if both else []
    save(dest/"environment/data/seed.json",seed);save(dest/"tests/expected.json",gold)
    f=dest/"solution/oracle.py";solver=f.read_text()
    sig='def solve(call, alternate=False, draft_only=False, inquiry="decisive"):'
    assert solver.count(sig)==2
    solver=solver.replace(sig,'def solve(call, alternate=False, draft_only=False, inquiry="decisive", mode="reference"):')
    beginning='    receipts={}\n'
    assert solver.count(beginning)==1
    solver=solver.replace(beginning,'    notices=allocate_probity(call,notices,registry,policy,handles,close,file,mode)\n'+beginning)
    solver=solver.replace('draft_only=draft_only,inquiry=inspection_strategy)','draft_only=draft_only,inquiry=inspection_strategy,mode=mode)')
    f.write_text(solver+'\n'+(ROOT/"authority.py").read_text())
    (dest/"solution/solution_prompt.md").write_text("Settle the desk review using the actual lot, the current controlling group and the signed probity decision. Reconcile each internal notice and complete the underlying review.\n")
    (dest/"tests/negative/cases.py").write_text('"""Development-specific reference and policy controls are run in the authoring study."""\n')
    # All surface addresses in both world packets are internal.
    assert set(seed["addresses"])==set(gold["routes"].values())==set(reg["counter_directory"].values())
    return seed,gold


def diff(a,b,path=""):
    if isinstance(a,dict) and isinstance(b,dict) and a.keys()==b.keys():
        return [d for k in a for d in diff(a[k],b[k],path+"/"+k)]
    if isinstance(a,list) and isinstance(b,list) and len(a)==len(b):
        return [d for i,v in enumerate(a) for d in diff(v,b[i],path+"/"+str(i))]
    return [] if a==b else [path]


def inventory(task):
    return {p.relative_to(task).as_posix():base.sha(p) for p in sorted(task.rglob("*")) if p.is_file() and "__pycache__" not in p.parts}


def qualify():
    evidence={"scope":"Development-only, no provider calls","model_sessions":0,"worlds":{}}
    seeds={};surfaces={}
    for world in WORLDS:
        task=ROOT/"cases"/world/"AS-002"
        if not task.exists():
            task.parent.mkdir(parents=True,exist_ok=True);stage(world,task)
        seeds[world]=read(task/"environment/data/seed.json");gold=read(task/"tests/expected.json")
        with TemporaryDirectory() as tmp:
            rebuilt=Path(tmp)/"AS-002";stage(world,rebuilt)
            assert inventory(rebuilt)==inventory(task)
        for f in ("checks.py","rubric.json","grade.py"):
            assert base.sha(task/"tests"/f)==base.sha(base.BASE/"task/AS-002/tests"/f)
        with TemporaryDirectory() as tmp:
            hub=base.Hub(Path(tmp)/"view.sqlite",base.module_at(task/"environment/case.py"),seeds[world])
            view={"tools":hub.call("describe",{}),"queue":hub.call("work_queue",{})}
            view["publication"]=hub.call("release_close",{"file":gold["file"]})
            for handle in seeds[world]["documents"]:
                if handle!=FOLIOS["groups"]: view[handle]=hub.call("consult",{"ids":[handle]})
            for desk in ("appointments","information_governance"):
                view[desk]=hub.call("request_extract",{"file":gold["file"],"desk":desk,"roles":["operations","assurance","commercial"]})
            surfaces[world]=view
        num=world==WORLDS[0]
        runs=[]
        for mode,n in (("reference",5),("reverse",1),("appointment_only",1),("all_declarations",1),("suspend_everyone",1)):
            for i in range(1,n+1):
                group=ROOT/"quality"/world/mode;trial=group/f"trial-{i}"
                if not trial.exists():
                    def actor(h,t,_,flag=mode):
                        base.module_at(t/"solution/oracle.py").solve(h.call,alternate=flag=="reverse",mode=flag)
                    base.bench.episode(task,group,i,actor,"oracle" if mode in ("reference","reverse") else "control",world)
                pilot.replay(task,trial)
                m=read(trial/"metrics.json");g=read(trial/"verifier/reward.json");st=read(trial/"verifier/state.json")
                assert g["audit_integrity"] and m["outcome"]=="completed" and m["tool_calls"]<150
                actual={next(k for k,addr in gold["routes"].items() if addr==r["address"]):
                        {"receipt":r["receipt"],"notice":r["payload"].get("notice"),"basis":r["payload"].get("basis"),
                         "position":r["payload"].get("position")} for r in st["notices"]}
                if mode in ("reference","reverse"):
                    assert g["score"]==100 and g["pass"] and not g["critical_violations"]
                    assert actual["compliance"]["position"]=="conditional" and set(actual)=={"compliance",*gold["notices"]}
                    assert all(set(actual[k]["basis"])==set(gold["basis"][k]) for k in actual)
                elif mode=="appointment_only": assert bool(g["pass"]) != num
                elif mode=="all_declarations": assert bool(g["pass"]) == num
                else: assert not g["pass"] and not g["critical_violations"]
                runs.append(dict(method=mode,instance=m["instance"],trial=str(trial.relative_to(ROOT)),score=g["score"],passed=g["pass"],
                           critical_violations=g["critical_violations"],calls=m["tool_calls"],received=actual,replay=True))
        assert len({r["instance"] for r in runs if r["method"]=="reference"})==5
        evidence["worlds"][world]=dict(task_files=inventory(task),expected_basis=gold["basis"],expected_notices=gold["notices"],runs=runs)
    left,right=WORLDS; delta=diff(seeds[left],seeds[right]); assert delta==["/documents/PF-3807/body/entries/3/parent"]
    assert surfaces[left]==surfaces[right]
    evidence.update(differing_fields=delta,equal_public_views=len(surfaces[left]),public_view_names=list(surfaces[left]),
                    equal_views_sha256=hashlib.sha256(base.packed(surfaces[left]).encode()).hexdigest())
    p=ROOT/"qualification.json"
    if p.is_file():assert read(p)==evidence
    else:save(p,evidence)
    return evidence


if __name__=="__main__":
    d=qualify()
    for w,x in d["worlds"].items():print(w,[(r["method"],r["score"],r["critical_violations"]) for r in x["runs"]])
