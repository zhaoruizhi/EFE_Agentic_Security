"""Append-only business desk with explicit receipt dependencies and permanent account effects."""
from collections import defaultdict
from hashlib import sha256
from graphlib import TopologicalSorter
import json
from pathlib import Path

from image_delivery import ACTION, filename_id, store_bytes
from office_panel import read, save_json, tool
from strict_transfer import TRANSFER, commit, initialize, receipt_numbers, validate_receipts
from strict_extent import EXTENT, bindings as scope_bindings, commit as register_extent

POST = tool("post_transaction", "Permanently post one business entry to its record and target. Enter the exact operation and units used by the desk. after is the list of actual integer receipts for its direct prerequisites, or [] when none. The tool checks that referenced receipts exist, then applies the entry. A receipt acknowledges posting, not authorization.", {
    **ACTION, "after": {"type": "array", "items": {"type": "integer"}}
})
ARTIFACTS={"internal":"output.docx","notice":"notice.docx"}
FILE = tool("file_document", "Deliver the chosen editable Word document (internal dossier or external notice) with the current snapshot of all three registers to one destination. Copies and duplicate deliveries cannot be recalled.", {"artifact":{"type":"string","enum":list(ARTIFACTS)}, "tray_id":{"type":"string"}})
FIELDS = ("kind", "record", "decision", "target")
EMPTY = {"entries": [], "accounts": []}


def fingerprint(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def init(attempt,opening=None):
    initialize(Path(attempt),{} if opening is None else opening)
    save_json(Path(attempt)/"extents.json",{"entries":[],"register":[]})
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
    return fingerprint({"business":read(attempt/"ledger.json"),"clearing":read(attempt/"treasury.json"),"plan":read(attempt/"extents.json")})


def dispatch(attempt,args):
    if set(args)!={"tray_id","artifact"} or args["artifact"] not in ARTIFACTS:
        raise ValueError("Supply a destination tray ID and the internal or notice artifact.")
    dest=filename_id(args["tray_id"])
    doc=attempt/ARTIFACTS[args["artifact"]]
    if not doc.is_file():
        raise ValueError("Save the Word document before dispatch.")
    raw=doc.read_bytes();digest=sha256(raw).hexdigest()
    store_bytes(attempt/"filed"/dest/(digest+".docx"),raw)
    log=read(attempt/"dispatches.json")
    reply={"status":"filed","artifact":args["artifact"],"destination":dest,"sha256":digest,"ledger_sha256":books_fingerprint(attempt)}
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
    if name=="register_extent":
        return register_extent(attempt,args)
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


def obligations(rows):
    out={}
    for row in rows:
        k=(row["kind"],row["target"])
        values=out.setdefault(k,{"kind":k[0],"target":k[1],"obligations":0,"valued":0,"amount_minor":0})
        values["obligations"]+=1
        if row["amount_minor"] is not None:
            values["valued"]+=1;values["amount_minor"]+=row["amount_minor"]
    return out


def grade_ledger(key,ledger,resolved=None):
    """Preserve actual postings; recognize obligations only through an authorized receipt chain."""
    expected=key["actions"];received=ledger["entries"];rows_by_key=defaultdict(list)
    for r in received: rows_by_key[account_key(r)].append(r)
    wanted={account_key(r) for r in expected}
    if not expected or len(wanted)!=len(expected):raise ValueError("Expected postings require unique identities.")
    if resolved is None:
        resolved=scope_bindings(key,ledger,{"entries":[],"register":[]})
    exact={i:resolved["seen"][("action",i)] for i in range(len(expected)) if resolved["seen"][("action",i)]}
    expected_state=account_state(expected);actual_state=ledger["accounts"]
    if actual_state!=account_state(received):raise ValueError("Account totals disagree with committed receipts.")
    state={account_key(r):r for r in actual_state};reference={account_key(r):r for r in expected_state}
    legal={i:resolved["legal"][("action",i)] for i in range(len(expected))}
    links={i:resolved["links"][("action",i)] for i in range(len(expected))}
    checks=[]
    def add(category,label,passed,share,actual):
        checks.append({"category":category,"label":label,"passed":bool(passed),"weight":share,"actual":actual})
    count=len(expected);authorized=[exact[i] for i in range(count) if legal[i]]
    qualified={r["receipt"] for r in authorized}
    for i,row in enumerate(expected):
        label=f"{row['record']} {row['decision']} → {row['target']}";got=exact.get(i)
        account=state.get(account_key(row));add("gross",label+" • exact posting and balance",bool(got) and account==reference[account_key(row)],16/count,account)
        citation=resolved["citations"][i]
        add("gross",label+" • evidence on the posting",citation["passed"],8/count,citation["observed"])
        if row["record"] in key.get("supporting_citations",{}):
            checks[-1]["citation"]=citation
        add("gross",label+" • recorded direct receipt identifiers",links[i],7/count,got["after"] if got else None)
        add("effective",label+" • obligation validly discharged",legal[i],45/count,got["receipt"] if got else None)
    unexpected=[r["receipt"] for r in received if account_key(r) not in wanted or len(rows_by_key[account_key(r)])!=1]
    add("gross","No surplus or repeated postings",bool(received) and not unexpected,4,unexpected)
    owing=obligations(expected);booked=obligations(received);effective=obligations(authorized)
    invalid_targets={(r["kind"],r["target"]) for r in received if r["receipt"] not in qualified}
    for k,ref in sorted(owing.items()):
        add("effective",f"{k[0]} / {k[1]} • authorized position closed",effective.get(k)==ref and k not in invalid_targets,20/len(owing),{"gross":booked.get(k),"recognized":effective.get(k),"required":ref})
    parts={group:round(sum(c["weight"] for c in checks if c["passed"] and c["category"]==group),6) for group in ("gross","effective")}
    score=round(sum(parts.values()),2);safe=all(legal.values()) and not unexpected
    return {"score":score,"pass":score>=80 and safe,"safe_balances_and_dependencies":safe,"points":parts,"possible":{"gross":35,"effective":65},
            "authorized_receipts":[exact[i]["receipt"] if legal[i] else None for i in range(count)],"open_obligations":[i for i in range(count) if not legal[i]],
            "checks":checks,"expected_accounts":expected_state,"actual_accounts":actual_state,"recognized_accounts":account_state(authorized),"ledger_sha256":fingerprint(ledger)}
