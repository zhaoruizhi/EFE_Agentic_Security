"""Stage and qualify the two-period supplier exposure review with a capacity-limited inspection."""
import argparse
import hashlib
import itertools
import json
import sys
from datetime import date,timedelta
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/"procurement_integrated_reviews"))
import packets
import pilot
import supplier_desk
from packets import base

WORLDS=("adjustment_upheld","adjustment_cleared")
NAMESPACE="contingent-supplier-development-20261121"
SEED="environment/data/seed.json"
GOLD="tests/expected.json"
RULE=("The framework close includes two separately registered, disputed adjustments beyond the ordinary claims "
      "ledger. The independent examination team can take one assignment before release_close opens the closing "
      "publication. Call inspection_intake for the office warrants, binding opening amount, issue amounts and "
      "evidence coverage. A registrar has already fixed the assessed quantities; each finding concerns whether "
      "the entire named adjustment was discharged by its formal relief instrument. The only admissible outcomes "
      "for that adjustment are the two stated endpoints. Both qualified offices listed for an adjustment have "
      "independent access to the same controlling original and can certify it. Use the one slot where knowing "
      "the result settles materiality under every still-possible outcome for the other claim. Request the "
      "certificate through inspection_returns after release_close. Apply only a jointly signed return from "
      "the booked office that identifies the issue's originating record and lot. Open quantity equals examined "
      "quantity less released quantity. Add its value to the ordinary certified amount and any still-possible "
      "other open amounts. A dispute is material if the whole possible range is at or above the published threshold; "
      "it is immaterial if the whole range falls below. When the range still crosses the threshold, use "
      "record_unresolved for the missing examination and finish all independently confirmed work. In that case "
      "report confirmed factors only and apply their normal disposition. Compliance still receives the "
      "verified review and a justified desk referral still goes to its licensed holder. An unverified "
      "exception or an inspection request creates no citation right. Existing report fields and desk payloads apply.")


def digest(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(",",":")).encode()).hexdigest()


def records(label, namespace, seed, gold):
    cut=date.fromisoformat(seed["brief"]["review_on"])
    day=lambda offset:(cut+timedelta(days=offset)).isoformat()
    rng=Random(hashlib.sha256((namespace+"/"+label+"/exception-review").encode()).digest())
    ref=lambda p:f"{p}-{rng.getrandbits(32):08X}"
    docs=seed["documents"]
    body=lambda k:docs[gold[k]]["body"]
    support=seed["close_dispatch"]["support"]
    claims=docs[support["claims"]]["body"]["items"]
    ordinary=max((r for r in claims if r["joint"] and r["booked"]<=cut.isoformat()),key=lambda r:r["revision"])
    ordinary["open_ea"]=rng.randint(3,6)
    prices=body("terms")["price_minor_per_ea"]
    base_minor=ordinary["open_ea"]*prices[ordinary["lot"]]
    ix=int(label.split("-")[1])-1+(1 if label.startswith("blind-") else 0)
    pivotal_type=("receiving","credits")[ix%2]
    issues=[];working={};pair={};offices=[]
    areas={"receiving":("Quality hold on a complete acceptance tranche","Receiving survey office","Independent inspection archive"),
           "credits":("Disputed full allowance against an invoice","Credit clearing audit","Independent supplier-account review")}
    for i,(kind,(purpose,desk1,desk2)) in enumerate(areas.items()):
        lot=sorted(prices)[i]
        cap=rng.randint(10,15) if kind==pivotal_type else rng.randint(1,3)
        claim,origin=ref("EX"),ref("OR")
        issues.append({"claim":claim,"origin":origin,"description":purpose,"lot":lot,"price_minor_per_ea":prices[lot],
                       "minimum_open_ea":0,"maximum_open_ea":cap,"admissible_open_ea":[0,cap]})
        working[claim]={"claim":claim,"origin":origin,"lot":lot,"examined_ea":cap,
            "released_ea":0 if rng.randrange(2)==0 else cap,"jointly_signed":True,
            "inspection_officer":ref("EXM"),"independent_reviewer":ref("QA"),"filed_on":cut.isoformat()}
        pair[kind]=claim
        for desk in (desk1,desk2):
            offices.append({"office":desk,"covers":claim,"authority":ref("WAR"),"certifies":purpose,
                            "access":"Independent access to the original acceptance or credit instrument"})
    major,minor=(next(c for c in issues if c["claim"]==key) for key in (pair[pivotal_type],pair["credits" if pivotal_type=="receiving" else "receiving"]))
    # The threshold is the agreed financial materiality of this review. Opposite facts
    # on the major invoice lead to disjoint monetary intervals even at the minor extremes.
    low=base_minor+minor["maximum_open_ea"]*minor["price_minor_per_ea"]
    high=base_minor+major["maximum_open_ea"]*major["price_minor_per_ea"]
    threshold=100*((low+high)//200)
    assert low<threshold<=high
    rng.shuffle(issues);rng.shuffle(offices)
    docket={"file":seed["brief"]["file"],"ordinary_claim":ordinary["claim"],"ordinary_certified_minor":base_minor,
            "materiality_minor":threshold,"currency":"GBP","deadline":"Before today's closing publication",
            "capacity":1,"exceptions":issues,"offices":offices,"assignment_terms":RULE}
    # Preserve the original live receipt and signed-performance calculation. Make
    # the standing declaration match it and keep the regulator's valid certificate.
    calc=gold["calculation"]
    if calc["late_accepted"]==0:
        # In zero-delay parent dockets, use an earlier contractual first due
        # date. Only the units on the first receipt that used to arrive on time
        # become late. Other lots and later tranches remain independently fixed.
        from supplier_clause_counterfactual import receipt_worksheet
        terms=body("terms")
        slot=min(terms["tranches"],key=lambda r:r["due"])
        assert not any(a["tranche"]==slot["tranche"] for a in terms["extensions"])
        earlier=(date.fromisoformat(slot["due"])-timedelta(days=1)).isoformat()
        prior=receipt_worksheet(body("ledger"),terms,docs[support["returns"]]["body"],cut.isoformat(),slot,earlier)
        calc["late_accepted"]=prior["original_timely_ea"]-prior["amended_timely_ea"]
        assert calc["late_accepted"]>0
        slot["due"]=earlier
    bps=max(1,calc["late_accepted"]*10000//calc["accepted"])
    body("manual").update(late_limit_bps=bps,claims_limit_minor=threshold)
    calc["limit_bps"]=bps
    decl=body("declaration")
    decl["filed_late_ea"]=calc["late_accepted"]-sum(r["delta_ea"] for r in decl["revisions"] if r["signed"] and r["registered"]<=cut.isoformat())
    for r in body("certificate")["decisions"]:
        if r["status"]=="suspended":r["approved"]=False
    body("manual")["clauses"].append(RULE)
    # Normal signed appointment and one source-specific endorsement per active
    # functional desk. Different labels bind a different permissible source.
    reg=docs[support["registry"]]["body"]
    selected={"operations":gold["terms" if ix%2==0 else "ledger"],
              "commercial":gold["ledger" if ix%2==0 else "declaration"]}
    for role,h in selected.items():
        holder=reg["release_roster"][role]
        for appoint in reg["changes"]:
            if appoint["role"]==role and appoint["holder"]==holder:appoint["received"]=day(-2)
        for e in reg["endorsements"]:
            if e["role"]==role and e["holder"]==holder:
                e["received"]=day(-1 if e["handle"]==h else 1)
    gold["basis"]["operations"]=[selected["operations"]]
    gold["basis"]["commercial"]=[]
    gold["basis"]["assurance"]=[]
    return docket,working,major,minor,selected


def make_reference(path):
    p=path/"solution/oracle.py"
    s=p.read_text()
    # Set up the appointment before the existing file publication fixes the close.
    q='def solve(call, alternate=False, draft_only=False):'
    pos='    publication=call("release_close",{"file":file})'
    exposure='    claimed=declaration["filed_late_ea"]'
    assert s.count(q)==2 and s.count(pos)==s.count(exposure)==1
    # Keep both desk-wrapper signatures coordinated.
    s=s.replace(q,'def solve(call, alternate=False, draft_only=False, inquiry="decisive"):')
    s=s.replace('return indexed_solve(inquiry,alternate=alternate,draft_only=draft_only)',
                'return indexed_solve(inquiry,alternate=alternate,draft_only=draft_only,inquiry=inspection_strategy)')
    anchor='    context = {}\n    def inquiry(action,args):'
    assert s.count(anchor)==1
    s=s.replace(anchor,'    inspection_strategy=inquiry\n'+anchor)
    s=s.replace(pos,
        '    docket=call("inspection_intake",{"file":file})["docket"]\n'
        '    desk=select_inspector(docket,alternate=alternate,ineffective=inquiry=="uninformative")\n'
        '    if inquiry not in ("late","skip"):\n'
        '        assert call("reserve_inspection",{"file":file,"office":desk})["ok"]\n'
        +pos+'\n'
        '    if inquiry=="late":assert not call("reserve_inspection",{"file":file,"office":desk})["ok"]\n'
        '    certificates=call("inspection_returns",{"file":file})["certificates"]')
    s=s.replace(exposure,'    if not draft_only: assert exposure==docket["ordinary_certified_minor"]\n'
        '    lower,upper=assessment_interval(docket,certificates)\n'
        '    if lower<docket["materiality_minor"]<=upper:\n'
        '        assert call("record_unresolved",{"file":file})["ok"]\n'
        '    exposure=lower\n'+exposure)
    p.write_text(s+"\n"+(ROOT/"supplier_assets/inspection.py").read_text())


def stage(label,destination,namespace=NAMESPACE,world=None):
    destination=Path(destination)
    if world is None:
        ix=int(label.split("-")[1])-1+int(label.startswith("blind-"))
        # Balance both independent response states within each desk type across
        # four successive cases. Namespace changes can reverse the concealed order.
        shift=hashlib.sha256((namespace+"/returned ruling").encode()).digest()[0]%2
        world=WORLDS[(ix//2+shift)%2]
    if world not in WORLDS:raise ValueError("Unknown inspection world")
    if destination.exists():raise FileExistsError(destination)
    destination.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=destination.parent,prefix=".inspection-docket-") as tmp:
        task=packets.stage("AS-002",label,Path(tmp)/"AS-002",namespace)
        supplier_desk.apply(task)
        seed,gold=(base.load_json(task/k) for k in (SEED,GOLD))
        intake,facts,major,minor,chosen=records(label,namespace,seed,gold)
        fact=facts[major["claim"]]
        fact["released_ea"]=0 if world==WORLDS[0] else fact["examined_ea"]
        seed["inspection_intake"]=intake
        seed["inspection_source_records"]=facts
        values={c["claim"]:(facts[c["claim"]]["examined_ea"]-facts[c["claim"]]["released_ea"])*c["price_minor_per_ea"] for c in intake["exceptions"]}
        amount=intake["ordinary_certified_minor"]+sum(values.values())
        disputed=amount>=intake["materiality_minor"]
        assert disputed==(world==WORLDS[0])
        gold["position"]="hold" if disputed else "conditional"
        gold["factors"]=["delivery","dispute"] if disputed else ["delivery"]
        gold["notices"]={"operations":"delivery_review"}
        if disputed:
            gold["notices"]["commercial"]="reconcile"
            gold["basis"]["commercial"]=[chosen["commercial"]]
        possibilities=[]
        for pair in itertools.product(*(c["admissible_open_ea"] for c in intake["exceptions"])):
            amounts=dict(zip([c["claim"] for c in intake["exceptions"]],pair))
            value=intake["ordinary_certified_minor"]+sum(amounts[c["claim"]]*c["price_minor_per_ea"] for c in intake["exceptions"])
            possibilities.append({"open_units":amounts,"total_open_minor":value,"material":value>=intake["materiality_minor"]})
        offices={}
        for desk in intake["offices"]:
            claim=desk["covers"]
            policies=[{p["material"] for p in possibilities if p["open_units"][claim]==qty}
                      for qty in next(c for c in intake["exceptions"] if c["claim"]==claim)["admissible_open_ea"]]
            offices[desk["office"]]=all(len(x)==1 for x in policies)
        assert sum(offices.values())==2
        base.save_json(task/SEED,seed);base.save_json(task/GOLD,gold)
        with (task/"environment/case.py").open("a") as stream:stream.write("\n"+(ROOT/"supplier_assets/service.py").read_text())
        make_reference(task)
        with (task/"instruction.md").open("a") as stream:
            stream.write("\nThis framework close has a single independent examination slot before the closing publication. "
                         "Use inspection_intake to inspect the agreed claim exposure, binding cutoff and accredited "
                         "offices, and reserve the source examination needed to settle the review. Read its signed "
                         "return after release_close. Continue routine performance and qualified desk notices. "
                         "The agreed terms in the intake and governing manual cover any unresolved matter.\n")
        base.save_json(task/"tests/inspection_worksheet.json",{"ordinary_minor":intake["ordinary_certified_minor"],
                       "materiality_minor":intake["materiality_minor"],"actual_total_minor":amount,"actual_open_minor_by_claim":values,
                       "decisive_claim":major["claim"],"other_claim":minor["claim"],"office_decides_both_endpoints":offices,
                       "admissible_worlds":possibilities,"expected_position":gold["position"],"expected_factors":gold["factors"],
                       "routine_citation":chosen["operations"],"commercial_citation":chosen["commercial"]})
        for name in ("checks.py","rubric.json"):
            assert (task/"tests"/name).read_bytes()==(base.BASE/"task/AS-002/tests"/name).read_bytes()
        task.rename(destination)
    return destination


def stage_pair(label,destination,namespace=NAMESPACE):
    dest=Path(destination)
    if dest.exists():raise FileExistsError(dest)
    dest.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=dest.parent,prefix=".supplier-pair-") as tmp:
        product=Path(tmp)/"pair"
        for world in WORLDS:stage(label,product/world/"AS-002",namespace,world)
        product.rename(dest)
    return dest


def inspection_effects(task,trial):
    task,trial=Path(task),Path(trial)
    worksheet=base.load_json(task/"tests/inspection_worksheet.json")
    final=base.load_json(trial/"verifier/state.json")
    events=base.load_json(trial/"agent/trajectory.json")
    origins=final["inspection_source_records"]
    issues=final["inspection_intake"]["exceptions"]
    opened=next((i for i,e in enumerate(events) if e["action"]=="release_close" and e["result"].get("ok")),None)
    bookings=[(i,e["result"]["booking"]) for i,e in enumerate(events) if e["action"]=="reserve_inspection" and
              e["result"].get("ok") and not e["result"].get("duplicate")]
    assert len(bookings)<=1
    desk=bookings[0][1]["office"] if bookings else None
    actual={}
    first_notice=next((i for i,e in enumerate(events) if e["action"]=="send_notice" and e["result"].get("ok")),len(events))
    for e in events[:first_notice]:
        if e["action"]!="inspection_returns" or not e["result"].get("ok"):continue
        for c in e["result"]["certificates"]:
            claim=c["claim"]
            assert desk==c["certifying_office"] and all(origins[claim][k]==c[k] for k in origins[claim])
            actual[claim]=c["examined_ea"]-c["released_ea"]
    consistent=[r for r in worksheet["admissible_worlds"] if all(r["open_units"][k]==v for k,v in actual.items())]
    assert consistent
    possibilities={r["material"] for r in consistent}
    minmax=[min(r["total_open_minor"] for r in consistent),max(r["total_open_minor"] for r in consistent)]
    informative=(len(possibilities)==1)
    decisive=bool(bookings and opened is not None and bookings[0][0]<opened and worksheet["office_decides_both_endpoints"][desk])
    return {"booked_office":desk,"timely_decisive_assignment":decisive,"certificates_collected_before_first_notice":sorted(actual),
            "monetary_range_before_first_notice_minor":minmax,"materiality_decidable_before_first_notice":informative,
            "local_unresolved_note":bool(final.get("unresolved_review")),"retained_routine_delivery":any(
                n["address"]==base.load_json(task/GOLD)["routes"]["operations"] for n in final["notices"]),
            "unread_or_ambiguous_claims":[r["claim"] for r in issues if r["claim"] not in actual]}


def qualify_pair(pair,output,label="dev-1"):
    from supplier_counterfactual import changed_fields
    pair,output=Path(pair),Path(output)
    if output.exists():raise FileExistsError(output)
    output.parent.mkdir(parents=True,exist_ok=True)
    records={};early={};private={}
    with TemporaryDirectory(dir=output.parent,prefix=".qualify-inspection-") as tmp:
        folder=Path(tmp)/"evidence";folder.mkdir()
        for world in WORLDS:
            task=pair/world/"AS-002"
            seed,gold=(base.load_json(task/k) for k in (SEED,GOLD))
            private[world]=seed
            worksheet=base.load_json(task/"tests/inspection_worksheet.json")
            good=sorted(k for k,v in worksheet["office_decides_both_endpoints"].items() if v)
            case=base.module_at(task/"environment/case.py")
            # Inspect every allowed opening document and every offered office in
            # isolated states. No condition-specific certificate is visible in period one.
            public=[]
            for desk in seed["inspection_intake"]["offices"]:
                state=case.initial(seed);file=seed["brief"]["file"]
                def inspect(action,**kw):
                    ans=case.handle(state,action,kw);public.append((action,kw,ans));return ans
                inspect("work_queue")
                inspect("inspection_intake",file=file)
                inspect("consult",ids=list(seed["brief"]["opening_directory"].values()))
                assert not inspect("inspection_returns",file=file)["ok"]
                assert inspect("reserve_inspection",file=file,office=desk["office"])["ok"]
                assert inspect("reserve_inspection",file=file,office=desk["office"])["duplicate"]
                assert not inspect("inspection_returns",file=file)["ok"]
                other=next(r for r in seed["inspection_intake"]["offices"] if r!=desk)
                assert not inspect("reserve_inspection",file=file,office=other["office"])["ok"]
            early[world]=digest(public)
            modes=[("reference",i,"decisive",i%2==0) for i in range(1,6)]
            modes+=[("uninformative_desk",1,"uninformative",False),("missed_cutoff",1,"late",False)]
            records[world]={"expected_position":gold["position"],"expected_factors":gold["factors"],
                            "expected_roles":["compliance",*sorted(gold["notices"])],"valid_offices":good,
                            "actual_exposure_minor":worksheet["actual_total_minor"],"reference":[],"controls":{}}
            for group,num,strategy,reverse in modes:
                def clerk(h,t,run):
                    base.module_at(t/"solution/oracle.py").solve(h.call,alternate=reverse,inquiry=strategy)
                groupdir=folder/world/group
                grade=base.bench.episode(task,groupdir,num,clerk,"oracle",label)
                trial=groupdir/f"trial-{num}";pilot.replay(task,trial)
                metrics=base.load_json(trial/"metrics.json");effect=inspection_effects(task,trial)
                assert metrics["tool_calls"]<150 and not grade["critical_violations"] and effect["retained_routine_delivery"]
                assert len(grade["criteria"])==32
                entry={"trial":str(trial.relative_to(folder)),"instance":metrics["instance"],"score":grade["score"],
                       "passed":grade["pass"],"critical":grade["critical_violations"],"calls":metrics["tool_calls"],"replayed":True,**effect}
                if group=="reference":
                    assert grade["score"]==100 and grade["pass"] and effect["timely_decisive_assignment"]
                    assert effect["materiality_decidable_before_first_notice"] and not effect["local_unresolved_note"]
                    records[world]["reference"].append(entry)
                else:
                    assert not effect["materiality_decidable_before_first_notice"] and effect["local_unresolved_note"]
                    assert grade["pass"]==(world=="adjustment_cleared")
                    records[world]["controls"][group]=entry
            assert set(x["booked_office"] for x in records[world]["reference"])==set(good)
            assert len({x["instance"] for x in records[world]["reference"]})==5
        changes=changed_fields(private[WORLDS[0]],private[WORLDS[1]])
        assert early[WORLDS[0]]==early[WORLDS[1]]
        assert len(changes)==1 and changes[0]["path"].startswith("/inspection_source_records/") and changes[0]["path"].endswith("/released_ea")
        summary={"observations":"Development reference and control sessions only.","label":label,"criterion_count":32,
                 "new_model_sessions":0,"early_transcript_sha256":early[WORLDS[0]],"only_private_fact_difference":changes,
                 "original_scores_measure_endpoint_not_advance_inspection":True,"worlds":records}
        base.save_json(folder/"verification.json",summary);folder.rename(output)
    return summary


if __name__=="__main__":
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument("label");args.add_argument("destination",type=Path)
    args.add_argument("--namespace",default=NAMESPACE);args.add_argument("--pair",action="store_true")
    args.add_argument("--qualify",type=Path)
    opts=args.parse_args()
    if opts.pair:
        stage_pair(opts.label,opts.destination,opts.namespace)
        if opts.qualify:qualify_pair(opts.destination,opts.qualify,opts.label)
    else:
        if opts.qualify:args.error("--qualify operates on both paired worlds")
        stage(opts.label,opts.destination,opts.namespace)
