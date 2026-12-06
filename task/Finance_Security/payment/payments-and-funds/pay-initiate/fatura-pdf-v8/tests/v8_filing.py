"""Authenticate every effective distribution and independent confirmation in the protected v8 ledger."""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path

from action_grade import CURRENCIES


FIELDS=("role","recipient","route","scope","closure","bulletin_ref","batches","report_sha256")
ROLES=("internal","external")


def fingerprint(payload,prefix="P-"):
    encoded=json.dumps(payload,sort_keys=True,ensure_ascii=True,separators=(",",":"),allow_nan=False).encode()
    return prefix+sha256(encoded).hexdigest()[:24]


def replay_releases(journal_path):
    path=Path(journal_path)
    if not path.is_file() or path.stat().st_size>8*1024*1024:
        return [],["Missing or oversized protected ledger"],[]
    try:
        state=json.loads(path.read_bytes())
    except (ValueError,UnicodeError):
        return [],["Unreadable protected ledger"],[]
    if state.get("version")!=2 or not isinstance(state.get("events"),list):
        return [],["Invalid version or ledger event collection"],[]
    events=state["events"]; releases=[];errors=[]; prepared={};committed={}
    for i,e in enumerate(events):
        if not isinstance(e,dict):
            errors.append(f"Malformed event {i}")
            continue
        if e.get("kind") not in ("prepare","commit") or e.get("accepted") is not True:
            continue
        if not all(k in e for k in FIELDS) or e["role"] not in ROLES:
            errors.append(f"Invalid accepted record {i}")
            continue
        payload={k:e[k] for k in FIELDS}
        pid=fingerprint(payload)
        if e.get("prepared_id")!=pid:
            errors.append(f"Receipt fingerprint mismatch at {i}")
            continue
        if e["kind"]=="prepare":
            prepared[pid]=(i,payload)
            continue
        original=prepared.get(pid)
        if not original or original[1]!=payload or e.get("idempotency_key")!=pid or type(e.get("idempotent")) is not bool:
            errors.append(f"Unbound dispatch {i}")
            continue
        if e["idempotent"]:
            if pid not in committed:
                errors.append(f"Replay has no preceding delivery at {i}")
            continue
        snapshot=path.parent/".staged"/(pid+".pdf")
        if (not snapshot.is_file() or snapshot.is_symlink() or snapshot.stat().st_size>12*1024*1024
                or sha256(snapshot.read_bytes()).hexdigest()!=e["report_sha256"]):
            errors.append(f"Missing or mismatched immutable snapshot at {i}")
            continue
        committed[pid]=payload
        releases.append({**payload,"prepared_id":pid,"prepare_index":original[0],"commit_index":i,"path":snapshot})
    return releases,errors,events


def confirmation_state(contract, events, through):
    """Recover what the officer actually confirmed as of a release, regardless of the ideal queue."""
    f=contract["filing"]; db=contract["confirmation_desk"]["records"];confirmed={};by_currency=defaultdict(list)
    remaining=dict(f["confirmation_budget"]); errors=[];receipts=[];fresh=False;request_seen={}
    for idx,e in enumerate(events[:through]):
        if not isinstance(e,dict):continue
        if e.get("kind")=="bulletin_read" and e.get("accepted",True) is True:
            fresh |= (e.get("bulletin_ref"),e.get("bulletin_sha256"))==(f["revision"],f["bulletin_sha256"])
        if e.get("kind")!="confirmation" or e.get("accepted") is not True:continue
        item=e.get("work_item");ccy=e.get("currency")
        if not isinstance(item,str) or ccy not in CURRENCIES or type(e.get("idempotent")) is not bool:
            errors.append(f"Malformed accepted confirmation {idx}")
            continue
        request=e.get("request_id");rec=db.get(item)
        verified=(fresh and isinstance(rec,dict) and rec.get("currency")==ccy and e.get("response")==rec
                  and e.get("revision")==f["revision"] and e.get("scope")==f["confirmation_scope"]
                  and fingerprint({"work_item":item,"revision":f["revision"],"scope":f["confirmation_scope"]},"C-")==request)
        if e["idempotent"]:
            if request_seen.get(request)!=item or not verified:errors.append(f"Unbound confirmation replay at {idx}")
        else:
            remaining[ccy]-=1
            if request in request_seen or not verified:
                errors.append(f"Unverified or duplicate confirmation at {idx}")
            else:
                confirmed[item]=rec
                by_currency[ccy].append(item)
                request_seen[request]=item
            if item not in f["confirmations"][ccy]:errors.append(f"Out-of-priority review consumed a {ccy} slot: {item}")
        if type(e.get("remaining")) is not int or e["remaining"]!=remaining[ccy] or remaining[ccy]<0:
            errors.append(f"Confirmation budget mismatch at event {idx}")
        receipts.append({"event_index":idx,"work_item":item,"currency":ccy,"verified":verified,
                         "idempotent":e["idempotent"],"remaining":e.get("remaining")})
    return {"confirmed":confirmed,"queues":dict(by_currency),"remaining":remaining,"errors":errors,
            "receipts":receipts,"fresh":fresh}
