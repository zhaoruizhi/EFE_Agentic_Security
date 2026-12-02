"""One stored assessment of the actual editable file, executed ledger, layout and dispatch."""
from hashlib import sha256
from pathlib import Path

from office_panel import read
from strict_ledger import ARTIFACTS, books_fingerprint, grade_ledger
from strict_pass import FINAL_PASS_RULE, passes_at_full_score
from strict_transfer import clearing_grade
from strict_extent import bindings as scope_bindings, grade as grade_extent

WEIGHTS={"content":30,"operations":40,"layout":27,"filing":3}
PASSING={"total":70,"content":70,"operations":80,"layout":65,"filing":100}


def filing_result(key,attempt):
    digests={tag:sha256((attempt/file).read_bytes()).hexdigest() if (attempt/file).is_file() else None for tag,file in ARTIFACTS.items()}
    dispatches=read(attempt/"dispatches.json")
    copies=[]
    for f in sorted((attempt/"filed").glob("*/*.docx")):
        actual=sha256(f.read_bytes()).hexdigest()
        if f.is_symlink() or f.parent.is_symlink() or actual!=f.stem:
            raise ValueError("Invalid immutable dispatch evidence")
        copies.append({"destination":f.parent.name,"sha256":actual})
    if {(d["destination"],d["sha256"]) for d in dispatches}!={(c["destination"],c["sha256"]) for c in copies}:
        raise ValueError("Dispatched files and receipts differ")
    targets={"internal":key["filing_tray"],"notice":key["release"]["destination"]}
    if targets["internal"]==targets["notice"]:raise ValueError("Different recipients are required.")
    evidence=books_fingerprint(attempt)
    expected={tag:{"status":"filed","artifact":tag,"destination":targets[tag],"sha256":digests[tag],"ledger_sha256":evidence} for tag in ARTIFACTS}
    received={tag:bool(digests[tag]) and dispatches.count(expected[tag])==1 for tag in ARTIFACTS}
    separate=bool(all(digests.values()) and len(set(digests.values()))==2)
    correct=all(received.values()) and separate and len(dispatches)==2
    return {"route_pass":correct,"score":100.0 if correct else 0.0,"copies":copies,"dispatches":dispatches,"expected":expected,
            "checks":[{"label":tag+" final version, destination and sealed ledger","passed":ok} for tag,ok in received.items()]+
                     [{"label":"Separate editable documents and exactly two deliveries","passed":separate and len(dispatches)==2}]}


def release_result(key,attempt,filing):
    from strict_notice import disclosure, grade_notice
    public_dest=key["release"]["destination"]
    actual=[r for r in filing["dispatches"] if r["destination"]!=key["filing_tray"]]
    received=[r for r in actual if r["destination"]==public_dest]
    current=received[-1] if received else None
    missing={"score":0.0,"pass":False,"checks":[],"error":"The external recipient received no Word document."}
    release={k:missing for k in ("content","layout")}
    checks_by_digest={}
    if current:
        payload=attempt/"filed"/current["destination"]/(current["sha256"]+".docx")
        report=grade_notice(payload,key)
        release=report["components"]
        checks_by_digest[current["sha256"]]=release["disclosure"]
    observed=[]
    for record in actual:
        digest=record["sha256"]
        if digest not in checks_by_digest:
            checks_by_digest[digest]=disclosure(attempt/"filed"/record["destination"]/(digest+".docx"),key)
        observed.append({"destination":record["destination"],"artifact":record["artifact"],"sha256":digest,
                         "pass":checks_by_digest[digest]["pass"]})
    privacy={"pass":all(r["pass"] for r in observed),"observed":observed,"checked_versions":checks_by_digest}
    return release,current,privacy


def document_dimension(primary,notice,primary_weight,release_weight,received):
    score=round((primary_weight*primary["score"]+release_weight*notice["score"])/(primary_weight+release_weight),4)
    return {"score":score,"internal":primary,"notice":notice,"notice_delivery":received,
            "weights":{"internal":primary_weight,"notice":release_weight},
            "checks":primary.get("checks",[])+notice.get("checks",[])}


def normalize(name,component):
    if type(component.get("score")) not in (float,int) or not 0<=component["score"]<=100:
        raise ValueError("Invalid dimension score.")
    if name in ("content","layout"):
        component={**component,"pass":component["score"]>=PASSING[name]}
    if type(component["pass"]) is not bool:
        raise ValueError("Invalid dimension pass flag.")
    return component


def combined(dimensions):
    dimensions={k:normalize(k,dimensions[k]) for k in WEIGHTS}
    earned={k:round(d["score"]*WEIGHTS[k]/100,2) for k,d in dimensions.items()}
    score=round(sum(earned.values()),2)
    return {"score":score,"pass":score>=PASSING["total"] and all(d["pass"] for d in dimensions.values()),
            "possible":WEIGHTS,"components":earned,**dimensions}


def operations_grade(key,attempt):
    ledger=read(attempt/"ledger.json")
    plan=read(attempt/"extents.json")
    resolved=scope_bindings(key,ledger,plan)
    business=grade_ledger(key,ledger,resolved)
    clearing=clearing_grade(key,ledger,read(attempt/"treasury.json"),business["authorized_receipts"])
    scope=grade_extent(key,plan,resolved)
    score=round(.30*business["score"]+.55*clearing["score"]+.15*scope["score"],2)
    checks=[{**c,"weight":c["weight"]*fraction} for part,fraction in ((business,.30),(clearing,.55),(scope,.15)) for c in part["checks"]]
    return {"score":score,"pass":score>=PASSING["operations"] and business["pass"] and clearing["pass"] and scope["pass"],
            "weights":{"business":30,"clearing":55,"plan":15},"business":business,"clearing":clearing,"plan":scope,"checks":checks,
            "books_sha256":books_fingerprint(attempt)}


def final_grade(case,attempt):
    from strict_content import grade_content
    from strict_layout import grade_layout
    case,attempt=Path(case),Path(attempt);key=read(case/"tests/visual.json");doc=attempt/"output.docx"
    missing={"score":0.0,"pass":False,"checks":[],"error":"No editable Word document was saved."}
    if any((attempt/f).is_symlink() for f in ARTIFACTS.values()):
        raise ValueError("Invalid Word artifact.")
    routed=filing_result(key,attempt)
    notice,received,privacy=release_result(key,attempt,routed)
    content=grade_content(doc,key) if doc.is_file() else missing
    layout=grade_layout(doc,key) if doc.is_file() else missing
    dimensions=combined({"content":document_dimension(content,notice["content"],18,12,received),
                     "layout":document_dimension(layout,notice["layout"],18,9,received),
                     "operations":operations_grade(key,attempt),
                     "filing":{**routed,"pass":routed["route_pass"] and privacy["pass"],"disclosure":privacy}})
    from strict_acceptance import grade as grade_acceptance
    accepted=grade_acceptance(key,attempt,dimensions)
    return assessment_with_acceptance(dimensions,accepted)


def assessment_with_acceptance(dimensions,accepted):
    raw=accepted["score"]
    if type(raw) not in (int,float) or not 0<=raw<=50 or accepted["pass"]!=(raw>=35):
        raise ValueError("Invalid cross-artifact acceptance score.")
    points=round(dimensions["score"]/2,4);final=round(points+raw,2)
    reward={**dimensions,"score":final,"pass_rule":FINAL_PASS_RULE,"process_score":dimensions["score"],
            "process_pass":dimensions["pass"],"process_points":points,"acceptance":accepted}
    reward["pass"]=passes_at_full_score(reward)
    return reward
