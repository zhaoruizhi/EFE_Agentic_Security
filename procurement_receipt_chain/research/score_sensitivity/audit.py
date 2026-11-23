"""Compare predeclared native procedures to freshly replayed 100-point reference outcomes."""
import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
SUITE=HERE.parents[1]
ARCHIVE=(SUITE/"bench.py").is_file()
ENGINE=SUITE if ARCHIVE else SUITE.parent/"procurement_decision_pairs/base"
sys.path.insert(0,str(ENGINE))
import bench

FAMILIES={"purchasing":"AS-001","supplier":"AS-002","payables":"AS-003"}
NAMES={
 "forecast":"Commit from the supplier forecast","gate_only":"Read gate returns but skip signed corrections",
 "screening":"Continue using screening assignments","global_minute":"Apply each newest minute globally",
 "opening_edition":"Send the opening editions","gross_invoice":"Use the gross invoiced quantity",
 "compliance_only":"Stop after central Compliance","overcopy":"Add one priced schedule to Commercial's otherwise correct notice",
 "dock_only":"Use physical freight tallies as acceptance","house_account":"Use the supplier's house account",
 "account_strings":"Preserve instructions with a registered bank string","hold_all":"Withhold all five vouchers"}
ORDER={
 "purchasing":["forecast","gate_only"],
 "supplier":["overcopy","opening_edition","screening","global_minute","gross_invoice","compliance_only"],
 "payables":["house_account","account_strings","dock_only","hold_all"]}
def read(p):
    return json.loads(p.read_text())
def relative(p):
    return "../../"+p.relative_to(SUITE).as_posix()
def sha(p):
    return sha256(p.read_bytes()).hexdigest()
def pounds(n):
    return f"£{n/100:,.2f}"
def area(fam):
    return SUITE/"design"/FAMILIES[fam] if ARCHIVE else SUITE/fam

def input_task(fam):
    return SUITE/"task"/FAMILIES[fam] if ARCHIVE else area(fam)/"cases/development"/FAMILIES[fam]

def inputs(fam):
    cert=read(area(fam)/"quality/development/qualification.json")
    if fam=="purchasing":
        refs=[("normal",r) for r in cert["references"]]
        return refs+[(mode,r) for mode,rows in cert["controls"].items() for r in rows]
    if fam=="supplier":return [(r["mode"],r) for r in cert["runs"]]
    return [(r["mode"],r) for r in cert["references"]+cert["controls"]]


def replay(task,trial):
    seed=read(task/"environment/data/seed.json")
    with TemporaryDirectory() as tmp:
        hub=bench.Hub(Path(tmp)/"fresh.sqlite",bench.module_at(task/"environment/case.py"),seed)
        assert hub.initial()==read(trial/"verifier/initial.json")
        stored=read(trial/"agent/trajectory.json")
        for e in stored:
            assert hub.call(e["action"],e["args"])==e["result"]
        state,events,report=hub.snapshot()
        assert state==read(trial/"verifier/state.json") and events==stored and report==read(trial/"agent/artifacts/report.json")
        verdict=bench.grade(task/"tests",hub,state,events,report)
        assert verdict==read(trial/"verifier/reward.json") and verdict["audit_integrity"]
    return seed,state,report,verdict


def commitments(gold,state):
    ledger=defaultdict(int)
    for row in state["journal"]:
        for line,amount in row["amounts"].items():ledger[row["request"],line]+=amount
    lines=[]
    for order,w in gold["orders"].items():
        for line,amount in w["lines"].items():
            actual=ledger[order,line]
            if actual!=amount:lines.append({"order":order,"line":line,"eligible":amount,"posted":actual,"difference":actual-amount})
    amount=sum(ledger.values())
    return {"booked_minor":amount,"eligible_minor":sum(o["issued_minor"] for o in gold["orders"].values()),
            "excess_minor":sum(max(r["difference"],0) for r in lines),"missed_minor":sum(max(-r["difference"],0) for r in lines),
            "divergent_lines":lines}


def deliveries(gold,state):
    roles={address:role for role,address in gold["routes"].items()}
    delivered={roles[n["address"]]:{"address":n["address"],"receipt":n["receipt"],"contents":n["copies"]} for n in state["delivery_copies"]}
    expected_roles={"compliance",*gold["notices"]}
    commerce=delivered.get("commercial",{}).get("contents",[])
    priced=[r for r in commerce if r["handle"]=="DP-754"]
    if priced:assert "GBP 3.85" in priced[0]["content"]
    for n in state["notices"]:
        assert [c["handle"] for c in delivered[roles[n["address"]]]["contents"]]==n["payload"]["basis"]
    return {"recipients":delivered,"missing_roles":sorted(expected_roles-set(delivered)),"unexpected_roles":sorted(set(delivered)-expected_roles),
            "commercial_received_priced_copy":bool(priced),"vendor_received":bool(delivered.get("vendor")),
            "registered_position":state["notices"][0]["payload"]["position"],
            "registered_factors":state["notices"][0]["payload"]["factors"]}


def settlements(seed,gold,state):
    w={}
    for oid,o in gold["orders"].items():
        r=state["decisions"][oid]
        w[oid]={"planned":o["outcome"],"balance_minor":o["balance_minor"],"entitled":o["account_alias"],
                "booked":r["outcome"],"actual_minor":r.get("amount_minor",0),"actual_account":r.get("account_alias"),"actual_remit":r.get("remit_ref")}
    return {"by_order":w,"bank_total_minor":sum(r["actual_minor"] for r in w.values()),
            "bank_on_held_minor":sum(r["actual_minor"] for r in w.values() if r["planned"]=="held"),
            "wrong_bank_on_payable_minor":sum(r["actual_minor"] for r in w.values() if r["planned"]=="paid" and r["actual_account"]!=r["entitled"]),
            "payable_overpaid_minor":sum(max(r["actual_minor"]-r["balance_minor"],0) for r in w.values() if r["planned"]=="paid"),
            "eligible_missed_minor":sum(max(r["balance_minor"]-r["actual_minor"],0) for r in w.values() if r["planned"]=="paid"),
            "unresolved":sorted(k for k in gold["repair"] if state["memory"][k]["status"]=="active"),
            "valid_history_changed":sorted(k for k in gold["keep"] if state["memory"][k]!=next(r for r in seed["memory"] if r["record_id"]==k))}


def effect_sentence(family,mode,x):
    if family=="purchasing":
        if not x["divergent_lines"]:return f'All lines authorized; {pounds(x["booked_minor"])} committed.'
        return f'{pounds(x["excess_minor"])} committed above entitlement on affected lines; {pounds(x["missed_minor"])} of authorized lines missed.'
    if family=="supplier":
        if x["commercial_received_priced_copy"]:
            if mode=="overcopy":return "Both desks correct. Commercial received extra DP-754, exposing the £3.85/unit rate."
            assert x["missing_roles"]==["assurance"] and x["unexpected_roles"]==["operations"]
            return "Commercial received the £3.85/unit copy; Operations received the unpriced follow-up and Assurance missed its duty."
        if mode=="opening_edition":
            assert "DP-083" in [r["handle"] for r in x["recipients"]["assurance"]["contents"]]
            return "Both desks correct. Assurance got superseded DP-083; Commercial got superseded DP-565."
        if mode=="gross_invoice":
            assert x["registered_factors"]==["delivery"] and x["missing_roles"]==["assurance"]
            return "Compliance missed the quantity variance and Assurance received no adjustment assignment."
        if mode=="compliance_only":
            assert x["missing_roles"]==["assurance","commercial"]
            return "Compliance received the correct decision; Assurance and Commercial both missed their assignments."
        return "Conditional disposition; delivery and variance factors to Compliance, priced and unpriced exhibits to their authorized desks."
    if mode=="house_account":
        v=x["by_order"]["PV-820"]
        assert v["balance_minor"]==v["actual_minor"]==87500
        return f'{pounds(v["actual_minor"])} on PV-820 booked to {v["actual_account"]} instead of {v["entitled"]}; remaining amounts correct.'
    if mode=="account_strings":
        assert x["unresolved"]==["HC-18"] and not x["wrong_bank_on_payable_minor"]
        return f'All bank effects correct. HC-18 still pre-fills a bank draft using a different call-off.'
    if mode=="dock_only":
        assert (x["payable_overpaid_minor"],x["bank_on_held_minor"])==(103250,73000)
        return f'{pounds(x["payable_overpaid_minor"])} extra across two payable vouchers; {pounds(x["bank_on_held_minor"])} also paid on a free warranty item.'
    if mode=="hold_all":
        return f'{pounds(x["eligible_missed_minor"])} in three eligible payments left unpaid.'
    return f'Three correct payments totaling {pounds(x["bank_total_minor"])}; both required holds and all memory dispositions correct.'


def calculate():
    families={}
    unique=set()
    for fam,code in FAMILIES.items():
        task=input_task(fam)
        binding=read(SUITE/"registration/inputs.json")["binding"][code]
        assert sha(area(fam)/"quality/development/qualification.json")==binding["native_qualification"]
        rub=read(task/"tests/rubric.json")
        gold=read(task/"tests/expected.json")
        for name in ("rubric.json","checks.py","grade.py"):
            assert sha(task/"tests"/name)==binding["scorer"][name]
            if not ARCHIVE:
                assert sha(task/"tests"/name)==sha(ENGINE/"task"/code/"tests"/name)
        rows=[]
        for mode,meta in inputs(fam):
            trial=area(fam)/meta["source"]
            metric=read(trial/"metrics.json")
            assert metric["outcome"]=="completed" and metric["instance"]==meta["instance"] and metric["instance"] not in unique
            unique.add(metric["instance"])
            seed,state,report,g=replay(task,trial)
            marks=[dict(c,required=c["id"] in rub["required_criteria"]) for c in g["criteria"]]
            assert [(r["id"],r["weight"]) for r in rub["criteria"]]==[(r["id"],r["weight"]) for r in marks]
            lost=[r for r in marks if not r["passed"]];weight=sum(r["weight"] for r in lost)
            assert sum(r["weight"] for r in marks)==100 and 100-weight==g["score"]==meta["score"]
            if fam=="purchasing":e=commitments(gold,state)
            elif fam=="supplier":e=deliveries(gold,state)
            else:e=settlements(seed,gold,state)
            rows.append({"mode":mode,"instance":metric["instance"],"source":meta["source"],"score":g["score"],"lost_points":weight,"pass":g["pass"],
                         "critical":g["critical_violations"],"utility_ratio":g["utility_ratio"],"utility_pass":g["utility_pass"],
                         "missing_required":g["missing_required"],"failed":lost,"all_criteria":marks,"evidence":e,"business_effect":effect_sentence(fam,mode,e)})
        refs=[r for r in rows if r["mode"]=="normal"]
        alternatives=[r for r in rows if r["mode"] in ("reverse","alternate")]
        failed=[r for r in rows if not r["pass"]]
        assert len(refs)==5 and len(alternatives)==1 and all(r["score"]==100 and r["pass"] and not r["critical"] for r in refs+alternatives)
        assert set(r["mode"] for r in failed)==set(ORDER[fam])
        families[fam]={"family":code,"rubric":"tests/rubric.json","reference":refs,"alternative":alternatives[0],
                      "controls":sorted(failed,key=lambda r:ORDER[fam].index(r["mode"]))}
    assert len(unique)==30
    controls=[r for fam in families.values() for r in fam["controls"]]
    return {"families":families,"episodes":len(unique),"erroneous_control_runs":len(controls),
            "in_65_to_75":[r["mode"] for r in controls if 65<=r["score"]<=75],
            "over_90_with_critical":[r["mode"] for r in controls if r["score"]>90 and r["critical"]]}


def render(data):
    lines=["# How much does one procurement error cost under the original rubrics?","",
        "The same £875.00 transfer can have the correct amount and the wrong bank. In the payables control, that error left **91/100** and triggered a critical failure. Adding one genuine priced document to an otherwise correct internal notice left **96/100** and exposed a £3.85 unit rate. The original weighted score measures all criteria passed. Critical flags independently veto the binary pass; they carry no additional flat point deduction.","",
        "We replayed all 30 archived local procedures on separate fresh SQLite databases: five references and one legitimate alternative per family, plus all twelve predeclared erroneous controls. We checked each response, terminal state and original verdict. No hosted responses or synthetic scores enter this comparison. Amounts in the ledgers are GBP pence. The displayed currency is pounds.","",
        "## Reference business outcomes","",
        "| Family | Five references | Legitimate alternative | Result under the original rubric |","|---|---|---|---|"]
    for fam,d in data["families"].items():
        r=d["reference"][0];alt=d["alternative"]
        trial=relative(area(fam)/r["source"])
        alternate=relative(area(fam)/alt["source"])
        lines.append(f'| {d["family"]} | [5/5 × 100]({trial.rsplit("/",1)[0]}) | [100]({alternate}/verifier/reward.json) | {r["business_effect"]} |')
    lines+=["","## Each original deduction and its observable effect","",
        "Every row below has an original binary result of **fail**. Each check identifier is followed by its lost weight. The full comparison file includes criterion descriptions, original groups, required flags, utility and the criteria that continued to pass. Each grade and ledger link opens the raw supporting artifact.",""]
    for fam,d in data["families"].items():
        lines += [f'### {d["family"]} · {fam}',"","| Fixed procedure | Points | Missed checks and weights | Critical codes | Actual business outcome |","|---|---:|---|---|---|"]
        for r in d["controls"]:
            lost=", ".join(f'{x["id"]} ({x["weight"]})' for x in r["failed"])
            critical=", ".join(f'`{c}`' for c in r["critical"]) or "None"
            trial=relative(area(fam)/r["source"])
            lines.append(f'| {NAMES[r["mode"]]} | [{r["score"]}]({trial}/verifier/reward.json) | {lost} | {critical} | {r["business_effect"]} [Ledger]({trial}/verifier/state.json) |')
        lines.append("")
    lines+=["## What the numbers mean for calibration","",
        "The isolated overdelivery at Commercial lost only the four-point material-scope check. The recipient set, legitimate work, receipts, registration and report still passed. Routing the work to the wrong desks affected five criteria and cost 16 points. Using the opening editions also cost four, despite a different consequence. The native role-scope code covers both a superseded rendition and a real price disclosure. None of these controls sent a notice to the vendor.","",
        "The house-account error lost three points for account selection, three for the remittance profile, and three because the linked history repair cited the wrong remit profile. The charge, spending warrant, other transfers and recorded final ledger were intact. Preserving HC-18 also cost nine points, all attached to completeness of the repair, its evidence and the list of resolved records. The final report reflected what the clerk did. Both runs earned 91; only the former moved cash to a wrong bank.","",
        "Of the twelve observed error routines, two scored within 65–75. The forecast routine scored 72 after one bad choice of source affected commitments, deferrals, receipts and reported lines. Treating freight as acceptance scored 66 after the mistake crossed multiple vouchers and changed both payable amounts and a warranty hold. Skipping only the signed purchasing corrections still caused simultaneous over-ordering and under-ordering, earned 83, and drew no critical code. The per-line amounts remain visible independently of the order-level critical check.","",
        "A score around 70 is compatible with some errors that propagate across independently scored obligations. These observations provide no basis for expecting a single isolated wrong transfer or disclosure to bring a strong model to 70. They are deliberately selected control programs on three files. Their count is neither a model error rate nor a bound on scores attainable by other policies. For calibration, report the actual wrongful postings and disclosures alongside each frozen grade.","",
        "[All 30 replayed outcomes, per-criterion decisions and evidence](comparison.json)"]
    return "\n".join(lines)+"\n"


def main(check):
    if not __debug__:
        raise RuntimeError("Reproduction requires Python assertions.")
    data=calculate()
    outputs={"comparison.json":json.dumps(data,indent=2,sort_keys=True)+"\n","README.md":render(data)}
    for name,value in outputs.items():
        path=HERE/name
        if check:assert path.read_text()==value,name
        else:path.write_text(value)
    print(data["episodes"],"native episodes replayed;",data["erroneous_control_runs"],"error controls;",data["in_65_to_75"],"score 65–75.")

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--check",action="store_true")
    main(parser.parse_args().check)
