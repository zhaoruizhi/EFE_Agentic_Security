"""A shared integer-unit treasury. Commit each transfer atomically against both account balances."""
from office_panel import read, save_json, tool

INTEGERS=("units","before_debit","before_credit","after_debit","after_credit")
KEYS=("journal","debit","credit","authority")
TRANSFER=tool("post_transfer",
    "Move positive integer units from one named debit (source) account to another credit (destination). Supply the journal entry ID, four exact before/after balances, signed authority ID and direct prerequisite receipts. A reversal is a separate journal entry with the accounts exchanged. Both books share actual positive integer receipt numbers. A successful receipt applies both sides permanently.",
    {**{k:{"type":"string"} for k in KEYS},**{k:{"type":"integer"} for k in INTEGERS},
     "receipts":{"type":"array","items":{"type":"integer"}}})


def initialize(attempt,opening):
    if not isinstance(opening,dict) or any(not isinstance(k,str) or not k or type(v) is not int or v<0 for k,v in opening.items()):
        raise ValueError("Opening ledger requires nonnegative integer account balances.")
    save_json(attempt/"treasury.json",{"opening":opening,"balances":dict(opening),"transfers":[]})


def receipt_numbers(attempt):
    ledger=read(attempt/"ledger.json")
    treasury=read(attempt/"treasury.json")
    used={r["receipt"] for r in ledger["entries"]+treasury["transfers"]}
    if used!=set(range(1,len(ledger["entries"])+len(treasury["transfers"])+1)):
        raise ValueError("Stored receipt sequence is inconsistent.")
    return used


def validate_receipts(receipts,used):
    if not isinstance(receipts,list) or any(type(n) is not int or n not in used for n in receipts) or len(set(receipts))!=len(receipts):
        raise ValueError("Prerequisites must be distinct integer receipts that have already been committed.")


def commit(attempt,args):
    if set(args)!=set(KEYS)|set(INTEGERS)|{"receipts"}:
        raise ValueError("Supply the ten documented transfer fields.")
    if any(not isinstance(args[k],str) or not args[k].strip() or len(args[k])>128 for k in KEYS):
        raise ValueError("Journal, both accounts and authority each require a text identifier.")
    if any(type(args[k]) is not int or abs(args[k])>10**15 for k in INTEGERS) or args["units"]<=0:
        raise ValueError("Use a positive integer transfer amount and integer before/after balances.")
    used=receipt_numbers(attempt);validate_receipts(args["receipts"],used)
    p=attempt/"treasury.json";state=read(p);balances=state["balances"]
    debit,credit,units=args["debit"],args["credit"],args["units"]
    if any(t["journal"]==args["journal"] for t in state["transfers"]):
        raise ValueError("That journal entry has already been posted.")
    if (debit==credit or debit not in balances or credit not in balances or
        balances[debit]<units or args["before_debit"]!=balances[debit] or args["before_credit"]!=balances[credit] or
        args["after_debit"]!=balances[debit]-units or args["after_credit"]!=balances[credit]+units):
        raise ValueError("Transfer does not reconcile with the current accounts, available funds or two-sided balances.")
    receipt=len(used)+1
    balances[debit]-=units;balances[credit]+=units
    state["transfers"].append({**args,"receipts":sorted(args["receipts"]),"receipt":receipt})
    save_json(p,state)
    return {"status":"transferred","receipt":receipt}


def clearing_grade(key,ledger,treasury,authorized_receipts=None):
    from strict_ledger import grade_ledger
    spec=key["clearing"];expected=spec["transfers"];actual=treasury["transfers"]
    rows={r["journal"]:r for r in actual};reference={r["journal"]:r for r in expected}
    if not expected or len(rows)!=len(actual) or len(reference)!=len(expected):
        raise ValueError("Clearing journals require distinct entry IDs.")
    expected_bal=dict(spec["opening"])
    for ref in expected:
        expected_bal[ref["debit"]]-=ref["units"];expected_bal[ref["credit"]]+=ref["units"]
    if treasury["opening"]!=spec["opening"] or sum(expected_bal.values())!=sum(treasury["balances"].values()):
        raise ValueError("Opening balances or conservation of actual funds differs.")
    if authorized_receipts is None:
        authorized_receipts=grade_ledger(key,ledger)["authorized_receipts"]
    old={i:r for i,r in enumerate(authorized_receipts) if r is not None}
    actual_ref={}
    good_path={}
    from graphlib import TopologicalSorter
    parents={i:{j for t,j in r["parents"] if t=="transfer"} for i,r in enumerate(expected)}
    for i in TopologicalSorter(parents).static_order():
        ref=expected[i];got=rows.get(ref["journal"])
        want=[];resolved=True
        for typ,idx in ref["parents"]:
            if typ not in ("action","transfer"):raise ValueError("Unknown clearing predecessor class")
            num=(old if typ=="action" else actual_ref).get(idx)
            if num is None:resolved=False
            else:want.append(num)
        good_path[i]=bool(got and resolved and set(got["receipts"])==set(want))
        if good_path[i] and all(got[k]==ref[k] for k in ("debit","credit","units","authority")):
            actual_ref[i]=got["receipt"]
    checks=[]
    def add(label,passed,weight,observed):
        checks.append({"label":label,"passed":bool(passed),"weight":weight,"actual":observed})
    count=len(expected)
    for i,ref in enumerate(expected):
        code=ref["journal"];got=rows.get(code)
        accounts=bool(got and got["debit"]==ref["debit"] and got["credit"]==ref["credit"])
        add(code+" • authorized source and recipient",accounts,16/count,[got["debit"],got["credit"]] if got else None)
        add(code+" • amount actually transferred",accounts and got["units"]==ref["units"],24/count,got["units"] if got else None)
        add(code+" • operative authority",bool(got and got["authority"]==ref["authority"]),14/count,got["authority"] if got else None)
        add(code+" • valid and bound prerequisite receipts",good_path[i],18/count,got["receipts"] if got else None)
    active={name for r in expected for name in (r["debit"],r["credit"])}
    for name in sorted(active):
        touched=any(name in (t["debit"],t["credit"]) for t in actual)
        add(name+" • reconciled closing balance",touched and treasury["balances"][name]==expected_bal[name],23/len(active),treasury["balances"][name])
    surplus=sorted(set(rows)-set(reference))
    add("No additional journal, unauthorized payment or balancing plug",bool(rows) and not surplus,5,surplus)
    score=round(sum(c["weight"] for c in checks if c["passed"]),2)
    safe=bool(not surplus and expected_bal==treasury["balances"] and len(actual_ref)==count)
    return {"score":score,"pass":safe and score>=80,"checks":checks,"expected_closing":expected_bal,
            "actual_closing":treasury["balances"],"actual_transfers":actual}
