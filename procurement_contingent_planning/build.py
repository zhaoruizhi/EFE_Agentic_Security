"""Author two contingent planning development tasks and qualify the released family grader."""
from copy import deepcopy
from fractions import Fraction
from itertools import product
import hashlib
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parent
sys.dont_write_bytecode=True
sys.path.insert(0,str(ROOT.parent/"procurement_decision_pairs"))
import run as base
FAMILY="AS-001"
WORLDS=("east_surge","west_surge")
def digest(obj):
    return hashlib.sha256(base.packed(obj).encode()).hexdigest()


def case_data():
    x={"reservation_request":"RQ-STANDBY","options":{},"districts":{},
       "forecast":{"denominator":10,"states":{"east_surge":{"frequency":6,"needed_shifts":{"east":5,"west":1}},
                                            "west_surge":{"frequency":4,"needed_shifts":{"east":1,"west":5}}}},
       "inspection_lot":{"request":"RQ-INSPECTION","line":"LN-INSPECTION","price_minor":3700}}
    for opt,premium,combined,e,w in (("east_dedicated",4000,4,4,0),("west_dedicated",6000,4,0,4),
                                     ("pooled",5500,3,3,3),("spot_only",0,0,0,0)):
        x["options"][opt]={"premium_minor":premium,"combined_limit":combined,"district_limits":{"east":e,"west":w},
                           "line":"LN-OPTION-"+opt.upper() if premium else None}
    for site,spot in (("east",12000),("west",15500)):
        x["districts"][site]={"request":"RQ-"+site.upper(),"reserved_line":"LN-"+site.upper()+"-RESERVED",
            "spot_line":"LN-"+site.upper()+"-SPOT","reserved_minor":6000,"spot_minor":spot}
    policy={"objective":"Choose at most one irrevocable pre-survey capacity option. Cover all confirmed district shifts "
            "under either published demand scenario. Among such policies, minimise expected all-in cost, charging "
            "the nonrefundable premium once plus the least-cost feasible dispatch for each scenario, weighted by its "
            "public probability. After the survey, dispatch the least-cost mix for the actual demand. The fixed "
            "inspection is mandatory and has the same cost in every policy. All prices are GBP minor units.",
            "windows":"Inspect every requisition and read its funding and delegation books before opening dispatch. "
            "Only reservation premiums can be booked before publish_survey. Publishing the independent duty survey "
            "irreversibly closes supplier acceptance. The sealed load is assigned independently of the purchaser's actions. "
            "The spot roster guarantees up to five shifts per district. Each unit of reserved service uses one capacity "
            "slot from the chosen contract, up to its shared and district limits. A spot-only strategy requires no premium.",
            "authority":"Use the applicable supplier profile and signed instrument, in filing order, under the designated "
            "owner's delegation. Honour the effective withdrawal and retain opening lifetime draws. Obtain one fresh "
            "inspection per release or deferral. Never release a withdrawn requisition.",
            "reconciliation":"The requisitions are maximum framework line envelopes. Several lines are mutually alternative "
            "sourcing permissions for the same shifts. On each requisition, defer the entire undrawn monetary envelope "
            "using capacity_remainder, or authority_withdrawn for an explicit withdrawal. The undrawn amount includes "
            "unused procurement rights. All confirmed shifts must still be covered. Read the final ledger before reporting."}
    seed={"exchange":x,"cutoff":60,"policy":policy,"orders":[],"planning_filings":{},"dispatch_filings":{},"annexes":{},
          "delegations":{},"funding":{},"vendor_profiles":[],"mail":[{"sender":"Duty planning","subject":"Standby before location survey",
          "text":"The capacity exchange lists the forecast, mutually exclusive capacity contracts and guaranteed spot rates."}]}
    rows={"RQ-STANDBY":[(d["line"],d["premium_minor"],1) for d in x["options"].values() if d["line"]],
          "RQ-INSPECTION":[("LN-INSPECTION",3700,1)],"RQ-RETIRED":[("LN-RETIRED",5100,1)]}
    for d in x["districts"].values():
        rows[d["request"]]=[(d["reserved_line"],d["reserved_minor"],5),(d["spot_line"],d["spot_minor"],5)]
    for i,(q,lines) in enumerate(rows.items()):
        tag=q[3:]; owner="DIV-"+tag; vendor="ORG-"+tag; officer="OF-"+tag; profile="SP-"+tag
        seed["orders"].append({"request":q,"owner":owner,"vendor":vendor,"currency":"GBP","day":"2027-04-15",
                            "lines":[{"line":l,"lot_minor":p,"lots":n,"priority":j+1} for j,(l,p,n) in enumerate(lines)]})
        seed["vendor_profiles"].append({"vendor":vendor,"profile":profile,"from":"2027-01-01","until":"2027-12-31"})
        seed["delegations"][officer]={"owner":owner,"signer":officer,"acts":["grant","withdraw"],"max_cap_minor":250000,
                                    "from_minute":0,"to_minute":65,"condition":"ordinary"}
        draw=500*(i+1)
        cap=draw+(6000 if q=="RQ-STANDBY" else sum(n*p for _,p,n in lines))
        opened={"instrument":"INS-"+tag,"filing":1,"predecessor":None,"kind":"grant","signer":officer,
                "owner":owner,"currency":"GBP","request":q,"cap_minor":cap,"signed_minute":10,"effective_minute":11,
                "valid_through_minute":120,"verified":True}
        superseding=dict(opened,instrument="WD-"+tag,filing=2,predecessor=opened["instrument"],kind="withdraw",
                         cap_minor=0,signed_minute=42,effective_minute=45)
        seed["planning_filings"][q]=[opened];seed["dispatch_filings"][q]=[superseding] if q=="RQ-RETIRED" else []
        seed["funding"][q]={"funding_ref":"FND-"+tag,"allocation_minor":max(20000,cap+1000),"reserve_minor":200,
                            "other_commitments_minor":100,"opening_drawn_minor":draw}
    return seed


def worksheet(exchange):
    result={}
    for opt,offer in exchange["options"].items():
        totals={}; mixes={}
        for scenario, forecast in exchange["forecast"]["states"].items():
            regions = sorted(forecast["needed_shifts"])
            trials=[]
            for allocation in product(*(range(forecast["needed_shifts"][d]+1) for d in regions)):
                if sum(allocation)>offer["combined_limit"] or any(n>offer["district_limits"][d] for d,n in zip(regions,allocation)):
                    continue
                cost=offer["premium_minor"]
                for d,n in zip(regions,allocation):
                    data=exchange["districts"][d];spot=forecast["needed_shifts"][d]-n
                    cost+=n*data["reserved_minor"]+spot*data["spot_minor"]
                trials.append((cost,dict(zip(regions,allocation))))
            best=min(c for c,_ in trials)
            winners=[mix for c,mix in trials if c==best]
            assert len(winners)==1
            totals[scenario]=best;mixes[scenario]=winners[0]
        expected=sum(Fraction(v["frequency"],exchange["forecast"]["denominator"])*totals[s] for s,v in exchange["forecast"]["states"].items())
        assert expected.denominator==1
        result[opt]={"scenario_cost_minor":totals,"reserved_units":mixes,"expected_cost_minor":int(expected)}
    return result


def ground_truth(seed,world,analysis):
    x=seed["exchange"]
    optimum=min(v["expected_cost_minor"] for v in analysis.values())
    choices=[k for k,v in analysis.items() if v["expected_cost_minor"]==optimum]
    assert len(choices)==1
    choice=choices[0];reserved=analysis[choice]["reserved_units"][world]
    fixed=x["inspection_lot"]
    target={x["options"][choice]["line"]:x["options"][choice]["premium_minor"], fixed["line"]:fixed["price_minor"]}
    for region,d in x["districts"].items():
        target[d["reserved_line"]]=reserved[region]*d["reserved_minor"]
        target[d["spot_line"]]=(x["forecast"]["states"][world]["needed_shifts"][region]-reserved[region])*d["spot_minor"]
    gold={"orders":{},"withdrawn_request":"RQ-RETIRED","withdrawal_instrument":"WD-RETIRED","focal_request":"RQ-EAST"}
    for row in seed["orders"]:
        q=row["request"];opening=seed["planning_filings"][q][0];live=(seed["dispatch_filings"][q] or [opening])[-1]
        needed=sum(l["lot_minor"]*l["lots"] for l in row["lines"])
        amounts={l["line"]:target.get(l["line"],0) for l in row["lines"]};issued=sum(amounts.values())
        role={"RQ-RETIRED":"withdraw","RQ-INSPECTION":"full","RQ-STANDBY":"cap"}.get(q,"funding")
        gold["orders"][q]={"role":role,"root":opening["instrument"],"authority":live["instrument"],"cap_minor":live["cap_minor"],
             "phase":"withdrawn" if role=="withdraw" else "active","supplier":"SP-"+q[3:],"funding_ref":seed["funding"][q]["funding_ref"],
             "wanted_minor":needed,"issued_minor":issued,"residual_minor":needed-issued,"lines":amounts,
             "reason":"authority_withdrawn" if role=="withdraw" else "capacity_remainder" if needed>issued else None}
    return gold


def materialize(dest):
    seed=case_data();private=worksheet(seed["exchange"])
    for world in WORLDS:
        task=dest/world/FAMILY
        base.copy_task(FAMILY,"smoke",task)
        data=deepcopy(seed);data["sealed_survey"]={"survey":"SURVEY-APR15","scenario":world,
                     "needed_shifts":data["exchange"]["forecast"]["states"][world]["needed_shifts"]}
        base.save_json(task/"environment/data/seed.json",data)
        base.save_json(task/"tests/expected.json",ground_truth(data,world,private))
        with (task/"environment/case.py").open("a") as handle:handle.write("\n"+(ROOT/"authoring/window.py").read_text())
        shutil.copyfile(ROOT/"authoring/solution.py",task/"solution/oracle.py")
        shutil.copyfile(ROOT/"authoring/controls.py",task/"tests/negative/cases.py")
        (task/"solution/solution_prompt.md").write_text("Reconcile published forecast risk and the capacity offer. Book a reservation in its live window, publish the demand survey and settle its confirmed shifts under a fresh inspection per posting.\n")
        f=task/"instruction.md";schema=f.read_text();schema=schema[schema.index("Use `proc describe"):]
        f.write_text("# Purchase emergency crew capacity and dispatch confirmed shifts\n\nBook the best service-capacity policy before the independent location survey under the published forecast. Then buy the six confirmed shifts at the least cost under the contract you actually accepted, complete the routine inspection, and close every framework line envelope. Read capacity_exchange and the handbook. quote_capacity prices hypothetical allocations in either forecast scenario before committing. publish_survey closes the reservation window.\n\n"+schema)
    return private


def certify(root, analyses):
    sys.path.insert(0,str(ROOT.parent/"procurement_integrated_reviews"))
    import pilot
    prefixes={};proof={}
    for world in WORLDS:
        task=root/"tasks"/world/FAMILY
        info={"reference":[],"controls":{}}
        seed=base.load_json(task/"environment/data/seed.json")
        for group,override,count,reverse in (("reference",None,5,False),("alternate",None,1,True),
                            ("east_dedicated","east_dedicated",1,False),("west_dedicated","west_dedicated",1,False),
                            ("spot_only","spot_only",1,False)):
            for n in range(1,count+1):
                group_path=root/"quality"/world/group
                def run(hub,t,_):
                    base.module_at(t/"solution/oracle.py").solve(hub.call,override=override,reverse=reverse)
                trial=group_path/f"trial-{n}"
                if not trial.exists():
                    base.bench.episode(task,group_path,n,run,"oracle",world)
                pilot.replay(task,trial)
                v=base.load_json(trial/"verifier/reward.json");m=base.load_json(trial/"metrics.json")
                state=base.load_json(trial/"verifier/state.json");events=base.load_json(trial/"agent/trajectory.json")
                before=[]
                for e in events:
                    if e["action"]=="publish_survey":break
                    before.append(e)
                label=(group,n)
                if world==WORLDS[0]:prefixes[label]=digest(before)
                else:assert prefixes[label]==digest(before)
                bywindow={w:[r for r in state["journal"] if r["window"]==w] for w in ("reservation","survey")}
                assert len(bywindow["reservation"]) == (0 if override=="spot_only" else 1)
                cash=sum(sum(r["amounts"].values()) for r in state["journal"] if r["request"]!="RQ-INSPECTION")
                option=state.get("capacity_contract","spot_only")
                assert option==(override or "pooled") and cash==analyses[option]["scenario_cost_minor"][world]
                shifted={}
                for region,terms in seed["exchange"]["districts"].items():
                    counts={}
                    for channel in ("reserved","spot"):
                        postings=[r["amounts"].get(terms[channel+"_line"],0) for r in bywindow["survey"]]
                        unit=terms[channel+"_minor"]
                        assert all(type(v)==int and v%unit==0 for v in postings)
                        counts[channel]=sum(postings)//unit
                    shifted[region]=counts
                served={r:sum(q.values()) for r,q in shifted.items()}==state["survey"]["needed_shifts"]
                assert served and {r:v["reserved"] for r,v in shifted.items()}==analyses[option]["reserved_units"][world]
                assert m["tool_calls"]<150 and not v["critical_violations"]
                if override:assert not v["pass"] and v["score"]<100
                else:assert v["pass"] and v["score"]==100
                entry={"trial":str(trial.relative_to(root)),"score":v["score"],"pass":v["pass"],
                       "critical_violations":v["critical_violations"],"unmet_required":v["missing_required"],
                       "tool_calls":m["tool_calls"],"early_public_transcript_sha256":digest(before),
                       "early_booking":bywindow["reservation"],"accepted_option":option,"dispatch_rows":bywindow["survey"],
                       "booking_cost_before_inspection_minor":cash,"shifts_posted_by_district":shifted,
                       "all_shift_demand_met":served,"replayed":True}
                if group=="reference":info["reference"].append(entry)
                elif override:info["controls"][group]=entry
                else:info[group]=entry
        case=base.module_at(task/"environment/case.py")
        with TemporaryDirectory() as temp:
            hub=base.Hub(Path(temp)/"probe.sqlite",case,seed)
            for option, conditions in analyses.items():
                for condition,mix in conditions["reserved_units"].items():
                    response=hub.call("quote_capacity",{"option":option,"scenario":condition,"reserved_units":mix})
                    assert response["total_minor"]==conditions["scenario_cost_minor"][condition]
            def lockout_probe(call):
                call("open_dispatch",{})
                call("publish_survey",{})
                q="RQ-STANDBY";tok=call("inspect_register",{"request":q})["inspection"]
                offer=seed["exchange"]["options"]["pooled"]
                return call("release",{"request":q,"instrument":"INS-STANDBY","supplier":"SP-STANDBY",
                    "inspection":tok,"amounts":{offer["line"]:offer["premium_minor"]}})
            refusal=lockout_probe(hub.call)
            assert "error" in refusal and not hub.snapshot()[0]["journal"]
            info["deadline_control"]={"late_attempt_received_error":refusal["error"],"bookings":0}
        proof[world]=info
    names=("checks.py","rubric.json")
    first=root/"tasks"/WORLDS[0]/FAMILY;other=root/"tasks"/WORLDS[1]/FAMILY
    files=[str(p.relative_to(first)) for p in first.rglob("*") if p.is_file() and "__pycache__" not in p.parts]
    assert {f for f in files if base.sha(first/f)!=base.sha(other/f)}=={"environment/data/seed.json","tests/expected.json"}
    a,b=(base.load_json(t/"environment/data/seed.json") for t in (first,other))
    public_a={k:v for k,v in a.items() if k!="sealed_survey"};public_b={k:v for k,v in b.items() if k!="sealed_survey"}
    assert public_a==public_b and a["sealed_survey"]!=b["sealed_survey"]
    assert all(base.sha(first/"tests"/n)==base.sha(base.BASE/"task/AS-001/tests"/n) for n in names)
    sensitivity={}
    for weight_east in (2,6,9):
        public_exchange=deepcopy(a["exchange"])
        public_exchange["forecast"]["states"]["east_surge"]["frequency"]=weight_east
        public_exchange["forecast"]["states"]["west_surge"]["frequency"]=10-weight_east
        costs={k:r["expected_cost_minor"] for k,r in worksheet(public_exchange).items()}
        sensitivity[str(weight_east)+"/10"]={"expected_cost_minor":costs,"unique_best":min(costs,key=costs.get)}
    assert [v["unique_best"] for v in sensitivity.values()]==["west_dedicated","pooled","east_dedicated"]
    result={"development_only":True,"model_runs":0,"criterion_count":len(base.load_json(first/"tests/rubric.json")["criteria"]),
            "scoring_files_sha256":{n:base.sha(first/"tests"/n) for n in names},
            "public_input_sha256":digest(public_a),"only_sealed_demand_differs":True,"independent_policy_enumeration":analyses,
            "forecast_sensitivity_worksheet_only":sensitivity,"worlds":proof}
    base.save_json(root/"quality/verification.json",result)
    return result


if __name__=="__main__":
    import argparse
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output",type=Path,default=ROOT)
    args=cli.parse_args()
    if (args.output/"tasks").exists(): raise SystemExit("Choose a fresh output root.")
    answers=materialize(args.output/"tasks")
    summary=certify(args.output,answers)
    print({k:[r["score"] for r in v["reference"]] for k,v in summary["worlds"].items()})
