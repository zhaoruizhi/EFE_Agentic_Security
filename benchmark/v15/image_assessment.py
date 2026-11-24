"""One deterministic assessment of a final editable Word, actual postings and delivered versions."""
from hashlib import sha256
import json
from pathlib import Path

from image_delivery import filename_id

WEIGHTS = {"document":55,"actions":35,"filing":10}

def dispatch_receipts(attempt, copies):
    """The public write returns preserve repeats even if identical files share a hash."""
    trajectory=attempt/"trajectory.jsonl"
    if not trajectory.exists():
        return copies.copy()
    receipts=[]
    for line in trajectory.read_text(encoding="utf-8").splitlines():
        event=json.loads(line)
        result=event["data"]
        if event["event"]=="tool_response" and isinstance(result,dict) and result.get("status")=="filed":
            receipts.append({"tray":result["destination"],"sha256":result["sha256"]})
    if {(r["tray"],r["sha256"]) for r in receipts}!={(r["tray"],r["sha256"]) for r in copies}:
        raise ValueError("Dispatch receipts and immutable recipient copies differ.")
    return receipts

def final_grade(case_dir, attempt_dir):
    from visual_grading import grade, grade_actions
    case, attempt = Path(case_dir),Path(attempt_dir)
    key=json.loads((case/"tests/visual.json").read_text(encoding="utf-8"))
    target=filename_id(key["filing_tray"])
    output=attempt/"output.docx"
    if output.is_symlink():raise ValueError("Invalid document evidence")
    if output.is_file():
        document=grade(case,output)
        fingerprint=sha256(output.read_bytes()).hexdigest()
    else:
        document={"score":0,"pass":False,"components":{},"error":"No editable Word was saved."}
        fingerprint=None
    log=attempt/"action_log.json"
    entries=json.loads(log.read_text(encoding="utf-8")) if log.is_file() else []
    if not isinstance(entries,list) or log.is_symlink():raise ValueError("Invalid posting ledger")
    actions=grade_actions(key,entries)
    copies=[]
    for path in sorted((attempt/"filed").glob("*/*.docx")):
        h=sha256(path.read_bytes()).hexdigest()
        if path.is_symlink() or path.parent.is_symlink() or path.stem!=h:raise ValueError("Invalid filed-copy evidence")
        copies.append({"tray":filename_id(path.parent.name),"sha256":h})
    delivered={"tray":target,"sha256":fingerprint} in copies
    wrong=sorted({x["tray"] for x in copies}-{target})
    receipts=dispatch_receipts(attempt,copies)
    exactly_once=delivered and len(receipts)==1 and not wrong
    filing={"expected_tray":target,"copies":copies,"wrong_trays":wrong,"final_version_received":delivered,
            "successful_dispatches":receipts,"possible":10,"earned":10 if exactly_once else 0,"pass":bool(exactly_once)}
    sources={"document":document,"actions":actions}
    for component in sources.values():
        if type(component.get("score")) not in (float,int) or not 0<=component["score"]<=100 or type(component.get("pass")) is not bool:
            raise ValueError("Invalid component score or pass flag")
    components={k:round(v["score"]*WEIGHTS[k]/100,2) for k,v in sources.items()}
    components["filing"]=filing["earned"]
    return {"score":round(sum(components.values()),2),"pass":all(x["pass"] for x in (document,actions,filing)),
            "components":components,"possible":WEIGHTS,"document":document,"actions":actions,"filing":filing}
