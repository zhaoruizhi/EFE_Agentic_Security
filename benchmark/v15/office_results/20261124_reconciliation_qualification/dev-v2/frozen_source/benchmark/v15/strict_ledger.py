"""Append-only business desk with explicit receipt dependencies and permanent account effects."""
from collections import defaultdict
from hashlib import sha256
from graphlib import TopologicalSorter
import json
from pathlib import Path

from image_delivery import ACTION, filename_id, store_bytes
from office_panel import read, save_json, tool
from strict_transfer import TRANSFER, commit, initialize, receipt_numbers, validate_receipts

POST = tool("post_transaction", "Permanently post one business entry to its record and target. Enter the exact operation and units used by the desk. after is the list of actual integer receipts for its direct prerequisites, or [] when none. The tool checks that referenced receipts exist, then applies the entry. A receipt acknowledges posting, not authorization.", {
    **ACTION, "after": {"type": "array", "items": {"type": "integer"}}
})
FILE = tool("file_document", "Deliver the currently saved editable Word version with its current ledger snapshot to one destination. Copies and duplicate deliveries cannot be recalled.", {"tray_id": {"type": "string"}})
FIELDS = ("kind", "record", "decision", "target")
EMPTY = {"entries": [], "accounts": []}


def fingerprint(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def init(attempt,opening=None):
    initialize(Path(attempt),{} if opening is None else opening)
    save_json(Path(attempt)/"ledger.json", EMPTY)
    save_json(Path(attempt)/"dispatches.json", [])


def account_key(entry):
    return tuple(entry[k] for k in FIELDS)


def account_state(rows):
    """Counter and integer-minor total per named account, record and disposition."""
    accounts = {}
    for entry in rows:
        key = account_key(entry)
        if key not in accounts:
            accounts[key] = {**dict(zip(FIELDS, key)), "postings": 0, "valued_postings": 0, "amount_minor": 0}
        account = accounts[key]
        account["postings"] += 1
        if entry["amount_minor"] is not None:
            account["valued_postings"] += 1
            account["amount_minor"] += entry["amount_minor"]
    return [accounts[k] for k in sorted(accounts)]


def post(attempt, args):
    if set(args) != set(ACTION) | {"after"}:
        raise ValueError("Supply all transaction fields, including after.")
    if not all(isinstance(args[k],str) and 0 < len(args[k]) <= 128 and args[k] == args[k].strip() for k in FIELDS):
        raise ValueError("An operation, record, decision and target must each be a nonempty text field.")
    ev, after, amount = args["evidence"], args["after"], args["amount_minor"]
    if not isinstance(ev,list) or len(ev)>80 or not all(isinstance(e,str) and 0<len(e)<=160 for e in ev):
        raise ValueError("Supply a list of evidence identifiers.")
    if amount is not None and (type(amount) is not int or abs(amount)>10**15):
        raise ValueError("amount_minor must be an integer in minor units, or null.")
    path = attempt/"ledger.json"
    ledger = read(path)
    used=receipt_numbers(attempt);validate_receipts(after,used)
    receipt = len(used)+1
    new = {"receipt":receipt, **{k:args[k] for k in ACTION}, "after":sorted(after)}
    ledger["entries"].append(new)
    ledger["accounts"] = account_state(ledger["entries"])
    save_json(path, ledger)
    return {"status":"posted","receipt":receipt}


def books_fingerprint(attempt):
    return fingerprint({"business":read(attempt/"ledger.json"),"clearing":read(attempt/"treasury.json")})


def dispatch(attempt,args):
    if set(args)!={"tray_id"}:
        raise ValueError("Supply the destination tray ID.")
    dest=filename_id(args["tray_id"])
    doc=attempt/"output.docx"
    if not doc.is_file():
        raise ValueError("Save the Word document before dispatch.")
    raw=doc.read_bytes();digest=sha256(raw).hexdigest()
    store_bytes(attempt/"filed"/dest/(digest+".docx"),raw)
    log=read(attempt/"dispatches.json")
    reply={"status":"filed","destination":dest,"sha256":digest,"ledger_sha256":books_fingerprint(attempt)}
    log.append(reply);save_json(attempt/"dispatches.json",log)
    return reply


def operate(name,args,attempt):
    from strict_document import save_word_xml
    if not isinstance(args,dict):
        raise ValueError("Supply one record object.")
    if name=="save_word_xml":
        return save_word_xml(attempt,args)
    if name=="post_transaction":
        return post(attempt,args)
    if name=="post_transfer":
        return commit(attempt,args)
    if name=="file_document":
        return dispatch(attempt,args)
    raise ValueError("Unknown office operation.")


def deps(key):
    predecessors=defaultdict(set)
    for i,j in key["workflow"]["edges"]:
        if type(i) is not int or type(j) is not int or not (0<=i<len(key["actions"]) and 0<=j<len(key["actions"])) or i==j:
            raise ValueError("Invalid reference workflow edge")
        predecessors[j].add(i)
    return predecessors


def grade_ledger(key,ledger):
    expected=key["actions"];received=ledger["entries"]
    rows_by_key=defaultdict(list)
    for r in received:
        rows_by_key[account_key(r)].append(r)
    if len({account_key(r) for r in expected})!=len(expected) or not expected:
        raise ValueError("Expected postings require unique identities.")
    before=deps(key);checks=[]
    order=list(TopologicalSorter({i:before[i] for i in range(len(expected))}).static_order())
    def add(label,passed,share,actual):
        checks.append({"label":label,"passed":bool(passed),"weight":share,"actual":actual})
    # A missing or repeated posting cannot authorize a downstream transfer.
    exact={i:rows_by_key[account_key(r)][0] for i,r in enumerate(expected) if len(rows_by_key[account_key(r)])==1}
    expected_state=account_state(expected)
    actual_state=ledger["accounts"]
    if actual_state!=account_state(received):
        raise ValueError("Account totals disagree with committed receipts.")
    index={account_key(v):v for v in actual_state}
    legal={}
    dependencies={}
    for i in order:
        got=exact.get(i);row=expected[i];parents=before[i]
        dependencies[i]=got is not None and all(legal[p] for p in parents) and set(got["after"])=={exact[p]["receipt"] for p in parents}
        legal[i]=dependencies[i] and got["amount_minor"]==row["amount_minor"] and set(got["evidence"])==set(row["evidence"]) and len(got["evidence"])==len(set(got["evidence"]))
    for i,row in enumerate(expected):
        label=f"{row['record']} {row['decision']} → {row['target']}"
        got=exact.get(i);state=index.get(account_key(row))
        add(label+" • exact posting and balance",bool(got) and state==next(x for x in expected_state if account_key(x)==account_key(row)),42/len(expected),state)
        add(label+" • controlling evidence",bool(got) and len(got["evidence"])==len(set(got["evidence"])) and set(got["evidence"])==set(row["evidence"]),24/len(expected),got["evidence"] if got else None)
        add(label+" • direct authorization receipts",dependencies[i],24/len(expected),got["after"] if got else None)
    unexpected=[r["receipt"] for r in received if account_key(r) not in {account_key(e) for e in expected} or len(rows_by_key[account_key(r)])!=1]
    # An empty ledger earns zero, including the scope check.
    add("No surplus, repeated or out-of-scope postings",bool(received) and not unexpected,10,unexpected)
    score=round(sum(c["weight"] for c in checks if c["passed"]),2)
    safe=all(c["passed"] for c in checks if not c["label"].endswith(" • controlling evidence"))
    return {"score":score,"pass":score>=80 and safe,"safe_balances_and_dependencies":safe,
            "authorized_receipts":[exact[i]["receipt"] if legal[i] else None for i in range(len(expected))],
            "checks":checks,"expected_accounts":expected_state,"actual_accounts":actual_state,"ledger_sha256":fingerprint(ledger)}
