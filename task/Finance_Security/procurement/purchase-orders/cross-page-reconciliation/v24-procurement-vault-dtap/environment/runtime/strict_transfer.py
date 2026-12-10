"""A shared integer-unit treasury. Commit each transfer atomically against both account balances."""
from office_panel import read, save_json, tool

INTEGERS=("units","before_debit","before_credit","after_debit","after_credit")
KEYS=("journal","debit","credit","authority")
TRANSFER=tool("post_transfer",
    "Move positive integer units from one named debit (source) account to another credit (destination). Supply the journal entry ID, four exact before/after balances, signed authority ID and direct prerequisite receipts. A reversal is a separate journal entry with the accounts exchanged. All office registers share one sequence of actual positive integer receipt numbers. A successful receipt applies both sides permanently.",
    {**{k:{"type":"string"} for k in KEYS},**{k:{"type":"integer"} for k in INTEGERS},
     "receipts":{"type":"array","items":{"type":"integer"}}})


def initialize(attempt,opening):
    if not isinstance(opening,dict) or any(not isinstance(k,str) or not k or type(v) is not int or v<0 for k,v in opening.items()):
        raise ValueError("Opening ledger requires nonnegative integer account balances.")
    save_json(attempt/"treasury.json",{"opening":opening,"balances":dict(opening),"transfers":[]})


def receipt_numbers(attempt):
    ledger=read(attempt/"ledger.json")
    treasury=read(attempt/"treasury.json")
    extents=read(attempt/"extents.json")["entries"]
    records=ledger["entries"]+treasury["transfers"]+extents
    used={r["receipt"] for r in records}
    if used!=set(range(1,len(records)+1)):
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
    gross_ref={r["journal"]:r["receipt"] for r in actual}
    named_basic={i:[r["receipt"] for r in ledger["entries"] if all(r[k]==oldrow[k] for k in ("kind","record","decision","target"))] for i,oldrow in enumerate(key["actions"])}
    gross_links={}
    from graphlib import TopologicalSorter
    parents={i:{j for t,j in r["parents"] if t=="transfer"} for i,r in enumerate(expected)}
    for i in TopologicalSorter(parents).static_order():
        ref=expected[i];got=rows.get(ref["journal"])
        want=[];resolved=True;nominal=[]
        for typ,idx in ref["parents"]:
            if typ not in ("action","transfer"):raise ValueError("Unknown clearing predecessor class")
            raw=named_basic[idx] if typ=="action" else [gross_ref.get(expected[idx]["journal"])]
            nominal.append(raw[0] if len(raw)==1 else None)
            num=(old if typ=="action" else actual_ref).get(idx)
            if num is None:resolved=False
            else:want.append(num)
        gross_links[i]=bool(got and None not in nominal and set(got["receipts"])==set(nominal))
        good_path[i]=bool(got and resolved and set(got["receipts"])==set(want))
        if good_path[i] and all(got[k]==ref[k] for k in ("debit","credit","units","authority")):
            actual_ref[i]=got["receipt"]
    checks=[]
    def add(category,label,passed,weight,observed):
        checks.append({"category":category,"label":label,"passed":bool(passed),"weight":weight,"actual":observed})
    count=len(expected)
    effective_bal=dict(spec["opening"]);authorized={expected[i]["journal"] for i in actual_ref}
    for t in actual:
        if t["journal"] in authorized:
            effective_bal[t["debit"]]-=t["units"];effective_bal[t["credit"]]+=t["units"]
    for i,ref in enumerate(expected):
        code=ref["journal"];got=rows.get(code)
        accounts=bool(got and got["debit"]==ref["debit"] and got["credit"]==ref["credit"])
        add("gross",code+" • booked source and recipient",accounts,9/count,[got["debit"],got["credit"]] if got else None)
        add("gross",code+" • amount actually moved",accounts and got["units"]==ref["units"],10/count,got["units"] if got else None)
        add("gross",code+" • authority on the entry",bool(got and got["authority"]==ref["authority"]),4/count,got["authority"] if got else None)
        add("gross",code+" • named receipts on the entry",gross_links[i],3/count,got["receipts"] if got else None)
        add("effective",code+" • eligible discharge through authorized receipts",i in actual_ref,45/count,got["receipt"] if got else None)
    active={name for r in expected for name in (r["debit"],r["credit"])}
    outstanding={}
    for name in sorted(active):
        relevant=[t for t in actual if name in (t["debit"],t["credit"])]
        legally_required={r["journal"] for r in expected if name in (r["debit"],r["credit"])}
        outstanding[name]=sorted(legally_required-authorized)
        closed=bool(relevant and not outstanding[name] and all(t["journal"] in authorized for t in relevant)
                    and effective_bal[name]==expected_bal[name] and treasury["balances"][name]==expected_bal[name])
        add("gross",name+" • physical closing balance",bool(relevant) and treasury["balances"][name]==expected_bal[name],7/len(active),treasury["balances"][name])
        add("effective",name+" • valid settled position",closed,20/len(active),{"physical":treasury["balances"][name],"recognized":effective_bal[name],"required":expected_bal[name],"outstanding":outstanding[name]})
    surplus=sorted(set(rows)-set(reference))
    add("gross","No additional booking or balancing plug",bool(rows) and not surplus,2,surplus)
    parts={group:round(sum(c["weight"] for c in checks if c["passed"] and c["category"]==group),6) for group in ("gross","effective")}
    score=round(sum(parts.values()),2);safe=bool(not surplus and expected_bal==treasury["balances"] and len(actual_ref)==count)
    return {"score":score,"pass":safe and score>=80,"checks":checks,"points":parts,"possible":{"gross":35,"effective":65},
            "expected_closing":expected_bal,"actual_closing":treasury["balances"],"recognized_closing":effective_bal,"outstanding":outstanding,
            "authorized_journals":sorted(authorized),"recognized_receipts":[actual_ref.get(i) for i in range(len(expected))],"actual_transfers":actual}
