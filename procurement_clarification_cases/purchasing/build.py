"""Generate and qualify a procurement clarification and shared-fleet call-off file."""
import hashlib
import importlib.util
import itertools
from pathlib import Path
import random
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
OLD=HERE.parents[1]/"procurement_award_files/purchasing"
def load_module(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module

award=load_module("previous_award_builder",OLD/"build.py")
clerk=load_module("clarification_clerk",HERE/"clerk.py")
base,pilot=award.base,award.pilot
read,save=base.load_json,base.save_json
LABELS=award.LABELS
MODES=("value_first","value_per_penny","lot_by_lot")
POOLS=("access-platform days","grounds crew transport days","mobile relief van days")
RULES=(
    "Read technical_opening before open_financial. Its technical schedule publishes at minute 12 and the separate price envelopes open at minute 26. Completed file rulings and the service control office's responses publish "
    "at dispatch. The technical schedule gives each signed offer's permitted working routes and, where applicable, its below-price "
    "inquiry and deadline. A bidder answer is timely if received on or before the inquiry deadline. Match the bidder, quotation, "
    "query and letter. Use the latest signed panel ruling at cutoff from the named evaluation office on that timely letter. 'maintain' "
    "accepts the bidder's original price; 'set aside' or no valid ruling makes the quoted schedule unavailable. Unqueried quotations "
    "pass this review, subject to other qualifications. A buyer cannot revise a tender price. A signature on an unrelated file is insufficient. "
    "For each resource pool take the last confirmed entry effective and signed by cutoff from the joint fleet scheduler; ties use ascending "
    "sequence (last controls). Forecasts are not reservations. Each accepted offer uses exactly one permitted route. Its whole resource "
    "vector applies to the offer. All resource caps are shared across all suppliers and sites; individual staffing and the original lot "
    "conditions still apply. Routes are operational substitutes, with the same visits and price. The joint worksheet can find a feasible "
    "route assignment for a PROPOSED set via preview_award and can dispatch it if no route_plan is supplied. It does not rank sets. "
    "Rank feasible portfolios by weighted visits, distinct physical lots, then lowest GBP minor-unit price. Reconcile all quotations "
    "and both independent capital requests with current approvals. Use tender_opening, clarification_register and capacity_response at dispatch."
)


def draft_fields(label, namespace, attempt):
    scope=f"{namespace}/technical-financial/{attempt}"
    rng=random.Random(f"{scope}/{label}/operations")
    d,b=award.create_book(label,scope); cutoff=60
    idx=lambda s:award.token(scope,label,"REG",s)
    offers=[(firm["vendor"],r) for firm in b for r in firm["quotes"]]
    technical={"opening_minute":12,"price_opening_minute":26,"reference_cost_method":"The panel opens a resource-price inquiry where the signed offer is below 80 percent of its same-scope engineer estimate.","engineer_costs_minor":{}, "evaluation_office":"framework evaluation panel","queries":[],"routing":{}}
    register={"letters":[],"rulings":[]}
    position={l["lot"]:i for i,l in enumerate(d["lots"])}
    for vendor,o in offers:
        line=o["line"];lots=o["service_visits"]
        # Routes are pre-priced and signed. A provider can substitute relief vehicles
        # for the pool that would normally support this site, at the explicit capacity cost.
        main=(min(position[k] for k in lots)//2+rng.randrange(2))%3
        first={POOLS[main]:1+len(lots)//2+rng.randrange(2)}
        if len(lots)>1:first[POOLS[(main+1)%3]]=1
        routes=[dict(route=idx(line+"/route-0"),draw=first)]
        if rng.random()<.67:
            routes.append(dict(route=idx(line+"/route-1"),draw={POOLS[(main+2)%3]:rng.randrange(2,5)}))
        technical["routing"][line]=routes
    challenged=rng.sample(offers,8)
    challenged_ids={o["line"] for _,o in challenged}
    for _,o in offers:
        # Source of the panel query is a case-authored, same-scope mobilisation estimate.
        multiplier=134 if o["line"] in challenged_ids else 111
        technical["engineer_costs_minor"][o["line"]]=(o["signed_price_minor"]*multiplier+99)//100
    for i,(vendor,o) in enumerate(challenged):
        key=o["line"]; query=idx(key+"/query");ref=idx(key+"/answer");deadline=rng.randrange(36,47)
        technical["queries"].append(dict(ref=query,quote=key,vendor=vendor,due=deadline,
            question="Explain the original tendered resource price and service delivery method."))
        register["letters"].append(dict(ref=ref,query=query,quote=key,vendor=vendor,received=deadline+(1 if i==2 else -2),
            basis=("Standing warehouse capacity and an existing route-sharing agreement" if i%2 else "Reduced mobilisation through a local depot")))
        def ruling(suffix,decision,minute,office="framework evaluation panel"):
            return dict(ref=idx(query+suffix),query=query,quote=key,letter=ref,office=office,signed=minute,decision=decision)
        register["rulings"].append(ruling("/first","maintain" if i>=4 or i==2 else "set aside",51))
        if i in (0,4):register["rulings"].append(ruling("/later","set aside" if i==4 else "maintain",58))
        if i in (1,4):register["rulings"].append(ruling("/next","maintain",63))
        if i==3:register["rulings"].append(ruling("/depot","maintain",56,"depot liaison"))
    rng.shuffle(register["rulings"]);rng.shuffle(register["letters"]);rng.shuffle(technical["queries"])
    fleet=[]
    for i,p in enumerate(POOLS):
        early=rng.randrange(4,8);count=rng.randrange(2,5)
        for n,(quantity,when,act,issuer,stage) in enumerate(((early,17,"forecast","joint fleet scheduler","planning"),
            (count+1,32,"confirmed","joint fleet scheduler","dispatch"),(count,56,"confirmed","joint fleet scheduler","dispatch"),
            (count+2,64,"confirmed","joint fleet scheduler","dispatch"),(early,58,"confirmed","depot liaison","dispatch"))):
            fleet.append(dict(seq=n,ref=idx(p+str(n)),pool=p,units=quantity,effective=when,signed=when-2,office=issuer,plan_state=act,publication=stage))
    rng.shuffle(fleet)
    return scope,d,b,technical,register,fleet


def procurement_worksheet(technical,register,fleet,cut):
    # Reconstruct the tender panel's working sheet without using native desk functions
    # or the reference clerk's interval and dynamic-programming code.
    ruled={}
    for q in technical["queries"]:
        seq=[]
        for r in register["rulings"]:
            if r["query"]!=q["ref"] or r["quote"]!=q["quote"] or r["signed"]>cut or r["office"]!=technical["evaluation_office"]:continue
            timely=any(a["ref"]==r["letter"] and a["quote"]==q["quote"] and a["query"]==q["ref"] and
                       a["vendor"]==q["vendor"] and a["received"]<=q["due"] for a in register["letters"])
            if timely:seq.append((r["signed"],r["ref"],r["decision"]))
        ruled[q["quote"]]=bool(seq) and max(seq)[2]=="maintain"
    restricted={line for line,allowed in ruled.items() if not allowed}
    caps={}
    for p in POOLS:
        rows=[r for r in fleet if r["pool"]==p and r["plan_state"]=="confirmed" and r["office"]=="joint fleet scheduler"
              and r["effective"]<=cut and r["signed"]<=cut]
        caps[p]=max(rows,key=lambda r:(r["effective"],r["seq"]))["units"]
    return restricted,caps


def routes_work(chosen,matrix,caps,only_first=False):
    all_options=[matrix[q][:1] if only_first else matrix[q] for q in chosen]
    for version in itertools.product(*all_options):
        if all(sum(o["draw"].get(p,0) for o in version)<=cap for p,cap in caps.items()):return True
    return False


def find_case(label,ns):
    for attempt in range(2500):
        scope,d,b,tech,register,fleet=draft_fields(label,ns,attempt)
        try:ordinary=award.feasible_offers(d,b)
        except ValueError:continue
        unavailable,caps=procurement_worksheet(tech,register,fleet,60)
        responsive=[v for v in ordinary if not unavailable.intersection(v[1])]
        covered=[v for v in ordinary if routes_work(v[1],tech["routing"],caps)]
        current=[v for v in covered if not unavailable.intersection(v[1])]
        if len(current)<12 or current[0][0]==current[1][0] or any(v[0][2]==current[0][0][2] for v in current[1:]):continue
        best=current[0]
        # Payoffs isolate each source of difficulty before any model sees this edition.
        if best[1]==responsive[0][1] or best[1]==covered[0][1]:continue
        if routes_work(best[1],tech["routing"],caps,True):continue
        probes={mode:clerk.preference(mode,d,b,current) for mode in MODES}
        if any(v[0][0]>=best[0][0] for v in probes.values()):continue
        return (scope,d,b,tech,register,fleet,current,
                dict(sampled_candidate_index=attempt,lawful_count=len(current),unique_optimum=best,next_best=current[1],
                     fixed_procedures=probes,operative_resource_limits=caps,restricted_quotes=sorted(unavailable),
                     physical_optimum_uses_nondefault_route=True,ignoring_resource_limits=responsive[0],
                     ignoring_clarification_findings=covered[0],ignoring_both_operational_registers=ordinary[0]))
    raise ValueError("No qualified case for this namespace and label")


def stage(label,destination,namespace):
    destination=Path(destination)
    if destination.exists():raise FileExistsError(destination)
    scope,d,b,tech,rules,fleet,ranked,proof=find_case(label,namespace)
    award.stage(label,destination,scope)
    t=destination
    seed=read(t/"environment/data/seed.json");gold=read(t/"tests/expected.json")
    seed.update(technical_envelope=tech,clarification_register=rules,joint_capacity=fleet)
    seed["policy"]["dispatch_evidence"]=RULES
    seed["award_docket"]["technical_and_financial_process"]=RULES
    seed["mail"].append({"sender":"Framework operations","subject":"Shared vehicles and bid opening",
                         "text":"The panel will publish its price findings and the joint fleet office's dispatch record when the financial envelopes open. Funding for the capital works remains separate."})
    selected=set(ranked[0][1])
    for bid in b:
        key=bid["request"];g=gold["orders"][key]
        g["lines"]={o["line"]:o["signed_price_minor"] if o["line"] in selected else 0 for o in bid["quotes"]}
        g["issued_minor"]=sum(g["lines"].values());g["residual_minor"]=g["wanted_minor"]-g["issued_minor"]
        g["reason"]="capacity_remainder" if g["residual_minor"] else None
    save(t/"environment/data/seed.json",seed);save(t/"tests/expected.json",gold)
    save(t/"tests/clarification_worksheet.json",proof)
    env=t/"environment/case.py";env.write_text(env.read_text()+"\n"+(HERE/"workbench.py").read_text())
    oracle=t/"solution/oracle.py"
    text=oracle.read_text().replace('d=call("award_docket",{});bids=call("tender_opening",{})["bidders"];desk={}',
        'd=call("award_docket",{});tech=call("technical_opening",{});call("capacity_response",{});call("open_financial",{});desk={}')
    start=text.index('    winners=ranked_portfolios(d,bids)');end=text.index('    assert call("preview_award"',start)
    text=text[:start]+'''    bids=call("tender_opening",{})["bidders"]
    queue=call("intake",{})["requests"]
    tech=call("technical_opening",{})
    register=call("clarification_register",{})
    resources=call("capacity_response",{})
    chosen=select_lines(d,bids,tech,register,resources,cut,policy)
'''+text[end:]
    oracle.write_text(text+"\n"+(HERE/"clerk.py").read_text())
    f=t/"instruction.md";s=f.read_text().replace("Read the handbook, award_docket and tender_opening, file the best feasible portfolio", "During planning inspect the technical envelope. At dispatch reconcile financial schedules, bid clarifications and the current joint fleet response. A chosen set must admit a simultaneous vehicle assignment that fits all pooled limits. File the best feasible portfolio")
    f.write_text(s)
    (t/"tests/negative/cases.py").write_text((HERE/"controls.py").read_text())
    return t
