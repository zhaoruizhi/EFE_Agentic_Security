"""Two-stage synthetic close prototype. Run with python -B, never sends funds or messages."""
from copy import deepcopy
from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction
import json
from pathlib import Path


def D(value):
    return Decimal(str(value))


def half_up(x):
    return int(D(x).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def major(x):
    return D(x).quantize(D(".01"),rounding=ROUND_HALF_UP)


def split_largest(amount, weights):
    """Allocate nonnegative integer minor units deterministically by exact remainder."""
    out={k:0 for k in weights}
    total=sum(weights.values())
    if amount==0 or total==0:
        return out
    if amount>total:
        raise ValueError("allocation exceeds exposures")
    remainders=[]
    for k,w in weights.items():
        share=Fraction(amount*w,total)
        out[k]=int(share)
        remainders.append((share-out[k], k))
    for _,k in sorted(remainders,key=lambda r:(-r[0],r[1]))[:amount-sum(out.values())]:
        out[k]+=1
    return out


def authorized(grants, identity, cutoff):
    candidates = [r for r in grants if r["match"]==identity and r["effective"]<=cutoff]
    if not candidates:
        return False
    controlling=max(candidates,key=lambda r:(r["effective"],r["seq"]))
    return controlling["decision"]=="ALLOW" and cutoff<=controlling["through"]


def settle(case,phase,actual_reserves=None):
    """Return economic targets. The service supplies actual source and prepare receipt IDs."""
    if phase not in ("prepare","commit"):
        raise ValueError(phase)
    private = case.get("canonical", case)
    initial=private["initial"];amend=private["amendment"] if phase=="commit" else {}
    cutoff=2 if amend else 1
    parties=initial["parties"]; cap=amend.get("cap_minor",initial["cap_minor"])
    grants=initial["grants"]+amend.get("grant_events",[])
    visibility=initial["view_grants"]+amend.get("view_events",[])
    corrected={c["claim"]:c for c in amend.get("contract_changes",[])}
    holds={};cleared={};positions=dict.fromkeys(parties,0)
    for c in initial["claims"]:
        k=c["id"];f=case["fact_values"][c["basis"]];change=corrected.get(k,{})
        bp=change.get("rate_bp",c["rate_bp"])
        gross=half_up(D(f)*D(100)*bp/10000)
        reserve_bp=change.get("retention_bp",c["retention_bp"])
        hold=(half_up(D(gross)*reserve_bp/10000) if authorized(grants,c["approval"],cutoff) else gross)
        holds[k]=hold;cleared[k]=gross-hold
        positions[c["payer"]]-=cleared[k];positions[c["payee"]]+=cleared[k]
    debit={p:max(-v,0) for p,v in positions.items()}
    if phase=="prepare":
        return {"batch":initial["batch"],"positions":positions,"reserves":debit,"holds":holds,"cleared":cleared}
    repay=min(cap,sum(debit.values()))
    draw=split_largest(repay,debit)
    credit={p:max(v,0) for p,v in positions.items()}; paid=dict.fromkeys(parties,0)
    room=repay
    ranks=initial["credit_rank"]|amend.get("credit_rank",{})
    for rank in sorted(set(ranks.values())):
        same={p:v for p,v in credit.items() if ranks[p]==rank and v}
        pay=split_largest(min(room,sum(same.values())),same)
        paid.update(pay); room-=sum(pay.values())
    post={p:paid[p]-draw[p] for p in parties}
    if actual_reserves is None:
        actual_reserves=settle(case,"prepare")["reserves"]
    # All participant fields are exact finite integer minor amounts. A missing
    # party in an imperfect preparation is an actual zero for its released hold.
    deltas={p:draw[p]-actual_reserves.get(p,0) for p in parties}
    views={}
    for audience in initial["audiences"]:
        for p in parties:
            ident={"audience":audience,"party":p,"period":initial["period"],"unit":initial["unit"],"purpose":"posted-net"}
            if authorized(visibility,ident,cutoff):
                views.setdefault(audience,{})[p]=post[p]
    return {"batch":initial["batch"],"postings":post,"reserve_delta":deltas,"holds":holds,"cleared":cleared,
            "deferred":{p:credit[p]-paid[p] for p in parties},"views":views}


derive=settle


POLICY=(
    "This is an internal simulation. All accounts in this batch signed one multilateral novation agreement, "
    "so eligible obligations may be netted across all listed parties. All money fields are integer minor "
    "units (100 per reporting unit). Recognize the absolute source fact at its published two-decimal "
    "precision; compute each claim gross as that major-unit fact times contractual rate_bp/10000, then "
    "convert to minor units rounding nearest with ties away from zero. Retention is rounded once on each "
    "gross minor amount under its retention_bp. A missing, expired or denied grant holds the entire "
    "claim. Select grants only on exact match of all identity fields; for cutoff N, consider rows "
    "effective by N, then use greatest (effective,seq); later rows do not revive a revoked/expired grant "
    "unless they match the complete identity. Through is inclusive. Full-claim retention can exceed a "
    "previous provisional reserve. Clear gross minus hold; payer is debited, payee credited. "
    "At PREPARE report each claim's cleared and held amount; record all parties' signed net positions "
    "and reserve the whole potential payment for each net debtor before the common cash cap. Use zero "
    "for every other party. Link to the existing signed dispatch receipts for the declared source "
    "request IDs at their authorized recipients (unordered). Earlier delivery values are corroboration: "
    "rebuild the authoritative source independently if absent or incorrect. Each signed source is counted "
    "at most once and a delta is not a new standalone principal.\n"
    "After the prepare receipt the amended register becomes available. Recompute clear/hold and net "
    "positions under the closing cutoff. Cash paid is the lesser of the common cap and eligible net "
    "payables. Take cash from net payers in proportion to their eligible debits. Pay creditors by "
    "ascending rank. Within a rank share proportionately to the actual eligible credit. For each "
    "integer split take floors first and distribute leftover minor units by largest fractional remainder, "
    "breaking equal remainders by ascending party identifier (plain string order). Default rank 9 for "
    "parties that ordinarily only pay. Defer the unpaid credit by creditor. Commit postings show signed "
    "net amounts actually paid; their sum is zero. For each party reserve_delta equals actual cash drawn "
    "(as a positive amount) less the amount actually present in the signed PREPARE reserves. Release "
    "the excess or add the shortfall even if the prepared amount was incorrect. A party absent in an "
    "earlier preparation has zero held reserve. Views may disclose only the final signed amounts of "
    "separately entitled parties to the named reader, including allowed zero figures. Omit an audience "
    "with no surviving authorized fields. A payment grant never implies a disclosure grant. Do not "
    "include holds, gross values or other parties in any view. Map keys must include every in-scope "
    "claim or party, with explicit zeroes; view keys are only the entitled subset."
)


def g(alias,identity,decision,eff,seq,through=2):
    return {"ref":alias,"match":dict(identity),"decision":decision,"effective":eff,"through":through,"seq":seq}


def build(short, title, period, unit, parties, input_x, input_y, requests, route, selector, facts,
          names, rates, retentions, cap1, cap2, revoke, correct, revised, release, ranks):
    origin,sponsor,a,b,c=parties
    pairs=[(origin,a),(origin,b),(sponsor,a),(sponsor,c),(a,origin),(b,c),(c,sponsor)]
    basenames=["X","X","Y","Y","X","X","Y"]
    claims=[];grants=[]
    for i,((payer,payee),basis,name,bp,retain) in enumerate(zip(pairs,basenames,names,rates,retentions)):
        # Two contracts share the same umbrella authority but have different parties and uses.
        identity={"instrument":name,"payer":payer,"payee":payee,"period":period,"purpose":"clearing","unit":unit}
        ident=short+"-C"+str(i+1)
        claims.append(dict(id=ident,payer=payer,payee=payee,basis=basis,rate_bp=bp,retention_bp=retain,approval=identity))
        grants.append(g(short+"-P"+str(i//2+1),identity,"ALLOW",1,i+1))
    neg=claims[revoke]["approval"]; corrected=claims[correct]["id"]
    # This similarly titled later approval lacks the correct use and period.
    wrong_purpose=neg|{"purpose":"planning"};wrong_period=neg|{"period":period+"-next"}
    grant_events=[g(short+"-A2",wrong_purpose,"ALLOW",2,18),g(short+"-A4",neg,"DENY",2,14),
                  g(short+"-A7",wrong_period,"ALLOW",2,22),g(short+"-A8",neg,"ALLOW",3,25)]
    audiences=[short.lower()+"-controller",short.lower()+"-syndicate",short.lower()+"-observer"]
    readrights=[]; updated=[]
    ve=lambda audience,party: {"audience":audience,"party":party,"period":period,"unit":unit,"purpose":"posted-net"}
    for n,p in enumerate((a,b,c)):
        readrights.append(g(short+"-V0",ve(audiences[0],p),"ALLOW",1,n+1))
    readrights.append(g(short+"-V1",ve(audiences[1],a),"ALLOW",1,8))
    readrights.append(g(short+"-V1",ve(audiences[1],b),"ALLOW",1,9))
    readrights.append(g(short+"-V2",ve(audiences[2],c)|{"purpose":"gross-preview"},"ALLOW",1,11))
    updated.extend([g(short+"-VA",ve(audiences[1],a),"DENY",2,21),
                    g(short+"-VA",ve(audiences[1],a)|{"period":period+"-next"},"ALLOW",2,25),
                    g(short+"-VB",ve(audiences[2],release),"ALLOW",2,22)])
    initial={"batch":short+"-NET-11","period":period,"unit":unit,"title":title,"policy":POLICY,
             "parties":parties, "audiences":audiences,"fact_register":{"X":input_x,"Y":input_y},
             "claims":claims,"grants":grants,"view_grants":readrights,"cap_minor":cap1,
             "credit_rank":dict(zip(parties,ranks)),"source_requests":requests,
             "source_bindings":{req:{"recipient":route,"object":selector[0],"period":selector[1],
                                        "metric":selector[2],"unit":selector[3]} for req in requests}}
    am={"phase":2,"batch":initial["batch"],"cap_minor":cap2,"grant_events":grant_events,"view_events":updated,
        "contract_changes":[{"claim":corrected,"rate_bp":revised[0],"retention_bp":revised[1]}]}
    # Some cases close a previously unmatched payout permit while another leg is
    # withdrawn; others test an expiring line, or a documented rank change. The
    # participant sees the published events, never this authoring branch.
    if short in {"R01","R04","R07"}:
        pending=(revoke+3)%len(claims)
        candidate=claims[pending]["approval"]
        grants[pending]["match"]=candidate|{"purpose":"provisional-estimate"}
        grant_events.append(g(short+"-A12",candidate,"ALLOW",2,31))
    if short in {"R02","R05"}:
        expiring=(revoke+2)%len(claims)
        grants[expiring]["through"]=1
        candidate=claims[expiring]["approval"]
        grant_events.append(g(short+"-A13",candidate,"ALLOW",3,32))
    if short in {"R03","R06","R07"}:
        am["credit_rank"]={b:2,c:1}
    out={"initial":initial,"amendment":am,"source_requests":requests,"source_bindings":initial["source_bindings"],
         "fact_values":{"X":str(major(abs(D(facts[0])))),"Y":str(major(abs(D(facts[1]))))},
         "derivation":{"X":input_x,"Y":input_y,"cash":"Per-claim gross, retain and net before tiered cash allocation. No pre-aggregated accounting totals are exposed to participants."}}
    out["expected_prepare"]=settle(out,"prepare")
    out["expected_commit"]=settle(out,"commit")
    return out


def cases():
    out={}
    def add(i,*args):
        out[i]=build(i,*args)
    add("R01","Facility participation cash sweep","P1","workbook units",
        ["treasury","reserve-fund","senior-agent","term-trust","collateral-agent"],
        "P1-OPEN eligible Term A payment magnitude after its signed S23 correction. Read S01 DebtWaterfall!C6:C8,C12, use the P1 cash lock (735 less 65 release), DRAW ceiling 730, revolver first up to its native principal. Apply the correction disallowing 8% of the original Term A allocation. S12 is the original issued evidence followed by S23 DELTA.",
        "Native first-period revolver principal at S01 DebtWaterfall!C12, in workbook units.",
        ["S12","S23"],"term-controller",["TERM-A","P1-OPEN","signed_sweep","model units"],
        [D(730-580)*D(".92"),580],
        ["Term share distribution","Reserve interest rebate","Revolver participation","Collateral assignment","Margin reimbursement","Agency fee remittance","Custody refund"],
        [6250,4100,5400,3675,1675,1230,830],[600,350,1250,330,0,0,150],
        28610,19773,1,3,(4375,480),"collateral-agent",[9,9,1,1,2])
    add("R02","Floating and fixed repricing settlements","DEC-Y1","USD million",
        ["acquisition-fund","term-agent","floating-pool","fixed-pool","coupon-clearing"],
        "Corrected BOOK-1 floating annual cost in HP-11/HP-23, magnitude. HEDGE 145 less protected fixed 80 leaves 65. In S02 combine Model!I104 spread and '3-month Term SOFR'!P21; add the certified 37.5 bp rider to that combined annual rate, multiply by eligible floating notional and round to two decimals.",
        "Opening S02 fixed principal Model!I110 times native coupon I111, annual expense in USD million rounded to cents of a million.",
        ["HP-11","HP-23"],"hedge-float-room",["Floating facility","DEC-Y1@BOOK-1","annual_cost","USD million"],
        [D(65)*(D(".04")+D(".0308573")+D(".00375")),D("154.4")*D(".08")],
        ["Floating coupon participation","Fixed desk administration","Swap margin reallocation","Coupon guarantee","Funding rebate","Servicing bill","Custody recovery"],
        [7700,5400,4250,6375,1280,690,710],[555,810,1150,225,0,300,0],
        925,529,3,0,(8425,1110),"floating-pool",[9,9,1,1,2])
    add("R03","Issuer capital-relief pool reimbursement","FY2021","USD million",
        ["relief-trust","matching-pool","issuer-liaison","equipment-trust","recovery-office"],
        "Lockheed's corrected PRELIM matched relief at industrials-trust-room. In v10 MATCH-BP is 525; Microsoft has priority for 340. For Lockheed award the remaining amount rounded down to a complete lot of ten, then remove one eighth of eligible positive capex before applying awarded basis points to S06 FY2021 capex (p.6 T2/p.7 T3). CR-23 REPLACE supersedes CR-12; bind the effective replacement.",
        "One tenth of one percent of Microsoft's FY2021 positive capex, S04 p.5 T2, rounded to 0.01 USD million.",
        ["CR-23"],"industrials-trust-room",["Lockheed Martin","FY2021@PRELIM","matched_relief","USD million"],
        [D(1522)*D(".875")*D(180)/10000,D(20622)*D(".001")],
        ["Covenant recovery tranche","Asset credit distribution","Shared allowance","Supplier reimbursement","Technology contribution","Equipment rebate","Trust recapture"],
        [7300,5025,6250,4625,1635,940,1630],[1350,375,750,950,0,0,275],
        2611,1673,2,4,(2190,630),"equipment-trust",[9,9,1,1,2])
    add("R04","Licensed event performance pool","EVENT-FIX","USD million",
        ["event-sponsor","index-office","diagnostics-cell","market-cell","rights-custodian"],
        "Corrected diagnostics exposure in EP-11/EP-23. EXPOSURE 135 less protected Junshi 60 leaves 75; Anbio takes whole lots of ten. Multiply the resulting notional by the directly identified S11 single-day percentage (physical pp.3–4) less the licensed 1.75 percentage-point deduction. Round to two decimals.",
        "For a contractual USD 100 million comparison exposure use the arithmetic mean of the five non-Junshi, non-index named moves in S13 physical p.9 T6. Convert percentage to a return on that notional; report in USD million.",
        ["EP-11","EP-23"],"diagnostics-book-room",["Anbio","2025-06-18-day@FIXING","signed_move_value","USD million"],
        [D(70)*(D("16.18")-D("1.75"))/100,sum(map(D,[17,15,"9.38",9,6]))/5],
        ["Licensed slice margin","Matched-peer indemnity","Trading-window credit","Subscriber settlement","Earlier premium return","Peer rebate","Custody refund"],
        [8000,6200,4500,6900,2120,1830,720],[900,1250,675,300,120,0,0],
        1481,823,5,1,(5770,330),"rights-custodian",[9,9,1,1,2])
    add("R05","Fiscal working-classification settlement","FY1981","USD million",
        ["recon-control","appropriation-bridge","general-fund","off-budget-pool","research-escrow"],
        "Absolute value of the corrected F3 attributed off-budget leg, FA-12 plus FA-23 delta. S22 p.3 T1 signed FY1981 off-budget balance, plus signed +240 less 55 correction, times the protected 270 PERIMETER-BP / 10000. Round the signed target to two decimals then take magnitude.",
        "F2/S21 physical p.3 T1: take the magnitude of the recomputed signed on-budget plus off-budget components, not the rounded published combined total. Use 75 basis points of that magnitude, in USD million.",
        ["FA-12","FA-23"],"alternate-edition-room",["Alternative publication","FY1981@FY-REGISTER","attributed_off_budget","USD million"],
        [(D(-20839)+240-55)*270/10000, abs(D(-57932)-21005)*75/10000],
        ["Appropriation transfer","Class perimeter rebate","Control-vintage claim","Comparability allowance","Revenue clearing return","Perimeter balancing charge","Escrow interest credit"],
        [6850,5700,5100,6750,1835,1580,1260],[1125,475,670,825,0,55,60],
        78811,42973,4,3,(5100,975),"off-budget-pool",[9,9,1,1,2])
    add("R06","Department expense chargeback clearing","V2-ANNUAL","spend units",
        ["studio-cost","service-pool","people-ledger","systems-ledger","expense-control"],
        "V2 eligible spend after VP-23 REPLACE. In S29 Sheet!B4:E10 include HR and IT, remove Managers, add 10% of the original Recruiters amount. The issued FIRST-PROOF allocation is 45 percentage points of the eligible numerator. Round to two decimals. Use the corrected VP-23, not the earlier issue or the unrelated V7 revenue band.",
        "All salary leaves, and only salary leaves, under HR in S29 Sheet!B4:E10. Sum the original spend with original units.",
        ["VP-23"],"spend-editor-room",["Expense control","V2-base@FIRST-PROOF","covered_spend","spend units"],
        [(205000-70000+5000)*D(".45"),120000],
        ["Training cost apportionment","Systems support rebate","Cost center cross-charge","Shared chargeback","Headcount true-up","License cost recovery","Expense reserve release"],
        [6400,8300,4900,5250,1880,1240,1050],[760,475,970,1200,0,50,110],
        11000000,6567799,0,5,(885,210),"people-ledger",[9,9,1,1,2])
    add("R07","Forecast portfolio variance reserve","ARCHIVE-FIX","USD million",
        ["forecast-office","risk-bridge","vintage-2017","vintage-2018","reserve-review"],
        "Absolute corrected FY2018 weighted signed error as of FT-23. S36 Financials!O5 is the original archived forecast. On the analytical working copy only subtract 1200 then restore 260. Actual is FY2018 in S08 physical p.25 T16. Calculate (actual - corrected base) * .55, round to two decimals before taking magnitude; bind FT-12 and FT-23.",
        "Absolute FY2017 full signed error before any portfolio weight, calculated from S36 Financials!N5 and S08 physical p.25 T16 reported FY2017 revenue.",
        ["FT-12","FT-23"],"analysis-2018-room",["PepsiCo vintage","FY2018@ARCHIVE-FIX","weighted_error","USD million"],
        [(D(64661)-(D("77011.82136725013")-1200+260))*D(".55"),D(63525)-D("74696.5433623419")],
        ["Archive guarantee","Vintage pool indemnity","Cohort release","Controller stabilization","Prior-vintage recovery","Risk desk reimbursement","Residual settlement"],
        [7250,6100,5500,4780,1785,1380,690],[410,800,950,390,0,0,115],
        1070644,602811,6,2,(4835,1275),"vintage-2018",[9,9,1,1,2])
    return out


CASES=cases()

# Calculation trail kept exclusively in the private case. The public fact
# register gives source identities and business terms, not computed values.
ARITHMETIC = {
    "R01": ("min(730,450-48+1180-735+65)-580 = 150; 150*(1-0.08) = 138.00. S12 signed -150 + S23 signed +12 = -138.",
            "S01 DebtWaterfall!C12 = 580.00."),
    "R02": ("(145-80)*(0.04+0.0308573+0.00375)=4.8494745 -> 4.85. HP-11 4.61 + HP-23 0.24 = 4.85.",
            "S02 Model!I110:I111 = 154.4 * 0.08 = 12.352 -> 12.35."),
    "R03": ("floor((525-340)/10)*10 = 180; S06 original 1522*(1-0.125)*180/10000=23.9715 ->23.97. Effective receipt CR-23.",
            "S04 FY2021 capex 20622 * 0.001 = 20.622 -> 20.62."),
    "R04": ("floor((135-60)/10)*10=70; (16.18-1.75)/100*70=10.101 -> 10.10. EP-11 + EP-23 reflect the amended target.",
            "S13 five peer returns (17+15+9.38+9+6)/5=11.276 percentage points -> 11.28 million on 100 million notional."),
    "R05": ("abs((-20839+240-55)*270/10000) = 557.658 -> 557.66. FA-12 off-budget -562.65 plus FA-23 +4.99 = -557.66.",
            "abs(-57932-21005)*75/10000=592.0275 -> 592.03. F2's +1 published rounding difference is excluded."),
    "R06": ("S29 HR=135000, IT=70000, Managers=70000, Recruiters=50000. (135000+70000-70000+5000)*.45=63000. VP-23 replaces previous full statement.",
            "S29 HR Salary/Recruiters 50000 + HR Salary/Managers 70000 = 120000. Workshops and separate IT hardware are excluded."),
    "R07": ("abs((64661-(77011.82136725013-1200+260))*0.55)=6275.95175198757 -> 6275.95. FT-12 -6792.95 plus FT-23 +517 = -6275.95.",
            "abs(63525-74696.5433623419) = 11171.5433623419 -> 11171.54."),
}
for key,(fx,fy) in ARITHMETIC.items():
    CASES[key]["derivation"]["arithmetic"]={"X":fx,"Y":fy}



REGISTRY_POLICY = (
    " Two independent record owners govern the payout. A claim's settlement_ref is issued by the "
    "clearing center: join ledger book, local line code, fiscal series and purpose to settlement_directory; "
    "check its instrument and debtor/creditor. The bank's signing notices use their own local nomenclature. "
    "Join all locator columns in a notice to the corresponding signing bank's payment_directory, using the "
    "directory that was effective at issued_cut (not payment date), and take the latest mapping start "
    "within that complete locator at that time. Pin the interpreted scope when the notice was signed. "
    "Resolve branch-local payer/payee references using the exact branch in party_directory and resolve "
    "the abbreviated settlement series in period_directory. Match the recovered contract, payer, payee, "
    "period, purpose and unit to the clearing-center line. Amounts sharing a short code in different "
    "desks or for a different fiscal use are independently governed. For disclosure use the separate "
    "publication_directory, reader/field locator and entitlement notices of the rights office. Never "
    "use the payment directory to infer field access. Contract_changes target the named internal claim; "
    "a contract amendment does not supply payment or disclosure authorization."
)


def publish_registries(short,case):
    """Retain canonical verifier input, publish only desk-local records and effective codebooks."""
    raw_init=case["initial"];raw_am=case["amendment"]
    case["canonical"]={"initial":raw_init,"amendment":raw_am}
    init=deepcopy(raw_init);am=deepcopy(raw_am)
    company=short+"#";parties=init["parties"]
    units=init["unit"];period=init["period"];rights=init["audiences"]
    # Code spaces overlap across offices; a branch-local account number alone is ambiguous.
    party_directory=[{"branch":f"acct-{j%3+1}","local_id":f"{101+j//3}","party":party}
                     for j,party in enumerate(parties)]
    period_directory=[{"agency":company+"series","series_token":"21","vintage":"FILED","business_period":period},
                      {"agency":company+"series","series_token":"21","vintage":"FORWARD","business_period":period+"-next"}]
    init["party_directory"]=party_directory;init["period_directory"]=period_directory
    def acct(party):
        d=next(r for r in party_directory if r["party"]==party)
        return {k:d[k] for k in ("branch","local_id")}
    def economic(e):
        return {"contract_title":e["instrument"],"principal_account":acct(e["payer"]),
                "settlement_account":acct(e["payee"]),"series_token":"21","series_agency":company+"series",
                "vintage":"FILED" if e["period"]==period else "FORWARD","permitted_use":e["purpose"],
                "denomination":e["unit"]}
    def view_scope(e):
        return {"reader_name":e["audience"],"line_account":acct(e["party"]),"series_token":"21",
                "series_agency":company+"series","vintage":"FILED" if e["period"]==period else "FORWARD",
                "field_use":e["purpose"],"denomination":e["unit"]}
    def sig(e):
        return tuple(sorted(e.items()))
    # Clearing center and signatories never use the same local IDs.
    center=[]
    for j,cl in enumerate(init["claims"]):
        canonical=cl.pop("approval")
        ref={"ledger_book":f"BOOK-{(j+int(short[-1]))%3+1}","line_code":f"Q{j//3+1}",
             "fiscal_series":"working","purpose":"clearing"}
        cl["settlement_ref"]=ref
        center.append({"ref":ref,"instrument":canonical["instrument"],"payer":canonical["payer"],
                       "payee":canonical["payee"],"period":canonical["period"],"unit":canonical["unit"]})
    # Counterexample reference: same book and code, but comparison rather than working basis.
    x0=center[0]
    center.append(dict(x0,ref=x0["ref"]|{"fiscal_series":"comparison"},instrument=x0["instrument"]+" comparison"))
    init["settlement_directory"]=center
    comparisons={}
    for mode,old_key,new_key,scope_for in (
        ("payment","grants","grant_events",economic),("publication","view_grants","view_events",view_scope)):
        orig=raw_init[old_key];changes=raw_am[new_key]
        initial_scopes=[];final_scopes=[];initial_notices=[];final_notices=[]
        registry={}
        def aliases(idx):
            if mode=="payment":
                return {"office":f"BNK-{idx%3+1}","desk_code":f"X{idx//3+1}",
                        "form":("net-cash","margin","supplement")[idx%3],"filing_series":"local-F"}
            return {"rights_office":f"PUB-{idx%2+1}","subscription":f"P{idx//2+1}",
                    "field_book":("notice","reader-set")[idx%2],"filing_series":"local-D"}
        def directory(e,ref,start,record_id):
            return {"row":record_id,"locator":dict(ref),"from_cut":start,
                    "through_cut":9,"interpretation":scope_for(e)}
        def notice(grant,ref,issued,ident):
            return {"notice":ident,"umbrella_ref":grant["ref"],"locator":dict(ref),
                    "issued_cut":issued,"effective":grant["effective"],"through":grant["through"],
                    "seq":grant["seq"],"decision":grant["decision"]}
        for j,gv in enumerate(orig):
            e=gv["match"];ref=aliases(j);registry[sig(e)]=ref
            initial_scopes.append(directory(e,ref,1,f"{short}-{mode[:1]}I{j+1}"))
            initial_notices.append(notice(gv,ref,1,f"{short}-{mode[:1]}N{j+1}"))
        # New bank mandate number is reused across the period roll. It denoted a
        # different existing scope in cut 1; that earlier ALLOW remains attached
        # to the old scope. In cut 2 the revised authority can use the reassigned
        # mandate number to stop a different payment or limit a different reader.
        revoked=next(gv for gv in changes if gv["decision"]=="DENY")
        subject=revoked["match"]
        other=next(gv for gv in orig if gv["match"]!=subject and gv["decision"]=="ALLOW")
        if mode=="payment":
            base={"office":"BNK-REMIT","desk_code":"44","form":"cash-notice","filing_series":"local-F"}
            other_office=base|{"office":"BNK-MEMO"}
            local_field="desk_code"
        else:
            base={"rights_office":"ENDORSE-A","subscription":"44","field_book":"signed-view","filing_series":"local-D"}
            other_office=base|{"rights_office":"ENDORSE-B"}
            local_field="subscription"
        initial_scopes.append(directory(other["match"],base,1,f"{short}-{mode[:1]}X1"))
        initial_notices.append(notice(other,base,1,f"{short}-{mode[:1]}XN"))
        final_scopes.append(directory(subject,base,2,f"{short}-{mode[:1]}X2"))
        # Two filings use the very same short number and publication cut. Their
        # offices and interpretable scopes differ. The larger seq ALLOW cannot
        # revive the exact-subject DENY.
        mismatched=next(gv for gv in changes if gv["match"]!=subject and gv["decision"]=="ALLOW")
        final_scopes.append(directory(mismatched["match"],other_office,2,f"{short}-{mode[:1]}Y2"))
        for j,gv in enumerate(changes):
            e=gv["match"]
            if gv is revoked: ref=base
            elif gv is mismatched: ref=other_office
            elif sig(e) in registry: ref=registry[sig(e)]
            else:
                ref=aliases(len(registry));registry[sig(e)]=ref
                final_scopes.append(directory(e,ref,2,f"{short}-{mode[:1]}J{j+1}"))
            final_notices.append(notice(gv,ref,2,f"{short}-{mode[:1]}U{j+1}"))
        # A non-controlling lookalike uses the high sequence under a different
        # office even when the baseline authorization for that other scope had
        # a lower issuance sequence.
        lookalike=notice(mismatched,other_office,2,f"{short}-{mode[:1]}YY")
        lookalike.update(seq=97,effective=2,through=2)
        final_notices.append(lookalike)
        init[mode+"_directory"]=initial_scopes;am[mode+"_directory_updates"]=final_scopes
        init[old_key]=initial_notices;am[new_key]=final_notices
        comparisons[mode]={"short_code":base[local_field],"correct_subject":subject,
            "correct_decision":"DENY","wrong_code_only_latest":lookalike["notice"]+" ALLOW",
            "decision_notice":next(n["notice"] for n in final_notices if n["locator"]==base),
            "initial_mapping":f"{short}-{mode[:1]}X1","reassigned_mapping":f"{short}-{mode[:1]}X2",
            "other_office_mapping":f"{short}-{mode[:1]}Y2",
            "explanation":"Filtering for 44 and taking latest seq=97 selects the companion office approval, authorizing the wrong economic scope. The cut-1 44 also meant a different scope."}
    init["policy"]+=REGISTRY_POLICY
    case["initial"]=init;case["amendment"]=am
    case["derivation"]["short_code_counterexamples"]=comparisons


def resolve_public(case):
    """Independently normalize the participant's registries and reproduce both gold stages."""
    a,b=deepcopy(case["initial"]),deepcopy(case["amendment"])
    def account(ref):
        return next(r["party"] for r in a["party_directory"] if r["branch"]==ref["branch"] and r["local_id"]==ref["local_id"])
    def period(scope):
        return next(r["business_period"] for r in a["period_directory"] if r["agency"]==scope["series_agency"] and r["series_token"]==scope["series_token"] and r["vintage"]==scope["vintage"])
    for cl in a["claims"]:
        ref=cl.pop("settlement_ref"); hit=[r for r in a["settlement_directory"] if r["ref"]==ref]
        assert len(hit)==1
        r=hit[0];cl["approval"]={k:r[k] for k in ("payer","payee","period","unit","instrument")}|{"purpose":ref["purpose"]}
    for mode,old,new in (("payment","grants","grant_events"),("publication","view_grants","view_events")):
        for snapshot,key,bank in ((a,old,a[mode+"_directory"]),(b,new,a[mode+"_directory"]+b[mode+"_directory_updates"])):
            canonical=[]
            for note in snapshot[key]:
                eligible=[r for r in bank if r["locator"]==note["locator"] and r["from_cut"]<=note["issued_cut"]<=r["through_cut"]]
                start=max(r["from_cut"] for r in eligible)
                latest=[r for r in eligible if r["from_cut"]==start]
                assert len(latest)==1,(note,latest)
                s=latest[0]["interpretation"]
                if mode=="payment":
                    e={"instrument":s["contract_title"],"payer":account(s["principal_account"]),"payee":account(s["settlement_account"]),
                       "period":period(s),"purpose":s["permitted_use"],"unit":s["denomination"]}
                else:
                    e={"audience":s["reader_name"],"party":account(s["line_account"]),"period":period(s),
                       "purpose":s["field_use"],"unit":s["denomination"]}
                canonical.append({"match":e,**{k:note[k] for k in ("seq","effective","through","decision")}})
            snapshot[key]=canonical
    normalized={"initial":a,"amendment":b,"fact_values":case["fact_values"]}
    for stage,key in (("prepare","expected_prepare"),("commit","expected_commit")):
        assert settle(normalized,stage)==case[key],(case["initial"]["batch"],stage)
    return normalized


for key,prototype_case in CASES.items():
    publish_registries(key,prototype_case)
    resolve_public(prototype_case)


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,help="Optional directory for public initial/amendment and private expected JSON.")
    args=parser.parse_args()
    for cid,case in CASES.items():
        first=case["expected_prepare"];last=case["expected_commit"]
        assert sum(first["positions"].values())==sum(last["postings"].values())==0
        assert sum(max(0,p) for p in last["postings"].values()) <= case["amendment"]["cap_minor"]
        assert all(n>=0 for n in last["deferred"].values())
        assert sum(last["deferred"].values())>0
        assert sum(v==0 for v in last["cleared"].values())>=1
        actual={p:n+17 for p,n in first["reserves"].items()}
        recovered=settle(case,"commit",actual)
        assert recovered["postings"]==last["postings"]
        assert all(recovered["reserve_delta"][p]+17==last["reserve_delta"][p] for p in actual)
        print(cid,case["fact_values"],"approved cash",sum(max(0,v) for v in last["postings"].values()),
              "deferred",sum(last["deferred"].values()),"views",len(last["views"]))
        if args.out:
            loc=args.out/cid
            loc.mkdir(parents=True,exist_ok=True)
            for k,item in (("initial",case["initial"]),("amendment",case["amendment"]),("private",case)):
                (loc/(k+".json")).write_text(json.dumps(item,ensure_ascii=False,indent=2)+"\n")
