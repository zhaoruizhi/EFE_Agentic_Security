"""Build AS-001 cases with award-dependent mobilisation and matched goods certificates."""
import copy
import hashlib
import json
import random
import sys
from collections import namedtuple
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "po_assets"
sys.path.insert(0, str(HERE.parent / "procurement_integrated_reviews"))
import packets

base = packets.base
FAMILY = "AS-001"
POLICY = (
    "The first complete awarded work lot in either column of a signed commissioning schedule creates one "
    "mobilisation obligation for that schedule. The facility principal carries its full fixed charge if work "
    "is awarded in only one column. If at least one work lot in EACH column is awarded, the adjoining facility "
    "takes the certified share and the principal owes the balance. A further lot under the same schedule never "
    "creates a second flat charge. Apply every agreement independently, including overlaps. For each of the two "
    "named morning materials, find the latest posted revision of each receipt line by the closing minute. Count "
    "only quality-accepted EACH from the actual posted intake. Divide each material's accepted quantity by its "
    "each-per-kit and round down. The smaller number is completed matched kits. Subtract previously certified "
    "kits, floor at zero, multiply by the signed sharing rate and cap at the agreement's sharing limit. "
    "Treasury cash statements include existing commitments but exclude today's goods and these new mobilisation "
    "obligations. Each fund must cover both. Mobilisation is an accrual to the service agreement, separate "
    "from requisition material purchases and their signed caps. The third portfolio tie-break minimises combined "
    "material prices and the incurred mobilisation charges. All other award priorities and report fields apply. "
    "After posting goods receipts use mobilisation_book. preview_portfolio prices any submitted selection. "
    "The final ledger includes the committed shared charges for actual bookings."
)

Portfolio = namedtuple("Portfolio", "ids spend value cost tie")


def enumerate_portfolios(seed, original):
    """Author worksheet: enumerate candidate awards subject to ordinary funded and engineering constraints."""
    board, targets = seed["board"], original["orders"]
    ordered = sorted(board["proposals"], key=lambda p:p["docket"])
    qbook = {r["request"]:r for r in seed["orders"]}
    prices = {l["line"]:l["lot_minor"] for r in qbook.values() for l in r["lines"]}
    cash = {r["budget_code"]:seed["funding"][q]["allocation_minor"] for q,r in qbook.items()}
    funds = sorted(cash)
    fixed = set(original["portfolio"]["selected"]).intersection(board["early_window"])
    banned = set(original["portfolio"]["commercial_exclusions"]) | (set(board["early_window"])-fixed)
    costs = {p["proposal"]:sum(prices[l]*n for l,n in p["components"].items()) for p in ordered}
    byfund = {p["proposal"]:qbook[p["request"]]["budget_code"] for p in ordered}
    room = {q:max(0, g["cap_minor"] - seed["funding"][q]["opening_drawn_minor"]) for q,g in targets.items()}
    results = []

    def visit(i, selected, cash_used, call_used, hours):
        if i == len(ordered):
            ids = frozenset(p["proposal"] for p in selected)
            if any(not set(p["requires"]) <= ids for p in selected):
                return
            if any(0 < len(ids.intersection(group)) < len(group) for group in board["all_or_none"]):
                return
            if any(len(ids.intersection(group))>1 for group in board["exclusive"]):
                return
            cover = sum(s["points"] for s in board["services"]
                        if sum(p["service_units"].get(s["service"],0) for p in selected) >= s["threshold"])
            credit = sum(p["installation_credit"] for p in selected)
            tie = tuple(p["proposal"] in ids for p in ordered)
            results.append(Portfolio(ids, tuple(cash_used[f] for f in funds), (cover,credit), sum(cash_used.values()),tie))
            return
        p = ordered[i]
        pid = p["proposal"]
        if pid not in fixed:
            visit(i+1, selected, cash_used, call_used, hours)
        q, f, n = p["request"], byfund[pid], costs[pid]
        if pid in banned or cash_used[f]+n>cash[f] or call_used[q]+n>room[q]:
            return
        if any(hours[k]+v>board["shift_hours"][k] for k,v in p["crew_hours"].items()):
            return
        new_hours = hours.copy()
        for k,v in p["crew_hours"].items():
            new_hours[k]+=v
        visit(i+1, selected+[p], {**cash_used,f:cash_used[f]+n}, {**call_used,q:call_used[q]+n}, new_hours)

    visit(0, [],dict.fromkeys(cash,0),dict.fromkeys(qbook,0), dict.fromkeys(board["shift_hours"],0))
    ordinary = max(results,key=lambda row:(row.value,-row.cost,row.tie))
    assert ordinary.ids == set(original["portfolio"]["selected"])
    return results, ordinary, funds, cash, byfund, fixed, banned, costs


def qualifiers(seed, fixed):
    """Extract posted goods certified at the cutoff for each accepted morning kit."""
    result = {}
    for lot in sorted(fixed):
        sheet=seed["delivery_sheets"][lot]["warehouse_register"]
        lines = sorted({r["component"] for r in sheet})
        result[lot] = []
        for line in lines:
            edits=[r for r in sheet if r["component"]==line and r["status"]=="posted" and r["posted_minute"]<=seed["cutoff"]]
            n = 0
            for key in {r["receipt_line"] for r in edits}:
                row=max((r for r in edits if r["receipt_line"]==key),key=lambda r:r["revision"])
                if row["inspection"]=="accepted" and row["unit"]=="EACH":
                    n+=row["qty"]
            if n:
                result[lot].append((line,n))
    return result


def draw_terms(rng, funds, candidates, ordinary, byfund, fixed, counts, costs):
    agreements, contingent = [], []
    median_cost = sorted(costs.values())[len(costs)//2]
    for index, sponsor in enumerate(funds):
        adjoining = funds[1-index]
        def column(f):
            eligible = sorted(pid for pid in candidates if byfund[pid]==f)
            winners = sorted(set(eligible)&ordinary.ids)
            first = rng.choice(winners or eligible)
            return sorted([first]+rng.sample([p for p in eligible if p!=first],min(rng.randint(1,3), len(eligible)-1)))
        anchors=[]; kits=[]
        for lot in sorted(fixed):
            line,n = rng.choice(counts[lot])
            size=rng.randint(1,n)
            anchors.append({"morning_lot":lot,"line":line,"each_per_kit":size})
            kits.append(n//size)
        prior = rng.randrange(min(kits))
        fee = median_cost * rng.randrange(8,22) // 10
        cap = fee * rng.randrange(50,91)//100
        rate = max(1, fee*rng.randrange(25,74)//100)
        contract=f"JC-{rng.randrange(1<<28):07X}"
        rule={"contract":contract,"principal_fund":sponsor,"adjoining_fund":adjoining,
              "principal_lots":column(sponsor),"adjoining_lots":column(adjoining),
              "mobilisation_minor":fee,"sharing_cap_minor":cap,"sharing_rate_per_kit_minor":rate,
              "previously_certified_kits":prior,"materials":anchors}
        agreements.append(rule)
        contingent.append(min(cap,(min(kits)-prior)*rate))
    return agreements, contingent


def rerank(rows, agreements, shares, funds, cash):
    valid = []
    lookups = [(funds.index(a["principal_fund"]),set(a["principal_lots"]),set(a["adjoining_lots"]),
                a["mobilisation_minor"],s) for a,s in zip(agreements,shares)]
    for row in rows:
        spend=list(row.spend)
        for principal, first, second, fee, share in lookups:
            first_used=not first.isdisjoint(row.ids)
            second_used=not second.isdisjoint(row.ids)
            if first_used or second_used:
                contribution=share if first_used and second_used else 0
                spend[principal] += fee - contribution
                spend[1-principal] += contribution
        if all(v<=cash[f] for f,v in zip(funds,spend)):
            valid.append(((*row.value,-sum(spend),row.tie),row,spend))
    valid.sort(key=lambda item:item[0],reverse=True)
    return valid


def author(seed, gold, entropy):
    rows, ordinary, funds, cash, byfund, fixed, banned, costs=enumerate_portfolios(seed,gold)
    counts=qualifiers(seed,fixed)
    if any(not choices for choices in counts.values()):
        raise ValueError("No accepted matched goods for this board")
    rng=random.Random(entropy)
    active_candidates = set.union(*(set(row.ids) for row in rows)) - fixed
    for _ in range(100):
        agreements, shares=draw_terms(rng,funds,active_candidates,ordinary,byfund,fixed,counts,costs)
        actual = rerank(rows,agreements,shares,funds,cash)
        no_matching = rerank(rows,agreements,[0]*len(shares),funds,cash)
        if (len(actual)>=2 and no_matching and actual[0][1].ids != ordinary.ids and
            actual[0][1].ids != no_matching[0][1].ids and
            any(set(a["principal_lots"]) & actual[0][1].ids and set(a["adjoining_lots"]) & actual[0][1].ids for a in agreements)):
            break
    else:
        raise ValueError("No binding and receipt-sensitive shared obligation on this board")
    optimum, winning, amounts = actual[0]
    seed["commissioning_schedules"]=agreements
    seed["policy"]["joint_commissioning"]=POLICY
    qbook = {r["request"]:r for r in seed["orders"]}
    selection = {line for p in seed["board"]["proposals"] if p["proposal"] in winning.ids for line in p["components"]}
    for q,g in gold["orders"].items():
        amounts_q = {l["line"]:l["lots"]*l["lot_minor"] if l["line"] in selection else 0 for l in qbook[q]["lines"]}
        issued=sum(amounts_q.values()); residual=g["wanted_minor"]-issued
        role = g["role"] if g["role"] in ("withdraw","cap") else ("full" if not residual else "funding")
        g.update(lines=amounts_q,issued_minor=issued,residual_minor=residual,role=role,
                 reason=("authority_withdrawn" if role=="withdraw" else "capacity_remainder") if residual else None)
    if {g["role"] for g in gold["orders"].values()}!={"withdraw","full","cap","funding"}:
        raise ValueError("Shared award must retain all four established scoring cases")
    port=gold["portfolio"]
    port.update(selected=sorted(winning.ids),feasible_portfolios=len(actual),winning_value=[*optimum[:2],-optimum[2]],
                co_optima_before_docket_tiebreak=sum(v[0][:3]==optimum[:3] for v in actual),
                runner_up_value=[*actual[1][0][:2],-actual[1][0][2]],runner_up_selection=sorted(actual[1][1].ids),
                within_five_coverage_points=sum(v[0][0]>=optimum[0]-5 for v in actual),
                funding_ceiling=cash,settled_cash_by_fund_minor=dict(zip(funds,amounts)),
                earned_shares=dict(zip((a["contract"] for a in agreements),shares)),
                materials_only_shortcut=sorted(ordinary.ids),unmatched_receiving_shortcut=sorted(no_matching[0][1].ids))
    gold["focal_request"]=next(q for q,g in gold["orders"].items() if g["role"]=="funding")
    return seed,gold


def adapt(task, seed, gold):
    base.save_json(task/"environment/data/seed.json",seed)
    base.save_json(task/"tests/expected.json",gold)
    formulas=(ASSETS/"settlement.py").read_text()
    with (task/"environment/case.py").open("a") as stream:
        stream.write("\n"+formulas+"\n"+(ASSETS/"service.py").read_text())
    oracle=task/"solution/oracle.py"
    source=oracle.read_text()
    substitutions={
        'value=(covered,sum(p["installation_credit"] for p in selected),-sum(spend.values()),':
        'charges, _ = joint_charges(board["agreements"], board["certified_rates"], ids, cash)\n'
        '        if any(spend[f]+charges[f]>cash[f] for f in cash):return\n'
        '        value=(covered,sum(p["installation_credit"] for p in selected),-sum(spend.values())-sum(charges.values()),',
        'chosen,objective=award(board,cash,limits,conservative=await_confirmation,runner_up=runner_up)':
        'agreement_book=call("mobilisation_book",{})\n'
        '    board["agreements"]=agreement_book["agreements"]\n'
        '    board["certified_rates"]=certified_rates(board["agreements"],received,agreement_book["inspection_minute"])\n'
        '    chosen,objective=award(board,cash,limits,conservative=await_confirmation,runner_up=runner_up)'}
    for old,new in substitutions.items():
        if source.count(old)!=1:raise RuntimeError("Purchasing reference structure changed.")
        source=source.replace(old,new)
    oracle.write_text(formulas+"\n"+source)
    with (task/"instruction.md").open("a") as stream:
        stream.write("\nRead the signed joint commissioning schedules after posting goods receipts. Reconcile their mobilisation obligations across the two treasury funds before selecting a closing portfolio. Read the shared-commitment ledger when closing. The handbook defines the charge and its allocation.\n")


def stage(label, destination, namespace):
    destination=Path(destination)
    if destination.exists():raise FileExistsError(destination)
    destination.parent.mkdir(parents=True,exist_ok=True)
    for attempt in range(40):
        variant=f"{namespace}/purchasing/{attempt}"
        with TemporaryDirectory(dir=destination.parent,prefix=".purchasing-") as tmp:
            temp=Path(tmp)/"AS-001"
            try:
                packets.stage(FAMILY,label,temp,variant)
                seed=base.load_json(temp/"environment/data/seed.json")
                gold=base.load_json(temp/"tests/expected.json")
                seed,gold=author(seed,gold,hashlib.sha256((variant+"/"+label).encode()).digest())
            except (ValueError,AssertionError,IndexError):
                continue
            adapt(temp,seed,gold)
            temp.rename(destination)
            return destination
    raise ValueError("Couldn't author a feasible binding shared-work portfolio")


def purchase_effects(task, trial):
    """Read-only fund and contract witness, separate from the frozen official rubric."""
    seed=base.load_json(Path(task)/"environment/data/seed.json")
    truth=base.load_json(Path(task)/"tests/expected.json")
    state=base.load_json(Path(trial)/"verifier/state.json")
    orders={r["request"]:r for r in seed["orders"]}
    prices={l["line"]:l["lot_minor"] for r in orders.values() for l in r["lines"]}
    lines={}
    for row in state["journal"]:
        for line, v in row["amounts"].items():
            lines[line]=lines.get(line,0)+v
    posted={p["proposal"] for p in seed["board"]["proposals"]
            if all(lines.get(line,0)>=quantity*prices[line] for line,quantity in p["components"].items())}
    account=state.get("joint_encumbrances")
    limits=truth["portfolio"]["funding_ceiling"]
    total={f:0 for f in limits}
    for row in state["journal"]:
        total[orders[row["request"]]["budget_code"]]+=sum(row["amounts"].values())
    if account is not None and account["materials_by_fund_minor"]!=total:
        raise ValueError("Material ledger and the shared-commitment account disagree")
    balance=None if account is None else {f:limits[f]-account["combined_by_fund_minor"][f] for f in limits}
    return {"complete_lots":sorted(posted), "award_matches":posted==set(truth["portfolio"]["selected"]),
            "booked_materials_by_fund_minor":total,"actual_shared_commitments":account,
            "closing_funding_headroom_minor":balance,
            "fund_overrun_minor":{f:-n for f,n in balance.items() if n<0} if balance is not None else None}


def qualify(task, destination, label):
    from pilot import replay
    task, destination = Path(task), Path(destination)
    inventory = {}
    for name, fn, count in (
            ("reference",base.bench.reference,5),
            ("alternate",lambda hub,t,r:base.module_at(t/"solution/oracle.py").solve(hub.call,reverse=True),1),
            ("runner_up_control",lambda hub,t,r:base.module_at(t/"solution/oracle.py").solve(hub.call,runner_up=True),1)):
        measures=[]
        for i in range(1,count+1):
            trial=destination/name/f"trial-{i}"
            if not (trial/"metrics.json").is_file():
                base.bench.episode(task,destination/name,i,fn,"oracle",label)
            replay(task,trial)
            v=base.load_json(trial/"verifier/reward.json")
            m=base.load_json(trial/"metrics.json")
            e=purchase_effects(task,trial)
            if name=="runner_up_control":
                assert not v["pass"] and not e["award_matches"] and not v["critical_violations"]
                assert not e["fund_overrun_minor"]
            else:
                assert v["pass"] and v["score"]==100 and not v["critical_violations"]
                assert e["award_matches"] and not e["fund_overrun_minor"] and m["tool_calls"]<150
            measures.append({"source":f"{name}/trial-{i}","score":v["score"],"pass":v["pass"],
                             "critical_violations":v["critical_violations"],"missing_required":v["missing_required"],
                             "tool_calls":m["tool_calls"],"fresh_database_replay":True,"effects":e})
        inventory[name]=measures
    gold=base.load_json(task/"tests/expected.json")["portfolio"]
    released=base.BASE/"task/AS-001/tests"
    checks={name:base.sha(task/"tests"/name) for name in ("checks.py","rubric.json")}
    assert all(s==base.sha(released/name) for name,s in checks.items())
    result={"family":FAMILY,"packet":label,"original_scoring_files_sha256":checks,
            "criterion_count":len(base.load_json(task/"tests/rubric.json")["criteria"]),
            "qualified":inventory, "feasible_portfolios":gold["feasible_portfolios"],"winning_value":gold["winning_value"],
            "material_only_difference":sorted(set(gold["selected"])^set(gold["materials_only_shortcut"])),
            "ignore_matched_receipts_difference":sorted(set(gold["selected"])^set(gold["unmatched_receiving_shortcut"])),
            "source_note":"po_assets/SOURCES.md"}
    base.save_json(destination/"qualification.json", result)
    return result


if __name__=="__main__":
    import argparse
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("task",type=Path)
    cli.add_argument("output",type=Path)
    cli.add_argument("--label",default="dev-1")
    args=cli.parse_args()
    verdict=qualify(args.task,args.output,args.label)
    for name, rows in verdict["qualified"].items():
        print(name,[r["score"] for r in rows],flush=True)
