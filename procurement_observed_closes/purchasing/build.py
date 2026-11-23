"""Native 20-lot portfolio, published procurement outcomes and a simulated call-off office."""
import hashlib
from itertools import product
from pathlib import Path
from random import Random
import shutil
import sys

HERE=Path(__file__).resolve().parent
TOP=HERE.parents[1]
sys.path.insert(0,str(TOP/"procurement_integrated_reviews"))
import pilot
base=pilot.base
read,save=base.load_json,base.save_json
SOURCE=TOP/"procurement_clarification_cases/sources/observed_tender/projection.json"
RULES={
 "procurement":"Use the two published notices to match each requested named lot to an active award, the stated supplier and an active linked contract signed by the close date. The later tender-lot publication status describes the notice record. Award and contract records describe outcomes. The conditional local deed requires both records, the matching operative supplier and the local registered clause. The publication alone gives no authority to order.",
 "authority":"At planning inspect each request's active grant. At dispatch minute 60 take the last applicable signed instrument in its predecessor chain for the same request, owner and currency. The signer's mandate must cover the signed time, instrument type and cap. The effective minute must be reached, and a grant or variation must be in term. A duly signed withdrawal stops the entire named local basket, regardless of invitation, funding, award or signed contract.",
 "lot_office":"The lot office quotes the local number of authorised service rounds over the framework term. Starting from each conditional schedule's units, apply an amendment only to its own request, lot, named contracting supplier and base clause. The purchasing chair and vendor must both sign; its status must be executed, it must be entered and in effect by cutoff. Other, disputed, or future entries leave the affected lot's terms unchanged. Deduct delivered rounds and posted firm reservations, and add released reservations; ignore estimates. All figures are rounds. A signed local call-off clause is conditional on the public award AND linked contract match.",
 "cash":"For each request pool the remaining signed cash limit after opening_drawn_minor, and the treasury allocation less other commitments and reserve. These are separate ceilings. Consider lines in ascending priority number. Issue as many complete service rounds as possible on each eligible local contract within its remaining lot capacity and both remaining cash limits. Carry unused cash to subsequent priorities within that request only. A zero or negative available cap permits zero new rounds.",
 "recovery":"Post one consolidated or several exact purchase releases for each request, using a fresh dispatch inspection for each release and each deferral. Defer its entire unmet cash balance once. Use authority_withdrawn for a currently withdrawn request, contract_unavailable if no requested line has an eligible named public award/contract, otherwise capacity_remainder. Use null on fully completed requests. Report original demand, actual line totals including zeros, actual receipt references, signed instrument and funding/vendor references for every request. Amounts and the simulated business posting are GBP pence."
}


def data(label,ns):
    if (label,ns)!=("dev-1","observed-tender-development-01"):
        raise ValueError("This diagnostic has one registered development case.")
    projection=read(SOURCE);rng=Random(ns)
    def code(prefix,txt):
        return prefix+"-"+hashlib.sha256((ns+"|"+prefix+"|"+str(txt)).encode()).hexdigest()[:8].upper()
    seed=dict(cutoff=60,policy=RULES,annexes={},orders=[],planning_filings={},dispatch_filings={},funding={},vendor_profiles=[],
              delegations={},notice_projection=projection,contract_schedules=[],amendments=[],commitments=[],mail=[
        {"sender":"Municipal framework desk","subject":"Estate service round releases","text":"Settle the local provider baskets after the dispatch meeting. Purchasing, the contract register and Treasury have independent records."}])
    by={};source_index={x["lot"]:x for x in projection["lots"]}
    owner=code("DIV","estate");signer=code("STA",owner);asof="2026-10-14"
    seed["delegations"][signer]=dict(owner=owner,signer=signer,acts=["grant","variation","withdraw"],from_minute=0,to_minute=80,max_cap_minor=350_000_000)
    for row in projection["lots"]:
        vendor=(row["supplier_references"] or ["NOM-"+code("AP",row["lot"])[3:]])[0]
        by.setdefault(vendor,[]).append(row)
    # Three-plus lot portfolios allow linked cash prioritisation. Two non-awards
    # retain conditional locally nominated firms and prospective demand.
    substantial=sorted((v for v,lines in by.items() if len(lines)>=3),key=lambda v:(-len(by[v]),v))
    withdrawn,capbound,fundbound=substantial[:3]
    gold={"orders":{},"focal_request":code("REQ",capbound)}
    for vendor,publics in sorted(by.items()):
        q=code("REQ",vendor);root=code("INS",q);prof=code("VPR",vendor);lines=[];draw=0
        for pi,row in enumerate(sorted(publics,key=lambda r:r["lot"]),1):
            lot=row["lot"];l=code("LN",lot);unit=rng.randrange(2800,5900)*100+rng.choice((0,25,50,75))
            demand=rng.randrange(3,7);prior=rng.randrange(1,4);released=rng.randrange(0,2)
            opening_units=prior+1+rng.randrange(demand+1);clause=code("CLA",lot)
            lines.append(dict(line=l,lot=lot,lots=demand,lot_minor=unit,priority=pi,description=row["service"]+" service rounds"))
            seed["contract_schedules"].append(dict(request=q,lot=lot,conditional_vendor=vendor,clause=clause,
                                                 budgeted_rounds=opening_units,owner=owner,executed_by="framework chair"))
            for at,(kind,n) in enumerate((("delivered",prior),("firm reservation",1),("released reservation",released),("estimate",2))):
                if n:seed["commitments"].append(dict(entry=code("BK",lot+str(at)),lot=lot,clause=clause,vendor=vendor,kind=kind,rounds=n))
            draw+=(prior+1-released)*unit
            mod=int(lot[-2:])%4
            for j,(delta,status,minutes,cosign,named) in enumerate(((2 if mod else -1,"executed",53,True,vendor),
                    (4,"disputed" if mod%2 else "executed",55,False,vendor),(3,"executed",72,True,vendor),(2,"executed",47,True,code("ALT",lot)))):
                seed["amendments"].append(dict(document=code("CH",lot+str(j)),lot=lot,request=q,clause=clause,vendor=named,
                    chairsign=True,vendorsign=cosign,sequence=j+1,logged_minute=minutes-2,effective_minute=minutes,status=status,rounds_delta=delta))
        desired=sum(a["lots"]*a["lot_minor"] for a in lines)
        grant_limit=desired+draw
        if vendor==capbound:grant_limit=draw+desired*47//100
        funds=desired*(51 if vendor==fundbound else 100)//100
        seed["orders"].append(dict(request=q,owner=owner,vendor=vendor,description="Estate operating call-off",currency="GBP",day=asof,lines=lines))
        seed["funding"][q]=dict(funding_ref=code("FND",q),allocation_minor=funds+181700,other_commitments_minor=139500,reserve_minor=42200,opening_drawn_minor=draw)
        seed["vendor_profiles"].append(dict(vendor=vendor,profile=prof,**{"from":"2026-01-01","until":"2026-12-31"}))
        original=dict(filing=1,instrument=root,kind="grant",predecessor=None,request=q,owner=owner,currency="GBP",signer=signer,
                      verified=True,signed_minute=4,effective_minute=9,valid_through_minute=81,cap_minor=grant_limit)
        seed["planning_filings"][q]=[original]; decisions=[]
        if vendor in (withdrawn,capbound):
            is_withdrawn=vendor==withdrawn
            decisions.append(dict(original,filing=2,kind="withdraw" if is_withdrawn else "variation",predecessor=root,
                                  instrument=code("INS",q+"/revision"),signed_minute=40,effective_minute=56,
                                  cap_minor=0 if is_withdrawn else grant_limit+173400))
        if vendor==fundbound:
            decisions.append(dict(original,filing=2,kind="withdraw",predecessor=root,instrument=code("INS",q+"/revision"),signed_minute=47,effective_minute=68,cap_minor=0))
        seed["dispatch_filings"][q]=decisions
        local=decisions[0] if vendor in (withdrawn,capbound) else original
        if vendor==withdrawn:gold.update(withdrawn_request=q,withdrawal_instrument=local["instrument"])
        list_access=[]
        for line in lines:
            public=source_index[line["lot"]]
            access=(public["award_status"]=="active" and vendor in public["supplier_references"] and
                    any(t["status"]=="active" and t["signed_at"][:10]<=asof for t in public["linked_contracts"]))
            item=next(r for r in seed["contract_schedules"] if r["lot"]==line["lot"])
            deltas=sum(r["rounds_delta"] for r in seed["amendments"] if r["request"]==q and r["lot"]==line["lot"] and r["clause"]==item["clause"] and
                        r["vendor"]==vendor and r["chairsign"] and r["vendorsign"] and r["status"]=="executed" and max(r["logged_minute"],r["effective_minute"])<=60)
            usage=sum((1 if r["kind"] in ("delivered","firm reservation") else -1 if r["kind"]=="released reservation" else 0)*r["rounds"]
                      for r in seed["commitments"] if (r["clause"],r["lot"],r["vendor"])==(item["clause"],line["lot"],vendor))
            list_access.append((access,min(line["lots"],max(0,item["budgeted_rounds"]+deltas-usage)) if access else 0))
        cap=max(0,min(local["cap_minor"]-draw,funds));alternatives=[range(1+n) for _,n in list_access]
        qty=max(z for z in product(*alternatives) if sum(n*l["lot_minor"] for n,l in zip(z,lines))<=cap)
        cash={line["line"]:n*line["lot_minor"] for n,line in zip(qty,lines)};total=sum(cash.values())
        reason=None if total==desired else "authority_withdrawn" if vendor==withdrawn else "contract_unavailable" if not any(a for a,_ in list_access) else "capacity_remainder"
        gold["orders"][q]=dict(role="withdraw" if vendor==withdrawn else "cap" if vendor==capbound else "funding" if vendor==fundbound else "full",
                              root=root,authority=local["instrument"],phase="withdrawn" if vendor==withdrawn else "active",cap_minor=local["cap_minor"],
                              funding_ref=seed["funding"][q]["funding_ref"],supplier=prof,wanted_minor=desired,issued_minor=total,residual_minor=desired-total,lines=cash,reason=reason)
    for name in ("orders","contract_schedules","amendments","commitments"):rng.shuffle(seed[name])
    return seed,gold


def stage(label,destination,namespace):
    t=Path(destination)
    if t.exists():raise FileExistsError(t)
    t.parent.mkdir(parents=True,exist_ok=True)
    seed,gold=data(label,namespace)
    base.copy_task("AS-001","smoke",t)
    save(t/"environment/data/seed.json",seed);save(t/"tests/expected.json",gold)
    f=t/"environment/case.py";f.write_text(f.read_text()+"\n"+(HERE/"service.py").read_text())
    shutil.copyfile(HERE/"clerk.py",t/"solution/oracle.py")
    shutil.copyfile(HERE/"controls.py",t/"tests/negative/cases.py")
    (t/"solution/solution_prompt.md").write_text("Reconcile every local provider basket to its applicable lot, linked public award, operative conditional deed, prior draw, signed limit, funding and current register. Issue all permissible whole rounds and defer the remaining demand.\n")
    f=t/"instruction.md";schema=f.read_text().split("Use `proc describe",1)[1]
    f.write_text("# Settle the monthly estate service call-offs\n\nReconcile the 20 public notice lots with the locally funded operating orders. Use the current signed authority, operative conditional schedules, approved amendments, Treasury room and previous commitments. Read the handbook, notice_register and contract_office. An office query may return the whole batch or filter its records. Work remains simulated. Finish the authorised service purchases, defer residual balances and submit the complete orders reconciliation.\n\nUse `proc describe"+schema)
    return t
