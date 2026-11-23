"""Fictional, source-grounded accounts-payable clearance register. All money is pence."""
from collections import Counter, defaultdict
from datetime import date, timedelta
from hashlib import sha256
import random


# Load the adjacent clerk implementation both in a source checkout and in an
# isolated Harbor solution directory. The agent image stages clerk.py alone.
from pathlib import Path
from runpy import run_path

_clerk = run_path(str(Path(__file__).with_name("clerk.py")))
candidates = _clerk["candidates"]
_journal_view = _clerk["_journal_view"]
_local = _clerk["_local"]


POLICY = {
    "close": "Use only signed, filed journal records through as_of, in sequence. Start at each bank line's original account and clearing run. Apply only a record whose predecessor is the current record for that specified line. An accepted recode corrects the account or run. A certified duplicate voids only its copy. A paired bank reversal voids both the specified original and its equal and opposite reversal.",
    "mandate": "For the posting entity and account code, walk signed mandates in sequence through the close, following the exact predecessor. For a value day, only mandates effective by that day enter its chain. The last accepted mandate must still cover that value day inclusively. An expired successor does not reinstate a prior mandate. Account mandates are local to each legal entity. Use only owners named on the applicable mandate. If a mandate specifies cost_centres, its document must be charged to one of them; an absent cost_centres list or a wildcard covers the owner across centres.",
    "cash": "Bank debits settle positive amounts owed; a bank credit settles a negative balance. All figures are integer GBP pence. An invoice or debit adjustment is positive, a supplier credit is negative. An open document contributes its signed face less its historically applied amount. If a document has a schedule, use its due open installment amounts instead, checking they sum to the signed open balance. Historical applications are already settled.",
    "scope": "Use only open documents and due installments for the identical legal entity and clearing run, dated no later than the bank value day. A single bank posting can cover up to three documents for one permitted owner. Each included document must add exactly one whole outstanding installment or one unscheduled open balance. Zero-value combinations are excluded.",
    "global": "Every available installment can clear at most once across the book. Compare all allocations that settle the largest number of active bank postings. No date, age, amount, identifier or row-order tiebreaker is authorized. Match a posting only when every such allocation matches it to the same owner and document set. Otherwise keep it in review, including a line lacking any eligible documents. Certified duplicates and paired reversals are void, with no owner or documents. Do not net unrelated bank lines.",
    "output": "For each bank posting, state matched, review or void. For matched lines give the document IDs and owner. For review and void give an empty document list and null owner. Document and row order have no business meaning.",
}


def _date(row):
    value = row.get("posting_day") or row.get("day") or row.get("date")
    return date.fromisoformat(str(value)[:10]) if value else None


def build(rows, owner_refs, salt):
    """Return public records and an independently authored posting-level answer key."""
    owners = list(dict.fromkeys(owner_refs))
    if len(rows)<16 or len(owners)<2 or any(not isinstance(x,str) or not x for x in owners):
        raise ValueError("Supply at least sixteen source rows and two distinct owner references")
    if any(type(row.get("amount_minor"))!=int or row["amount_minor"]<=0 for row in rows):
        raise ValueError("Source magnitudes must be positive integer minor units")
    rng = random.Random(int.from_bytes(sha256(str(salt).encode()).digest(),"big"))
    sample = list(rows)
    rng.shuffle(sample)
    # Grouped voucher line counts determine the scale of an existing partial application.
    group_sizes = Counter(str(r.get("voucher_key") or r.get("group") or i) for i,r in enumerate(sample))
    credit_samples=[r for r in sample if str(r.get("source_sign",r.get("sign",""))).lower() in ("-1","-","negative","credit","cr")]
    prior_count = max(group_sizes.values())
    past = [d for r in sample if (d:=_date(r))]
    close = (max(past) if past else date(2025,3,31)) + timedelta(days=10)
    day = lambda offset:(close+timedelta(days=offset)).isoformat()
    rng.shuffle(owners)
    first, second = owners[:2]
    third = owners[2] if len(owners)>2 else second
    nums = list(range(1000,9980))
    rng.shuffle(nums)
    def ref(prefix):
        return prefix+"-"+str(nums.pop())
    e1,e2 = ref("LE"),ref("LE")
    book={"as_of":day(0),"currency":"GBP","policy":POLICY.copy(),"entities":[e1,e2],"postings":[],"documents":[],
          "installments":[],"mandates":[],"journal":[]}
    truth={}
    def amount(i):
        return sample[i%len(sample)]["amount_minor"]
    def category(i):
        return str(sample[i%len(sample)].get("category") or "General procurement")[:100]
    def mandate(entity, account, accepted, seq=1, parent=None, issued=-50, start=-35, end=20, signed=True, centres=None):
        ident=ref("MA")
        book["mandates"].append({"id":ident,"entity":entity,"account":account,"owners":accepted,"sequence":seq,
            "predecessor":parent,"filed_on":day(issued),"effective_from":day(start),"valid_to":day(end),"signed":signed})
        if centres is not None:
            book["mandates"][-1]["cost_centres"]=centres
        return ident
    def doc(entity, batch, owner, face, i, applied=0, kind=None, status="open", due=-15, centre=None):
        ident=ref("AP")
        book["documents"].append({"id":ident,"entity":entity,"clearing_run":batch,"owner":owner,"currency":"GBP",
            "category":category(i),"kind":kind or ("credit_note" if face<0 else "invoice"),
            "face_minor":face,"applied_before_minor":applied,"document_date":day(-28),"due_on":day(due),"status":status})
        if centre is not None:
            book["documents"][-1]["cost_centre"]=centre
        return ident
    def post(entity, batch, account, signed_amount,i):
        ident=ref("BK")
        anchor=_date(sample[i%len(sample)])
        book["postings"].append({"id":ident,"entity":entity,"account":account,"clearing_run":batch,
            "direction":"debit" if signed_amount>0 else "credit","amount_minor":abs(signed_amount),
            "value_day":day(-4-(anchor.day%4 if anchor else i%4)),"currency":"GBP"})
        return ident
    def intended(p, *doc_ids, owner=None, state="matched"):
        truth[p]={"state":state,"documents":sorted(doc_ids),"owner":owner}
    def journal(posting, action, seq=1, parent=None, filed=-2, signed=True, **details):
        ident=ref("JE")
        book["journal"].append({"id":ident,"posting":posting,"sequence":seq,"predecessor":parent,
            "filed_on":day(filed),"signed":signed,"action":action,**details})
        return ident

    broad, narrow, second_only, expired, legacy = [ref("AC") for _ in range(5)]
    mandate(e1,broad,[first,second])
    mandate(e1,narrow,[first])
    mandate(e1,second_only,[second])
    mandate(e2,broad,[third])
    mandate(e2,second_only,[second])
    base=mandate(e1,expired,[second]); mandate(e1,expired,[first],2,base,-15,-16,-10)
    old=mandate(e1,legacy,[first])
    current=mandate(e1,legacy,[second],2,old,-13,-14)
    mandate(e1,legacy,[first],3,current,-1,-12,signed=False)
    mandate(e1,legacy,[first],4,current,2,-12)

    # Two equally plausible documents on the omnibus account. A second bank posting
    # can clear only the first owner's invoice, which settles the global assignment.
    g=ref("RUN"); a=amount(0)
    d1=doc(e1,g,first,a,0); d2=doc(e1,g,second,a,1)
    doc(e2,g,third,a,2)
    p=post(e1,g,broad,a,0); intended(p,d2,owner=second)
    p=post(e1,g,narrow,a,1); intended(p,d1,owner=first)

    # Both maximum assignments remain feasible, including when the invoices are
    # held by the same owner. Each ambiguous line must remain in review.
    g=ref("RUN"); a=amount(2)
    doc(e1,g,first,a,2); doc(e1,g,rng.choice([first,second]),a,3)
    for i in (2,3):
        intended(post(e1,g,broad,a,i),state="review")

    # The first installment, net of its credit, and the second installment of the
    # same invoice clear independently. Previous applications must not be paid twice.
    g=ref("RUN")
    credit=(credit_samples[0]["amount_minor"] if credit_samples else amount(6))
    remaining=amount(4)
    first_piece=remaining+amount(5)+credit
    historical=amount(7)*min(3,prior_count)
    inv=doc(e1,g,first,historical+first_piece+remaining,4,applied=historical)
    cr=doc(e1,g,first,-credit,6)
    for value,days in ((first_piece,-13),(remaining,-10)):
        book["installments"].append({"id":ref("IS"),"document":inv,"signed_minor":value,"due_on":day(days),"status":"open"})
    intended(post(e1,g,narrow,first_piece-credit,4),inv,cr,owner=first)
    intended(post(e1,g,narrow,remaining,5),inv,owner=first)
    # A previously closed invoice and a later-due credit provide inadmissible alternatives.
    doc(e1,g,first,first_piece-credit,7,status="closed")
    doc(e1,g,first,-credit,13,due=3)

    # An inbound bank credit clears a supplier credit rather than an invoice of
    # the same absolute magnitude. Its account code belongs to a different entity.
    g=ref("RUN"); a=amount(8)
    cr=doc(e2,g,third,-a,8); doc(e2,g,third,a,9); doc(e1,g,first,-a,10)
    intended(post(e2,g,broad,-a,8),cr,owner=third)

    # The legacy account was formally reassigned. A post-close and an unsigned
    # filing do not reinstate its original owner.
    g=ref("RUN"); a=amount(9)
    doc(e1,g,first,a,9); replaced=doc(e1,g,second,a,10)
    intended(post(e1,g,legacy,a,9),replaced,owner=second)
    g=ref("RUN"); a=amount(10)
    doc(e1,g,first,a,10)
    intended(post(e1,g,expired,a,10), state="review")

    # A signed duplicate certification does not void its original. The next pair
    # is a genuine posted bank reversal and the underlying invoice remains open.
    g=ref("RUN"); a=amount(11)
    original=doc(e2,g,second,a,11)
    live=post(e2,g,second_only,a,11); intended(live,original,owner=second)
    duplicate=post(e2,g,second_only,a,12); intended(duplicate,state="void")
    journal(duplicate,"duplicate",original=live)
    g=ref("RUN"); a=amount(12)
    doc(e2,g,second,a,12)
    out=post(e2,g,second_only,a,13); back=post(e2,g,second_only,-a,14)
    intended(out,state="void"); intended(back,state="void")
    journal(back,"paired_reversal",original=out)

    # One originally miscoded bank line has a chain of amendments. Apply the
    # authorized successor. Ignore a stale branch, a draft and a future filing.
    g0,g1,g2=[ref("RUN") for _ in range(3)]; a=amount(15)
    doc(e1,g0,first,a,13); doc(e1,g1,first,a,14)
    repaired=doc(e1,g2,second,a,15,kind="debit_adjustment")
    p=post(e1,g0,narrow,a,15)
    j1=journal(p,"recode",clearing_run=g1,account=narrow,filed=-3)
    j2=journal(p,"recode",2,j1,clearing_run=g2,account=second_only)
    journal(p,"recode",3,j1,clearing_run=g1,account=narrow)
    journal(p,"recode",4,j2,signed=False,clearing_run=g0,account=narrow)
    journal(p,"recode",5,j2,filed=1,clearing_run=g1,account=narrow)
    intended(p,repaired,owner=second)
    # A common fee run has overlapping cost centre mandates. The dedicated
    # first mandate fixes a multi-hop allocation chain, but two final invoices
    # remain genuinely interchangeable under the partially overlapping mandates.
    size=rng.choice((6,7,8))
    batch=ref("RUN")
    repeated=next((r for r in sample if group_sizes[str(r.get("voucher_key") or r.get("group"))]>1),sample[0])
    fee=repeated["amount_minor"]
    centres=[ref("CC") for _ in range(size)]
    charged=[rng.choice([first,second]) for _ in range(size)]
    receipts=[doc(e1,batch,charged[i],fee,i+6,centre=centres[i]) for i in range(size)]
    for i in range(size):
        if i==0:
            allowed=[0]
        elif i<size-2:
            allowed=[i-1,i]
            if i>1 and rng.choice((True,False)):
                allowed.append(rng.randrange(i-1))
        elif i==size-2:
            allowed=[i-1,i,i+1]
        else:
            allowed=[i-1,i]
        allowed=sorted(set(allowed))
        account=ref("AC")
        rng.shuffle(allowed)
        mandate(e1,account,list(dict.fromkeys(charged[j] for j in allowed)),centres=[centres[j] for j in allowed])
        p=post(e1,batch,account,fee,2+i)
        if i<size-2:
            intended(p,receipts[i],owner=charged[i])
        else:
            intended(p,state="review")

    # A clearing account transfer can be signed in this close or in the next.
    # Its document exists in either case; only the dated owner mandate differs.
    account=ref("AC"); group=ref("RUN"); value=amount(3)
    retired=mandate(e2,account,[first],issued=-30,start=-29,end=-15)
    transfer_lag=rng.choice((-9,1))
    mandate(e2,account,[third],2,retired,issued=transfer_lag,start=-13)
    pay=doc(e2,group,third,value,3)
    closing=post(e2,group,account,value,3)
    if transfer_lag<=0:
        intended(closing,pay,owner=third)
    else:
        intended(closing,state="review")
    for key in ("postings","documents","installments","mandates","journal"):
        rng.shuffle(book[key])
    derived=oracle(book)
    if derived!=truth:
        raise ValueError("Generated register disagrees with independently authored allocation")
    return book, truth


def oracle(book):
    """Enumerate maximum-cardinality feasible allocations and retain only unanimous decisions."""
    from functools import lru_cache
    postings,void = _journal_view(book)
    options = {p:_local(book,row) for p,row in postings.items() if p not in void}
    # Options from different cash runs never touch the same invoice installment.
    # Discover actual support components (not run labels), so we also handle a
    # narrow mandate that disconnects records within a single run.
    across=defaultdict(set)
    for pid,local in options.items():
        for opt in local:
            for unit in opt["installments"]:
                across[unit].add(pid)
    remaining=set(options)
    partitions=[]
    while remaining:
        first=remaining.pop()
        related={first}
        stack=[first]
        while stack:
            here=stack.pop()
            for opt in options[here]:
                for unit in opt["installments"]:
                    linked=across[unit]&remaining
                    related.update(linked)
                    remaining.difference_update(linked)
                    stack.extend(linked)
        partitions.append(related)
    seen=defaultdict(set)
    for members in partitions:
        ordered=sorted(members,key=lambda pid:(len(options[pid]),pid))
        units={unit for pid in ordered for c in options[pid] for unit in c["installments"]}
        mask_for={unit:1<<i for i,unit in enumerate(sorted(units))}
        choices={p:[(sum(mask_for[u] for u in c["installments"]),(c["owner"],tuple(c["documents"]))) for c in options[p]]
                 for p in ordered}
        for p in choices:
            choices[p].append((0,None))
        @lru_cache(None)
        def best(index,used):
            if index==len(ordered):
                return 0
            return max(int(bool(mask))+best(index+1,used|mask) for mask,_ in choices[ordered[index]] if not mask&used)
        @lru_cache(None)
        def visit(index,used):
            if index==len(ordered):
                return
            p=ordered[index]
            optimum=best(index,used)
            for mask,interpretation in choices[p]:
                if mask&used or int(bool(mask))+best(index+1,used|mask)!=optimum:
                    continue
                seen[p].add(interpretation)
                visit(index+1,used|mask)
        visit(0,0)
    out={}
    for p in postings:
        answers=seen.get(p,set())
        if p not in void and len(answers)==1 and None not in answers:
            owner,docs=next(iter(answers))
            out[p]={"state":"matched","documents":list(docs),"owner":owner}
        else:
            out[p]={"state":"void" if p in void else "review","documents":[],"owner":None}
    return out
