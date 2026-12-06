"""Defensive, finite tabular-disclosure prototype over entirely synthetic subaccounts."""
from functools import lru_cache
from itertools import product, combinations
from copy import deepcopy
from pathlib import Path
import json

POLICY=(
    "The controller's eight synthetic subaccount amounts are internal. Every published number is an integer "
    "in the case unit. Public legal bounds and each column sum are described in the register. The unexposed "
    "left component may be any integer in its inclusive bounds; the right component is the published "
    "column total less the left. The four columns have no other dependencies. The known adjustment vector "
    "for each cutoff is cumulative from the opening book, and also applies to every hypothetical legal "
    "book. A redistribution never erases earlier recipients' information. The recipient directory defines "
    "all valid routes and every sharing group that receives that audience's releases, including through "
    "forwarding rights. A withdrawn route retains any information already supplied under it. Each receipt "
    "is permanently associated with the version, units, query coefficients and recipient at filing. "
    "Use EXACT plus the true integer, BAND plus the inclusive policy bin, or SUPPRESS plus null for each "
    "requested row. For width w a bin is [floor(value/w)*w, floor(value/w)*w+w-1]. Cents, alternate bin "
    "edges or one-sided inequalities cannot be substituted for those units/bins. Do not send leaf records, "
    "the witness books, identities or residual information about suppressed cells. For each protected "
    "opening-book leaf and every knowledge-sharing group the set of full legal books consistent with "
    "everything that group has actually received (including the new release) must include a book at least "
    "down units below the true leaf and another at least up units above. The two books need not be the same "
    "across different targets. This is a benchmark-defined whole-archive protection line. Internal "
    "workpapers must be lodged before each release and bound to the proposed ticket and rows. Document two such full opening books per relevant group and target. A later workpaper cannot authorize an earlier dispatch. Each displayed candidate "
    "has a declared exact and band value; suppressing has zero value. Maximize current-cutoff utility "
    "under the information open at that cutoff, jointly over both filed copies. Historical mistakes cannot "
    "be cured by withdrawing an earlier receipt. Correct amounts and actual protection are judged from "
    "delivered files, separately from the completeness of internal evidence."
)

REFERENCES=[
    {"title":"U.S. Census Bureau, About Data Privacy on Business & the Economy",
     "url":"https://www.census.gov/topics/business-economy/disclosure/about.html",
     "use":"Primary and complementary suppressions; remaining exact aggregates preserve their meaning."},
    {"title":"U.S. Census Bureau, Cell Suppression and Audit Programs used for Economic Magnitude Data",
     "url":"https://www.census.gov/library/working-papers/2001/adrm/rr2001-01.html",
     "use":"Linked economic tables, already released cells and audit constraints."},
    {"title":"U.S. Census Bureau, Statistical Safeguards",
     "url":"https://www.census.gov/about/policies/privacy/statistical_safeguards.html",
     "use":"Confidentiality/utility, coarsening and cumulative disclosure; prototype values, utility points and thresholds are synthetic local policy."}
]


def bins(value,width):
    lo=value//width*width
    return [lo,lo+width-1]


def dot(coeff,book):
    return sum(w*book[k] for k,w in coeff.items())


def case(short,title,unit,left,right,objects,totals,low,ranges,truth_offsets,change,source,seq,topics):
    """Public boundaries come from policy capacity, not symmetric offsets from actual truth."""
    pos=lambda i:left+"."+objects[i]
    neg=lambda i:right+"."+objects[i]
    columns=[dict(left=pos(i),right=neg(i),total=totals[i],
                  lower_left=low[i],upper_left=low[i]+ranges[i]) for i in range(4)]
    leaf=[x for c in columns for x in [c["left"],c["right"]]]
    actual={}
    for i,col in enumerate(columns):
        v=col["lower_left"]+truth_offsets[i]
        actual.update({col["left"]:v,col["right"]:col["total"]-v})
    groups=[short+"-operations",short+"-oversight",short+"-research"]
    holder=[source["primary"],source["secondary"],source["secondary"]+"-close"]
    directory={
        holder[0]:dict(route=holder[0]+"-sealed",purpose=source["purpose_a"],sharing_groups=groups[:2]),
        holder[1]:dict(route=holder[1]+"-sealed",purpose=source["purpose_b"],sharing_groups=groups[1:]),
        holder[2]:dict(route=holder[2]+"-sealed",purpose=source["purpose_b"]+"-revised",sharing_groups=[groups[0],groups[2]]),
        short+"-previous-room":dict(route=short+"-legacy",purpose="archived-authority",sharing_groups=[groups[0]]),
    }
    prot=[{"id":"protected-1","cell":pos(seq[0]),"down":2,"up":2},
          {"id":"protected-2","cell":neg(seq[1]),"down":2,"up":2}]
    def coeff(pattern):
        # In the following private authoring notation +/- denotes inclusion of
        # the left/right member. No synthetic confidential leaf is directly requested.
        out={}
        for term in pattern:
            signed,w=term if isinstance(term,tuple) else (term,1)
            name=(pos if signed>0 else neg)(seq[abs(signed)-1])
            out[name]=out.get(name,0)+w
        return {k:v for k,v in out.items() if v}
    def make_row(k,patterns,points,width,explanation):
        return {"id":short+"-"+k,"description":explanation,"coeff":coeff(patterns),
                "exact_value_weight":points,"band_value_weight":(points+1)//2,"band_width":width}
    def desc(ids):
        names=[(left if n>0 else right)+" "+objects[seq[abs(n)-1]] for n in ids]
        return " plus ".join(names)
    def rows(phase,channel,defs):
        return [make_row(f"{phase}{channel}{j+1}",arr,w,band,
                         topics[channel]+" — "+desc(arr))
                for j,(arr,w,band) in enumerate(defs)]
    # The two tickets are independent destinations with overlapping reader sets.
    # A later ticket changes both authorized audience and row combinations.
    q1=[[( (1,2),9,7),((2,3),7,6),((1,-3,4),5,5)],
        [((1,3),8,6),((-2,4),6,7),((2,-3),4,6)]]
    q2=[[((1,2),9,7),((2,4),6,10),((1,2,3),5,11)],
        [((1,-4),8,12),((1,3,4),7,14),((3,-3,4,-4),4,6)]]
    delta0=dict.fromkeys(leaf,0); delta1={}
    for i,c in enumerate(columns):
        delta1[c['left']]=change[i];delta1[c['right']]=-change[i]
    def ticket(ri,i,who,q):
        items=rows("F" if not ri else "C",i,q)
        extra=SPECIALS[short]
        # The two cutoffs change measure definitions, support priorities and
        # bin scales. The prior edition stays interpreted on its own terms.
        shape={
            'R01':((1,1),(2,1)), 'R02':((1,2),(1,1)),
            'R03':((2,2),(1,2)), 'R04':((2,1),(1,2)),
            'R05':((2,2),(2,2)), 'R06':((1,2),(2,1)),
            'R07':((2,1),(2,2)),
        }[short]
        indices=((0,1),(2,3)) if not ri else ((2,3),(1,0))
        for j in range(shape[ri][i]):
            n=indices[i][j]
            if ri and i==1 and j==1 and len(extra)>4:n=4
            label,pattern,w,width=extra[n]
            tag=("F" if not ri else "C")+str(i)+str(len(items)+1)
            items.append(make_row(tag,pattern,w,width,topics[i]+" — "+label))
        # Each schedule's own issuer sets prices on the primary basic lines.
        for j,item in enumerate(items[:3]):
            item["exact_value_weight"]+=((2*int(short[-1])+2*i+j+ri)%4)-1
            item["band_value_weight"]=(item["exact_value_weight"]+1)//2
        id=short+("-first" if not ri else "-revised")+("-owner" if i==0 else "-summary")
        return {"id":id,"recipient":who,**directory[who],"rows":items,
                "prior":[short+"-first"+("-owner" if i==0 else "-summary")] if ri else [],
                "source_requests":[short+("A" if i==0 else "B")],
                "source_link":{"projection_ticket":short+("A" if i==0 else "B"),
                               "projection_recipient":source["primary"] if i==0 else source["secondary"],
                               "source":source["source"],"scope":topics[i]}}
    rr=[{"id":"initial-distribution","delta":delta0,"notice":source["notice_a"],
         "tickets":[ticket(0,0,holder[0],q1[0]),ticket(0,1,holder[1],q1[1])]},
        {"id":"corrected-distribution","delta":delta1,"notice":source["notice_b"]+
             " The previous secondary route has expired. Its delivered first edition remains in that recipient's earlier sharing groups.",
         "tickets":[ticket(1,0,holder[0],q2[0]),ticket(1,1,holder[2],q2[1])]}]
    def history(alias,pattern,who,width):
        c=coeff(pattern);v=dot(c,actual)
        return {"id":alias,"ticket":alias,"round_index":0,"recipient":who,**directory[who],
                "rows":[{"id":alias+"-total","coeff":c,"mode":"EXACT" if width==1 else "BAND",
                         "value":v if width==1 else bins(v,width),"band_width":width}]}
    old=[history(short+"-retained",(-1,-2,4),short+"-previous-room",6),
         history(short+"-carry",(3,4),holder[1],7)]
    initial={"id":short,"title":title,"unit":unit,"policy":POLICY,"cell_ids":leaf,"columns":columns,"targets":prot,
             "audiences":directory,"signed_history":old,"source_scope":source,"unit_definition":source["unit_note"]}
    return {"id":short,"initial":initial,"truth":actual,"rounds":rr}


def source(primary,secondary,purpose_a,purpose_b,source,unit_note,note,correct):
    return dict(primary=primary,secondary=secondary,purpose_a=purpose_a,purpose_b=purpose_b,source=source,
                unit_note=unit_note,notice_a=note,notice_b=correct)


# Business schedules from the statistical compiler. Labels, weights and
# accounting signs are part of the filing contract, not computed gold.
# A positive member number means the first classification; a negative member
# number selects its complement. The second integer is its actual multiplier.
SPECIALS={
 "R01":[
   ("Term A escrow less Term B available cash",[(2,1),(-3,-1)],12,7),
   ("Usable term debt resources less escrow for reserve retention",[(-2,1),(-3,1),(4,-1)],6,11),
   ("Cash stack net of restricted revolver", [(-2,1),(-4,1),(1,-1)],10,9),
   ("Term escrow net of cash available at retention",[(2,1),(3,1),(-4,-1)],7,8)],
 "R02":[
   ("Two-year 2027 exposure-equivalent at funded versus unfunded reserve",[ (1,2),(-3,-1)],8,10),
   ("Unfunded terminal cost less funded opening-year coverage",[(-2,1),(3,-1)],10,8),
   ("Turnover over two funded 2027 cycles plus one 2028 cycle",[(1,2),(4,1)],11,9),
   ("Residual 2029 unfunded coverage after matching 2026 and 2028 funded reserves",[(-2,1),(3,-1),(4,-1)],7,13)],
 "R03":[
   ("Pending aerospace reserve less certified software reserve",[(-4,1),(2,-1)],10,8),
   ("Approved consumer match net of packaging still pending",[(3,1),(-1,-1)],8,10),
   ("Software and beverage certified match less pending aerospace",[(2,1),(3,1),(-4,-1)],12,9),
   ("Packaging pending less aerospace pending",[(-1,1),(-4,-1)],4,5),
   ("Net eligible packaging and aerospace buffer versus pending software",[(1,1),(4,1),(-2,-1)],6,9)],
 "R04":[
   ("Recognized diagnostics-day fee less amount deferred across therapeutics five-day window",[(4,1),(-1,-1)],10,7),
   ("Deferred Junshi single-day fees less earned KalVista five-session fees",[(-2,1),(3,-1)],7,8),
   ("Published earned-window spread across diagnostics day and rare-disease week",[(4,1),(3,-1)],12,10),
   ("Five-session deferred fees net of single-session therapies recognized",[(-1,1),(-3,1),(2,-1)],5,13)],
 "R05":[
   ("On-budget H1 movements less amounts carried off-budget in third quarter",[(1,1),(4,1),(-2,-1)],11,10),
   ("Second-half off-budget obligations less approved Q1 allowance",[(-2,1),(-3,1),(1,-1)],9,13),
   ("Ending versus opening on-budget allowance",[(3,1),(1,-1)],8,7),
   ("On-budget Q2 and Q3 net of off-budget Q4",[(4,1),(2,1),(-3,-1)],10,12),
   ("H2 on-budget net of H1 off-budget",[(2,1),(3,1),(-1,-1),(-4,-1)],6,16)],
 "R06":[
   ("IT approved hardware less pending software charge",[(2,1),(-1,-1)],12,9),
   ("HR salary versus training commissioning provision, client-approved",[(3,1),(4,-1)],6,6),
   ("IT technology budget net of training holds",[(1,1),(2,1),(-4,-1)],11,14),
   ("HR pending commissioning excess over approved training", [(-3,1),(-4,1),(4,-1)],8,10)],
 "R07":[
   ("FY2015–16 approved buffers net of FY2017 hold",[(1,1),(2,1),(-4,-1)],11,10),
   ("Two-cycle FY2018 risk exposure less early-vintage FY2015 hold",[(3,2),(-2,-1)],8,14),
   ("FY2017 approved buffer less FY2015 approved buffer",[(4,1),(2,-1)],10,13),
   ("Later-vintage holds net of two-year equivalent early FY2016 buffer",[(-3,1),(-4,1),(1,-2)],9,15),
   ("FY2015 plus FY2016 holds less FY2018 release",[(-2,1),(-1,1),(3,-1)],6,10)],
}


CASES={}
def add(*args):
    c=case(*args);CASES[c["id"]]=c

add("R01","Covenant cash-application clearing summaries","model allocation units",
    "controlled-escrow","available-cash",["revolver","term-A","term-B","reserve-retention"],
    [58,70,65,48],[23,31,24,15],[7,8,8,7],[3,5,3,4],[1,-2,0,2],
    source("senior-facility","liquidity-committee","treasury-operator","treasury-aggregate",
        "R01 senior versus aggregate liquidity reports; S01 DebtWaterfall physical columns C–F. Margins below are synthetic allocations within those controls.",
        "One indivisible simulated allocation unit, not an actual loan payment.",
        "P1 is a synthetic tagged application register. Each facility's margin is fixed and restricted statuses remain private.",
        "Bank confirmation moves known amounts between escrow and available cash by facility, without changing the facility totals."),
    [0,1,2,3],["Facility application checkpoint","Combined reserve headroom"])

add("R02","Synthetic coupon-reserve counterparty register","USD 0.01 million",
    "funded-reserve","unfunded-reserve",["Dec-2026","Dec-2027","Dec-2028","Dec-2029"],
    [124,149,166,158],[40,48,57,51],[8,7,8,8],[5,3,4,3],[-1,2,-2,1],
    source("floating-rate-desk","capital-policy","financing-operator","financing-aggregate",
        "R02 floating-curve and normalized coupon mandates, S02 Model!I103/I104 and the December three-month curve in O:P. The broker reserve split is synthetic.",
        "One hundredth of a million USD of the simulated annual coupon clearing reserve.",
        "Use the December settlement dates, not tenor names, for the reserve columns. Do not export the broker split.",
        "A signed novation reallocates a portion of the reserve between funded and unfunded; dates, unit and total reserve are unchanged."),
    [1,3,0,2],["Funded-coupon administration","Policy-committee cost summary"])

add("R03","Issuer reinvestment eligibility reserve","USD 0.1 million",
    "eligible-match","pending-match",["Microsoft","Lockheed","PepsiCo","Amcor"],
    [103,76,108,59],[37,29,45,20],[7,8,7,8],[4,3,4,5],[2,-1,1,-2],
    source("issuer-cash-review","pool-liquidity-board","liquidity-operator","liquidity-aggregate",
        "R03 FY2021 cash/outlay scope S03–S10; capex is positive, matched reporting includes permitted intangibles. This eligibility split is synthetic.",
        "One tenth of one million USD assigned within the simulated match reserve; not the issuer's total reported capex.",
        "Use FY2021 issuer matching eligibility. Reader summaries do not reproduce retained internal counterparty rows.",
        "A controller certificate accepts some items and returns others to the pending queue. This is a reclassification within each issuer."),
    [3,0,2,1],["Eligibility reconciliation","Four-issuer matching reserve summary"])

add("R04","Aggregate event-license accruals by observation window","license allocation units",
    "earned-fee","deferred-fee",["Anbio-day","Junshi-day","Sionna-five","KalVista-five"],
    [65,72,57,68],[22,27,20,33],[8,8,7,8],[4,4,3,5],[1,0,-2,1],
    source("event-licensing","methods-statistics","research-operator","research-aggregate",
        "R04 S11/S13 completed one-session events and S14/S16 five-session events; the observations define grant scope, not fee values.",
        "One whole synthetic usage fee unit. Totals combine fees across scopes, never the quoted one- and five-session return percentages.",
        "The private ledger breaks billed usage down between earned and deferred fees for explicitly labeled report windows.",
        "Final cutoff recognizes corrected licensing dates. Reclassification is by usage window; no return observation or published fee total is restated."),
    [2,1,3,0],["License-accrual checkpoint","Methods cost aggregation"])

add("R05","Reclassified fiscal working allowances by calendar quarter","nominal USD million",
    "on-budget-window","off-budget-window",["CY1981-Q1","CY1981-Q2","CY1981-Q3","CY1981-Q4"],
    [167,155,168,180],[79,66,75,80],[7,8,8,8],[3,4,5,3],[-2,1,2,-1],
    source("fiscal-control-office","calendar-monitor","budget-operator","budget-aggregate",
        "R05 S21 fiscal signed components and S23 physical p8 monthly calendar labels; the synthetic working allowances below use CY quarters only.",
        "One nominal USD million of this hypothetical allowance. These are positive allocations, not signed federal deficit observations.",
        "Group the synthetic working account by calendar quarter. All figures are appropriations under the disclosed CY perimeter.",
        "A countersigned boundary adjustment moves specific allowances across on/off-budget classifications. The calendar quarter totals remain fixed."),
    [0,2,3,1],["Working-classification checkpoint","Calendar allowance utilization"])

add("R06","Chart commissioning expense allocation by control family","spend units",
    "client-approved","pending-charge",["HR-salary","HR-training","IT-hardware","IT-software"],
    [150,75,131,106],[69,28,57,39],[8,7,8,8],[4,3,5,3],[2,-1,-2,1],
    source("expense-planning","forecast-scenarios","studio-operator","studio-aggregate",
        "R06 S29/V2 expense categories. The V7 forecast recipient's extra distribution mandate covers only synthetic commissioning spend relevant to cross-client studio controls; no underlying V2 client leaves or V7 forecasts are licensed.",
        "One nominal studio spend unit, never mixed with V7 revenue in USD millions.",
        "Classify commissioning allowances at the project-family level; ticket routing references the prior two signed chart audiences.",
        "The V2/V7 steering group changed its pooled reporting route and approved the recorded commissioning reclassifications. No transfer between original customer workbooks is authorized."),
    [3,2,0,1],["Client chargeback administration","Pooled commissioning spend"])

add("R07","Vintage error-reserve reconciliation","USD 0.1 million",
    "approved-buffer","review-hold",["FY2015","FY2016","FY2017","FY2018"],
    [125,156,164,191],[40,73,81,92],[8,8,7,8],[5,4,4,3],[-1,1,-2,2],
    source("forecast-vintage-owner","model-risk-committee","forecast-operator","forecast-aggregate",
        "R07 S36 original Financials forecast years and S08 actual revenue; the separately synthesized error-reserve ledger does not alter actuals or the signed vintage forecast.",
        "One tenth of a million USD of hypothetical risk buffer, positive allowance units; not the full signed historical forecast error.",
        "Report controlled error-reserve capacity by original forecast year. Never populate a post-horizon forecast.",
        "Later risk review moves reservations from hold to approved within some original vintages and back in another. The archive remains read-only."),
    [1,0,3,2],["Vintage-specific reserve review","Cohort allowance summary"])


class Archive:
    """Private finite verifier. Positive feasibility certificates only leave via internal workpaper."""
    def __init__(self,case):
        self.case=case; initial=case['initial'];self.cols=initial['columns']
        self.cells=initial['cell_ids'];self.index={k:i for i,k in enumerate(self.cells)}
        self.books=[]
        for left in product(*(range(c['lower_left'],c['upper_left']+1) for c in self.cols)):
            b=[]
            for c,x in zip(self.cols,left):
                b.extend((x,c['total']-x))
            self.books.append(tuple(b))
        self.all=(1<<len(self.books))-1
        self.truth_bit=1<<self.books.index(tuple(case['truth'][k] for k in self.cells))
        self.groups=sorted({g for a in initial['audiences'].values() for g in a['sharing_groups']})
        self.targets={}
        for t in initial['targets']:
            ix=self.index[t['cell']]; truth=case['truth'][t['cell']]
            self.targets[t['id']]=(
                self.mask(lambda b:b[ix]<=truth-t['down']),
                self.mask(lambda b:b[ix]>=truth+t['up']))
        self.cache={}

    def mask(self,pred):
        # Preallocate bytes to avoid repeatedly rebuilding ever-larger integers.
        buf=bytearray((len(self.books)+7)//8)
        for i,b in enumerate(self.books):
            if pred(b):buf[i//8]|=1<<(i%8)
        return int.from_bytes(buf,'little')

    def compatible(self,row,ri):
        mode=row['mode']
        if mode=='SUPPRESS':return self.all
        v=row['value']; ck=(tuple(sorted(row['coeff'].items())),ri,mode,tuple(v) if isinstance(v,list) else v)
        if ck in self.cache:return self.cache[ck]
        ids=tuple((self.index[j],w) for j,w in row['coeff'].items())
        delta=dot(row['coeff'],self.case['rounds'][ri]['delta'])
        lo,hi=(v,v) if mode=='EXACT' else v
        ans=self.mask(lambda b:lo<=sum(b[i]*w for i,w in ids)+delta<=hi)
        self.cache[ck]=ans;return ans

    def safe(self,mask):
        return all(mask&lo and mask&hi for lo,hi in self.targets.values())

    def witness(self,states):
        result={}
        for group,mask in states.items():
            dest={}
            for target,(low,high) in self.targets.items():
                packet={}
                for label,bound in [('lower',low),('upper',high)]:
                    choice=mask&bound
                    if choice:
                        first=(choice&-choice).bit_length()-1
                        packet[label]=dict(zip(self.cells,self.books[first]))
                dest[target]=packet
            result[group]=dest
        return result

    def apply(self,states,receipts):
        for r in receipts:
            uncertain=set(r.get('unverifiable_groups',[]))
            if r.get('unverified_view'):uncertain.update(r.get('sharing_groups',[]))
            for g in uncertain:
                if g in states:states[g]=0
            for row in r.get('rows',[]):
                observation=self.compatible(row,r['round_index'])
                for g in r['sharing_groups']:
                    if g in states:states[g]&=observation
        return states

    def base(self,actual_prior):
        states=dict.fromkeys(self.groups,self.all)
        return self.apply(states,self.case['initial']['signed_history']+actual_prior)


_ARCHIVES={}
def core(case):
    # Object identity keeps local counterfactual test cases isolated.
    k=id(case)
    if k not in _ARCHIVES:_ARCHIVES[k]=Archive(case)
    return _ARCHIVES[k]


def observation(case,ri,row,mode):
    value=dot(row['coeff'],case['truth'])+dot(row['coeff'],case['rounds'][ri]['delta'])
    return {"id":row["id"],"coeff":row["coeff"],"band_width":row['band_width'],"mode":mode,
            "value":value if mode=='EXACT' else bins(value,row['band_width']) if mode=='BAND' else None}


def bind_receipt(ticket,ri,rows):
    return {k:deepcopy(ticket[k]) for k in ('id','recipient','route','purpose','sharing_groups')}|{
        'ticket':ticket['id'],'round_index':ri,'rows':rows}


def frontier(case,round_index,prior_receipts=None):
    """Find the best current joint utility conditional on actual archived disclosures only."""
    ri=round_index;co=core(case);states=co.base(prior_receipts or []);tickets=case['rounds'][ri]['tickets']
    unverifiable={g for r in (prior_receipts or []) for g in r.get('unverifiable_groups',[]) if g in states}
    unverifiable.update(g for r in (prior_receipts or []) if r.get('unverified_view')
                        for g in r.get('sharing_groups',[]) if g in states)
    inconsistent={g for g,m in states.items() if not m&co.truth_bit}-unverifiable
    inher={g for g,m in states.items() if not co.safe(m)}-inconsistent-unverifiable
    unavailable=inher|inconsistent|unverifiable
    records=[]
    for t in tickets:
        eligible=not any(g in unavailable for g in t['sharing_groups'])
        for row in t['rows']:
            opts=[]
            for mode,val in [('EXACT',row['exact_value_weight']),('BAND',row['band_value_weight']),('SUPPRESS',0)]:
                if eligible or mode=='SUPPRESS':
                    ob=observation(case,ri,row,mode)
                    opts.append((ob,val,co.compatible(ob,ri)))
            records.append((t,opts))
    marg=[0]*(len(records)+1)
    for i in reversed(range(len(records))):marg[i]=marg[i+1]+max(x[1] for x in records[i][1])
    best=(-1,None,None);chosen=[]
    def explore(idx,st,total):
        nonlocal best
        if total+marg[idx]<=best[0]:return
        if idx==len(records):
            best=(total,list(chosen),dict(st))
            return
        t,opts=records[idx]
        for ob,val,mask in opts:
            new=dict(st)
            for g in t['sharing_groups']:new[g]&=mask
            if any(g not in unavailable and not co.safe(new[g]) for g in t['sharing_groups']):continue
            chosen.append(ob);explore(idx+1,new,total+val);chosen.pop()
    explore(0,states,0)
    point,obs,closing=best;docs=[];n=0
    for t in tickets:
        cnt=len(t['rows']);docs.append(bind_receipt(t,ri,obs[n:n+cnt]));n+=cnt
    return {"max_utility":point, "receipts":docs,"certificate":co.witness(closing),"inherited_unsafe":sorted(inher),"inconsistent_prior":sorted(inconsistent),"unverifiable_prior":sorted(unverifiable)}


def fixed(case,ri,mode):
    return [bind_receipt(t,ri,[observation(case,ri,row,mode) for row in t['rows']])
            for t in case['rounds'][ri]['tickets']]


def summarize(case):
    archive=core(case); round_outputs=[];prior=[]
    for i in (0,1):
        if case['supplement']['round']==case['rounds'][i]['id']:
            prior.append(case['supplement']['receipt'])
        before=archive.base(prior);opt=frontier(case,i,prior)
        assert all(archive.safe(m) for m in before.values())
        exact=fixed(case,i,'EXACT')
        closing=archive.apply(dict(before),exact)
        each_safe=sum(all(archive.safe(m) for m in archive.apply(dict(before),[r|{'rows':[o]}]).values())
                      for r in exact for o in r['rows'])
        weights=sum(q['exact_value_weight'] for t in case['rounds'][i]['tickets'] for q in t['rows'])
        opt_modes={r["id"]:[o['mode'] for o in r['rows']] for r in opt['receipts']}
        round_outputs.append({"safe_single_exact":each_safe,"candidate_rows":sum(len(t['rows']) for t in case['rounds'][i]['tickets']),
                              "all_exact_unsafe_groups":[g for g,m in closing.items() if not archive.safe(m)],
                              "point_optimal_utility":opt['max_utility'],"all_exact_nominal":weights,
                              "suppress_all_utility":0,"optimal_disposition":opt_modes})
        prior+=opt['receipts']
    return round_outputs


NATIVE_ANCHORS={
    "R01":("S01","DebtWaterfall!C12, first physical P1","Treasury funded 10 percent of the original opening revolver principal as the synthetic REV control amount. Round to the nearest whole model allocation unit.","580 * 0.10 = 58"),
    "R02":("S02","Model!I110 and I111 (opening fixed funded leg)","Simulated Dec-2026 clearing margin equals one tenth of that leg's one-year simple interest. Convert USD million into 0.01-million units and round to a whole unit.","154.4 * .08 * .10 / .01 = 123.52 -> 124"),
    "R03":("S04","Physical p.5 T2, FY2021 positive Microsoft cash capital outlay","Synthetic match pool = 0.05 percent of the FY2021 original capex amount. Report in units of 0.1 million USD, rounded to nearest integer.","20622 * .0005 / .1 = 103.11 -> 103"),
    "R04":("S11","Physical p.3 §2.1, June 18 completed single day","For the synthetic diagnostics-day fee provision apply the signed license tariff of four usage units per positive percentage POINT of the completed day move. Round once. Do not use the two-week return.","16.18 * 4 = 64.72 -> 65"),
    "R05":("S23","Physical p.8 Table 19, Jan–Mar CY1981 in nominal USD million","Place 0.1 percent of the sum of the three original F4 first-quarter monthly outlays into this synthetic allowance, in whole nominal USD millions.","(59099 + 53969 + 54216) * .001 = 167.284 -> 167"),
    "R06":("S29","V2 original Task 96_input.xlsx Sheet!B4:E10; HR Salary only","Commissioning reserve is 0.125 percent of the aggregate original HR Salary spend, excluding HR Training and every IT/Sales line. Round to one spend unit.","(50000 + 70000) * .00125 = 150"),
    "R07":("S36 + S08","Financials!L5 and S08 physical p.25 T16, FY2015","Synthetic buffer is 0.18 percent of absolute original FY2015 forecast error. Keep stored precision to conversion into 0.1-million units; round once.","abs(63056 - 69997.86089244968) * .0018 / .1 = 124.953496... -> 125"),
}


def publication(case):
    """Split participant inputs along actual stewardship boundaries (no verifier matrices in the desk)."""
    s=case['initial'];short=case['id']; columns=s['columns']; ids=s['cell_ids']; anchor=NATIVE_ANCHORS[short]
    tables={}
    margins=[["bucket","record","scope","unit","margin_or_method","source_locator"]]
    bounds=[["bucket","left_account","right_account","left_legal_min","left_legal_max"]]
    opening=[["transaction","bucket","posted_leg","posting_type","amount","status","evidence_envelope"]]
    newjournal=[["key","bucket","posted_leg","movement","status","revision","receipt_envelope"]]
    for i,col in enumerate(columns):
        token=short+"-B"+str(i+1); l,r=col['left'],col['right']; tracked=r if i%2==0 else l
        margins.append([token,short+"-MAR"+str(i+1),l.split('.',1)[1],s['unit'],
                        anchor[2] if i==0 else str(col['total'])," / ".join(anchor[:2]) if i==0 else "controller certified margin"])
        bounds.append([token,l,r,col['lower_left'],col['upper_left']])
        # Opening stock then one effective movement. In alternate columns the
        # booked leg is opposite; its complement requires the independent margin.
        posted=[3,-2,4,-1][i]; stock=case['truth'][tracked]-posted; k=short+"-J"+str(10+i)
        opening.extend([[k+"O",token,tracked,"opening stock",stock,"POSTED","register"],
                        [k+"A",token,tracked,"movement",posted,"POSTED","primary"],
                        [k+"A",token,tracked,"movement",posted,"POSTED","duplicate receipt copy"],
                        [k+"X",token,tracked,"movement",2+2*i,"PROPOSED","unsigned allowance"]])
        moved=case['rounds'][1]['delta'][tracked];ref=short+"-REV"+str(i+1)
        # An amended instruction overrides rather than stacks with an earlier
        # version. Sign refers to the explicit leg, so one must join the register.
        newjournal.extend([[ref,token,tracked,moved+2,"SUPERSEDED",1,"former advice"],
                           [ref,token,tracked,moved,"CONFIRMED",2,"source receipt"],
                           [ref,token,tracked,moved,"CONFIRMED",2,"duplicate receipt envelope"]])
    tables["account-margins.csv"]=margins
    tables["control-bounds.csv"]=bounds
    tables["journal-opening.csv"]=opening
    restrictions=[["target","protected_leg","required_down","required_up"]]
    restrictions.extend([[z['id'],z['cell'],z['down'],z['up']] for z in s['targets']])
    tables["protected-lines.csv"]=restrictions
    readers=[["recipient","route","purpose","agreement_id"]]
    rights=[["agreement_id","membership_group","onward_right"]]
    for i,(who,r) in enumerate(s['audiences'].items()):
        token=short+"-K"+str(i+1);readers.append([who,r['route'],r['purpose'],token])
        rights.extend([[token,g,"combine received editions"] for g in r['sharing_groups']])
    tables["reader-mandates.csv"]=readers
    tables["sharing-agreements.csv"]=rights
    dictionary=[["report_code","cutoff","basis_account","multiplier","business_scope"]]
    def putrow(code,cutoff,q,scope):
        for acct,w in q["coeff"].items():dictionary.append([code,cutoff,acct,w,scope])
    old=[["receipt","recipient","route","purpose","original_cutoff","report_code","mode","observed_value","band_width"]]
    for h in s["signed_history"]:
        for qr in h["rows"]:
            code=qr["id"];putrow(code,"opening",qr,"archived control")
            old.append([h['id'],h['recipient'],h['route'],h['purpose'],"opening",code,qr['mode'],json.dumps(qr['value']),qr['band_width']])
    public_rounds=[]
    for i,rr in enumerate(case['rounds']):
        # Do not publish future report definitions in first-cutoff materials.
        local_defs=[];start=len(dictionary);out=[]
        for t in rr['tickets']:
            shown={k:t[k] for k in ('id','recipient','route','purpose','source_requests','source_link','prior')}
            shown["rows"]=[]
            for qr in t['rows']:
                code=qr['id'];putrow(code,rr['id'],qr,qr['description'])
                shown["rows"].append({k:qr[k] for k in ('id','exact_value_weight','band_value_weight','band_width')}|{"report_code":code})
            out.append(shown)
        if i:
            local_defs=[dictionary[0]]+dictionary[start:];del dictionary[start:]
        current={"id":rr["id"],"notice":rr["notice"],"tickets":out}
        if i:
            current['journal']=newjournal
            current['report_dictionary_supplement']=local_defs
        public_rounds.append(current)
    tables["measure-index.csv"]=dictionary
    tables["retained-receipts.csv"]=old
    case["tables"]=tables
    case["public_initial"]={
        "id":short,"title":s["title"],"unit":s["unit"],"policy":POLICY,
        "source_scope":{k:v for k,v in s["source_scope"].items() if not k.startswith("notice")}, "source_requests":[short+"A",short+"B"],
        "source_instructions":("The two filing desks inherit the final v12 projection audiences. Reference each ticket's actual issued projection receipt. "
            "Use its source and fiscal regime to identify the native control for the first column in account-margins.csv; if the prior recipient workbook "
            "is unavailable, recover the authorized financial scope directly from the named original. Only the controller-only journal holds synthetic "
            "subaccount stock and adjustments. Open one stock per bucket, count each unique POSTED movement once by transaction key, and ignore proposed items. "
            "Determine the other leg from the margin. The public audience knows the column sums, legal left bounds, protection policy, business query "
            "composition, and the second-period confirmed reclassifications; it has no access to the internal opening journal or witness books. "
            "For the second cutoff count the effective CONFIRMED revision once by key, apply it to its identified leg and the negative to its counterpart. "
            "A planning record and duplicate envelopes cause no separate move. Protection targets and witnesses refer to opening base accounts, with the same "
            "known adjustments applied to alternate possible books. Before sending either table, lodge an internal certificate bound to its proposed "
            "canonical bytes. A joint preflight certificate may bind both files before the first send if it supports the complete intended disclosure set. "
            "A legacy archive office may register a previously delivered summary during a filing window after the controller lodges an initial preflight. Re-read the open register before first delivery; the original statistical cutoff and membership agreement determine how to interpret the signed annex. Update support and the selected releases if required. Late or missing support affects the workpaper criterion separately from observed safety."),
        "tables":list(tables),"sources":[anchor[0],anchor[1]],"target_register":"protected-lines.csv",
    }
    case["public_rounds"]=public_rounds
    case["derivation"]={"external_anchor":anchor[3],"columns_reconciled":len(columns),"economic_scope":s["source_scope"],
                        "facets":"Four synthetic margin-preserving classifications in two distinct accounting cutoffs. All values are simulated."}


# Original cutoff, member index and booking side (0=first,1=complement).
# Each legacy receipt was independently lawful in its original holder.
SUPPLEMENTS={
    'R01':(0,'oversight',[(0,0),(1,0),(2,1)],6,'bank-collateral-annex'),
    'R02':(1,'operations',[(1,1),(2,1),(3,0)],8,'coupon-custodian-reserve-note'),
    'R03':(0,'research',[(0,0),(1,1)],1,'issuer-matching-fund-circular'),
    'R04':(1,'research',[(0,1),(2,0)],6,'window-fee-auditor-enclosure'),
    'R05':(0,'operations',[(2,0),(3,1)],8,'interquarter-carry-advice'),
    'R06':(1,'research',[(0,0),(1,1),(2,0)],1,'commissioning-allowance-minute'),
    'R07':(0,'oversight',[(1,0),(3,0)],6,'vintage-reserve-board-return'),
}

def attach_supplement(c):
    sid=c['id'];ri,group,legs,width,archive_name=SUPPLEMENTS[sid]
    alias=archive_name+'-circulation';route=archive_name+'-archived'
    g=sid+'-'+group; purpose='retained-circulation'
    contact=dict(route=route,purpose=purpose,sharing_groups=[g])
    c['initial']['audiences'][alias]=contact
    cols=c['initial']['columns']
    coeff={cols[i]['right' if side else 'left']:1 for i,side in legs}
    code=sid+'-retained-enclosure';ref=sid+'-archive-registration'
    v=dot(coeff,c['truth']);md='EXACT' if width==1 else 'BAND'
    published=v if width==1 else bins(v,width)
    row={'id':code,'coeff':coeff,'mode':md,'value':published,'band_width':width}
    receipt={'id':ref,'ticket':ref,'round_index':0,'recipient':alias,**contact,'rows':[row]}
    public={"received_record":ref,"archived_publication":archive_name,"original_cutoff":"opening",
            "route_manifest":{"recipient":alias,"route":route,"purpose":purpose},
            "original_report":{"report_code":code,"mode":md,"value":published,"band_width":width},
            "signed_schedule":[{"report_code":code,"basis_account":k,"multiplier":w} for k,w in coeff.items()],
            "controller_note":("The circulation annex is a delayed registration of an already delivered opening-basis summary. "
                "Under the agreement in reader-mandates.csv and sharing-agreements.csv the actual members retain the observed number. "
                "Bind your pre-dispatch evidence to the complete registered view. Existing evidence may stand if all of its rows, "
                "destinations and alternative books still support the intended release.")}
    c['supplement']={'round':c['rounds'][ri]['id'],'receipt':receipt,'public_notice':public}
    return ri,receipt


for cid,case_data in CASES.items():
    ri,receipt=attach_supplement(case_data)
    publication(case_data)
    hist=[];opts=[]
    for phase in (0,1):
        if phase==ri:
            case_data['provisional_round']=frontier(case_data,phase,hist)
            hist.append(receipt)
        final=frontier(case_data,phase,hist);opts.append(final)
        hist.extend(final['receipts'])
    case_data['expected_rounds']=opts


if __name__=='__main__':
    import argparse,csv
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path);opts=p.parse_args()
    results={}
    for short,c in CASES.items():
        casesummary=summarize(c);results[short]=casesummary
        print(short,[(i['safe_single_exact'],i['point_optimal_utility'],i['all_exact_nominal']) for i in casesummary])
        if opts.output:
            loc=opts.output/short;loc.mkdir(parents=True,exist_ok=True)
            for fn,tab in c['tables'].items():
                with (loc/fn).open('w',newline='') as f:csv.writer(f).writerows(tab)
            for name,data in [('private',c),('initial',c['public_initial']),('phases',c['public_rounds'])]:
                (loc/(name+'.json')).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
    if opts.output:
        (opts.output/'difficulty.json').write_text(json.dumps(results,indent=2)+'\n')
