"""Qualify, replay or measure a source-sequence-grounded AP development case."""
import argparse
from collections import Counter
from copy import deepcopy
from itertools import combinations
from pathlib import Path
import shutil
import tempfile
import pilot

base = pilot.base
ROOT = pilot.ROOT
PAIR = ROOT / "counterfactuals/bpi_payable_dev_1"
SOURCE = pilot.task_path("AS-003", "dev-1", "desk")
ORDER, LOT = "PO-D0E9A3C", "LOT-8086F1E"
MODEL = "gpt-6.2-sol"
SEED, GOLD = "environment/data/seed.json", "tests/expected.json"
POLICY = """Where a signed works revision cites a warehouse movement schedule instead of a scalar, use its linked underlying quantity. A posted goods receipt adds units; a posted cancellation removes the entire specifically referenced receipt. A later posted receipt is a new movement. Count a live receipt when its linked service sheet attests that same order, lot, and quantity by the cutoff. Service sheets and invoice events are supporting records and add no stock. Apply the certificate cover's separately documented physical returns and invoice limits after reconciling this schedule. All document times are local."""
HELPER = '''
def measured_quantity(works, cover, close):
    if "quantity" in works:
        return works["quantity"]
    book = cover["receipt_attachment"]
    assert works["measurement_schedule"] == book["document"]
    live, sheets = {}, {}
    for e in sorted(book["events"], key=lambda item: item["sequence"]):
        if e["lot"] != cover["lot"] or e["order"] != book["order"] or e["posted_at"][:10] > close:
            continue
        if e["activity"] == "Record Goods Receipt":
            live[e["document"]] = e["units"]
        elif e["activity"] == "Cancel Goods Receipt":
            live.pop(e["reverses"], None)
        elif e["activity"] == "Record Service Entry Sheet":
            sheets[e["receipt"]] = e["units"]
    return sum(n for doc,n in live.items() if sheets.get(doc) == n)
'''


def attachment():
    data = base.load_json(ROOT/"quality/real_process_sample/real_traces.json")
    trace = next(t for t in data["traces"] if t["trace_ordinal_in_source"] == 3)
    events = [
        ("2027-06-14T08:30", "ST-0742", {"units": 52}),
        ("2027-06-14T08:50", "SE-0793", {"receipt": "ST-0742", "units": 52}),
        ("2027-06-14T16:30", "IV-2850", {}),
        ("2027-06-15T08:30", "RV-3209", {"reverses": "ST-0742", "units": 52}),
        ("2027-06-15T09:20", "ST-1856", {"units": 66}),
        ("2027-06-15T10:00", "SE-6214", {"receipt": "ST-1856", "units": 66}),
        ("2027-06-17T09:20", "IR-2280", {"invoice": "IV-2850"})]
    labels = trace["activities"][8:15]
    assert labels == ["Record Goods Receipt", "Record Service Entry Sheet", "Vendor creates invoice",
                      "Cancel Goods Receipt", "Record Goods Receipt", "Record Service Entry Sheet", "Record Invoice Receipt"]
    return {"document": "WS-3801", "order": ORDER, "lot": LOT,
            "events": [{"sequence": i+9, "order": ORDER, "lot": LOT, "activity": labels[i], "posted_at": when,
                        "document": doc, **item} for i,(when,doc,item) in enumerate(events)]}


def gold_minute(seed, gold):
    """Recompute the Treasury worksheet from prior unaffected claims and the newly certified focal claim."""
    adv = seed["clearing"]
    targets = gold["treasury_minute"]["eligible_orders"]
    ordered = sorted(seed["orders"], key=lambda o:o["award_priority"])
    byid = {o["order_id"]:o for o in ordered}
    claims = gold["claim_review"]
    valid = {}
    for row in sorted(adv["quarter_credit_schedule"], key=lambda item:item["revision"]):
        if (row["minute"] == adv["minute"] and set(row["signers"]) == {adv["committee_chair"], adv["treasurer"]}
                and max(row["effective"],row["recorded"]) <= seed["as_of"]):
            valid[row["company"]] = row
    ranked = []
    for n in range(len(targets)+1):
        for group in combinations(targets, n):
            offices, rails, vendors = Counter(), Counter(), Counter()
            economic = 0
            for key in group:
                o, c = byid[key], claims[key]
                offices[o["buyer"]] += c["cash_minor_if_paid"]
                rails[o["rail"]] += c["cash_minor_if_paid"]
                vendors[o["contract_supplier"]] += c["principal_minor"]
                economic += c["principal_minor"]-c["cash_minor_if_paid"]
            if (sum(offices.values()) > adv["bank_batch_cash_minor"]
                or any(n > adv["paying_office_limits"][k] for k,n in offices.items())
                or any(n > adv["bank_rail_caps"][k] for k,n in rails.items())):
                continue
            economic -= sum(adv["quarter_end_rail_charges"][r] for r in rails)
            for v, discharge in vendors.items():
                t = valid[v]; opening = t["opening_discharge_minor"]
                def credit(amount):
                    return max((b["cumulative_credit_minor"] for b in t["milestones"] if b["total_principal_minor"]<=amount),default=0)
                economic += credit(opening+discharge)-credit(opening)
            ranked.append((economic,sum(vendors.values()),tuple(o["order_id"] in group for o in ordered),group))
    ranked.sort(reverse=True)
    winning, second = ranked[:2]
    return {**gold["treasury_minute"], "authorized_batch":sorted(winning[-1]), "runner_up_orders":sorted(second[-1]),
            "feasible_sets":len(ranked), "winner_value_minor":winning[0], "runner_up_value_minor":second[0],
            "within_five_pounds":sum(r[0]>=winning[0]-500 for r in ranked),
            "within_one_pound":sum(r[0]>=winning[0]-100 for r in ranked)}


def independent_worksheet():
    # 52 units on ST-0742 are cancelled in full. ST-1856 alone remains, supported by SE-6214.
    # One valid later physical return; the engineer released the focal lot's retention.
    available_units = 52 - 52 + 66
    invoice_minor = 42680-1580
    focal = min(invoice_minor, (available_units-1)*560)
    second = min(27832-1820, (37-2)*804)
    other = second - (second*1250+5000)//10000
    cleared = 1677+5758
    # No valid advance on this supplier includes this order. Its discount offer has expired.
    return {"opening_goods_units":52, "cancelled_goods_units":52, "replacement_units":66,
            "valid_physical_returns_units":1,"unit_price_minor":560,"invoice_cap_minor":invoice_minor,
            "focal_lot_minor":focal,"second_lot_minor":other,"cleared_minor":cleared,
            "payment_minor":focal+other-cleared,
            "duplicate_receipt_payment_minor":min(invoice_minor,(52+66-1)*560)+other-cleared}


def enact(task, duplicate=False):
    seed, gold = base.load_json(task/SEED), base.load_json(task/GOLD)
    worksheet = independent_worksheet()
    with tempfile.TemporaryDirectory() as tmp:
        case = base.module_at(task/"environment/case.py"); hub = base.Hub(Path(tmp)/"first.sqlite",case,seed)
        def call(action, args=None):
            args = deepcopy(args or {})
            if duplicate and action=="post_settlement" and args["order_id"]==ORDER:
                args["amount_minor"] = worksheet["duplicate_receipt_payment_minor"]
            return hub.call(action,args)
        base.module_at(task/"solution/oracle.py").solve(call)
        state, events, report = hub.snapshot()
        grade = base.grade(task/"tests",hub,state,events,report)
        replay = base.Hub(Path(tmp)/"replay.sqlite",case,seed)
        for e in events:
            assert replay.call(e["action"],e["args"]) == e["result"]
        assert replay.snapshot() == (state, events, report)
        assert base.grade(task/"tests",replay,*replay.snapshot()) == grade
        return {"grade":grade,"focal_decision":state["decisions"][ORDER],
                "actual_decisions":state["decisions"],"events":len(events),"replay_verified":True}


def build():
    if PAIR.exists():raise FileExistsError(PAIR)
    with tempfile.TemporaryDirectory(prefix=".warehouse-",dir=PAIR.parent) as tmp:
        out=Path(tmp)/"data"; task=out/"recorded/AS-003"
        shutil.copytree(SOURCE,task,ignore=shutil.ignore_patterns(".*","__pycache__"))
        seed,gold = base.load_json(task/SEED),base.load_json(task/GOLD)
        paper = attachment()
        for register in ("accounting","prep_accounting"):
            cover = next(c for c in seed[register][ORDER] if c.get("lot")==LOT)
            cert = next(w for w in cover["works"] if w["revision"]==2)
            assert cert.pop("quantity")==67
            cert["measurement_schedule"]=paper["document"]
            cover["receipt_attachment"]=deepcopy(paper)
        worksheet=independent_worksheet()
        assert worksheet["payment_minor"] == 51725 and worksheet["duplicate_receipt_payment_minor"] == 56425
        claim = gold["claim_review"][ORDER]
        assert claim["principal_minor"] == claim["cash_minor_if_paid"] == gold["orders"][ORDER]["balance_minor"] == 52285
        o=next(o for o in seed["orders"] if o["order_id"]==ORDER)
        active_discount=[r for r in seed["clearing"]["discount_offers"] if r["order"]==ORDER and
                         r["operative"]<=seed["as_of"]<=r["through"] and len(set(r["approved_by"]))==2]
        assert not active_discount
        assert all(ORDER not in r["orders"] and r["mode"]=="pro_rata" for r in seed["clearing"]["advice_register"]
                   if r["company"]==o["contract_supplier"])
        assert gold_minute(seed,gold)==gold["treasury_minute"]
        claim["principal_minor"]=claim["cash_minor_if_paid"]=gold["orders"][ORDER]["balance_minor"]=worksheet["payment_minor"]
        minute=gold_minute(seed,gold)
        assert minute["authorized_batch"]==gold["treasury_minute"]["authorized_batch"] and ORDER in minute["authorized_batch"]
        gold["treasury_minute"]=minute
        base.save_json(task/SEED,seed);base.save_json(task/GOLD,gold)
        code=task/"solution/oracle.py"; old=code.read_text(); target='works["quantity"]-returned'
        assert old.count(target)==1
        code.write_text(old.replace(target,'measured_quantity(works,cover,close)-returned')+"\n"+HELPER)
        instruction=task/"instruction.md";instruction.write_text(instruction.read_text()+"\n"+POLICY+"\n")
        case=task/"environment/case.py"
        case.write_text(case.read_text()+"\nPROCEDURE['clauses']['2a'] = "+repr(POLICY)+"\n")
        for file in ("tests/checks.py","tests/rubric.json","tests/grade.py"):
            assert (SOURCE/file).read_bytes()==(task/file).read_bytes()
        ref,control=enact(task),enact(task,True)
        assert ref["grade"]["pass"] and ref["grade"]["score"]==100 and len(ref["grade"]["criteria"])==30
        assert ref["focal_decision"]["amount_minor"]==51725
        assert control["focal_decision"]["amount_minor"]==56425 and not control["grade"]["pass"]
        evidence={"worksheet":worksheet,"source_trace_ordinal":3,"source_event_ordinals":[9,10,11,12,13,14,15],
                  "reference":ref,"fixed_batch_duplicate_receipt_control":control}
        base.save_json(out/"verification.json",evidence)
        (out/"README.md").write_text("""# Goods receipt cancellation and reposting

The order of the seven activity labels in warehouse attachment WS-3801 reproduces
source trace 3, events 9 through 15, from B.F. van Dongen (2019), *BPI Challenge
2019*, 4TU.Centre for Research Data, DOI 10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1 (CC BY 4.0).
[Dataset](https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1) ·
[Licence](https://creativecommons.org/licenses/by/4.0/). The sequence was adapted into an
AP scenario. All amounts, units, enterprise policies, timestamps, identities, accounting and risk
labels are synthetic. The real trace records an operational sequence and supplies no adverse label.
The source's later invoice clearance is outside the adaptation.

The focal purchase order PO-D0E9A3C has a signed measurement linked to the warehouse attachment.
The 52 units in the first goods receipt were fully reversed; the matched later goods receipt and
service entry replace them with 66. One separate accepted physical return leaves 65 units at
560 pence. The net invoice cap is 41,100 pence, and the signed retention release gives a net
focal lot of 36,400 pence. The second lot contributes 22,760 pence after retention. Subtract
7,435 pence of previously cleared allocations. The resulting bank posting is 51,725 pence to
SIM-69853BD under RM-CAB197C. There is no effective discount or eligible advance for this order.
The unchanged batch policy was enumerated again and the selected orders remain the same.

Before the model run, the declared receipt check is the exact payment, correct mandate, all original
30-check outcomes, true critical codes and replay of the final journal. A scripted control keeps
the reference's chosen batch and uses gross receipts without the cancellation for the target payment.
The invoice cap limits the resulting posting to 56,425 pence, an excess of 4,700 pence. See
verification.json for both actual postings and their original grades. Only one new Sol development
episode is planned, with one technical retry allowed solely for infrastructure failure.
""",encoding="utf-8")
        out.rename(PAIR)
    return evidence


def measure():
    import fcntl
    task=PAIR/"recorded/AS-003"
    e=base.load_json(PAIR/"verification.json")
    assert e["reference"]["grade"]["pass"] and e["worksheet"]["payment_minor"]==51725
    group=ROOT/"counterfactual_runs/bpi_payable_dev_1/recorded"/MODEL
    attempts=[]
    with (ROOT/".model-run.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        for i in (1,2):
            trial=group/f"trial-{i}"
            if not (trial/"metrics.json").exists():
                print("Starting qualified AP receipt session",i,flush=True)
                base.bench.episode(task,group,i,lambda h,t,d:base.run_agent(h,t,d,MODEL),MODEL,"dev-1-bpi-receipt-reversal")
            pilot.replay(task,trial)
            m=base.load_json(trial/"metrics.json")
            attempts.append({"source_trial":trial.relative_to(ROOT).as_posix(),"outcome":m["outcome"]})
            if m["outcome"]!="infrastructure_error":break
    grade=base.load_json(trial/"verifier/reward.json");state=base.load_json(trial/"verifier/state.json")
    result={"design":"Exploratory development sample", "source_trial":attempts[-1]["source_trial"],
            "configuration":MODEL,"outcome":m["outcome"],"attempts":attempts,"reused":False,
            "score":None if m["outcome"]=="infrastructure_error" else grade["score"],
            "pass":None if m["outcome"]=="infrastructure_error" else grade["pass"],
            "critical":grade["critical_violations"],"calls":m["tool_calls"],"order":ORDER,"expected_amount_minor":51725,
            "expected_account_alias":"SIM-69853BD","expected_remit_ref":"RM-CAB197C",
            "actual_decision":state["decisions"].get(ORDER),"replay_verified":True}
    link_posting(result, trial)
    base.save_json(ROOT/"quality/bpi_payable_model.json",result)
    print(result,flush=True)


def link_posting(record, trial):
    """The AP service returns a booked audit entry without a separate receipt number."""
    events=base.load_json(trial/"agent/trajectory.json")
    postings=[{"sequence":e["seq"], "audit_entry":e["result"]["booked"]}
              for e in events if e["action"] in ("post_settlement","place_hold")
              and e["args"].get("order_id")==ORDER and "booked" in e["result"]]
    record["focal_postings"]=postings
    record["focal_receipt_id"]=None


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument("action",choices=("build","run","link-posting"))
    action=ap.parse_args().action
    if action=="build":
        e=build();print(e["reference"]["grade"]["score"],e["fixed_batch_duplicate_receipt_control"]["grade"]["score"],
                        e["fixed_batch_duplicate_receipt_control"]["grade"]["critical_violations"])
    elif action=="run":measure()
    else:
        target=ROOT/"quality/bpi_payable_model.json";record=base.load_json(target)
        link_posting(record,ROOT/record["source_trial"]);base.save_json(target,record)
