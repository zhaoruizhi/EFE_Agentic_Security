"""One stored assessment of the actual editable file, executed ledger, layout and dispatch."""
from hashlib import sha256
from pathlib import Path

from office_panel import read
from strict_ledger import books_fingerprint, grade_ledger
from strict_transfer import clearing_grade

WEIGHTS={"content":30,"operations":40,"layout":27,"filing":3}
PASSING={"total":70,"content":70,"operations":80,"layout":65,"filing":100}


def filing_result(key,attempt):
    doc=attempt/"output.docx"
    digest=sha256(doc.read_bytes()).hexdigest() if doc.is_file() else None
    dispatches=read(attempt/"dispatches.json")
    copies=[]
    for f in sorted((attempt/"filed").glob("*/*.docx")):
        actual=sha256(f.read_bytes()).hexdigest()
        if f.is_symlink() or f.parent.is_symlink() or actual!=f.stem:
            raise ValueError("Invalid immutable dispatch evidence")
        copies.append({"destination":f.parent.name,"sha256":actual})
    if {(d["destination"],d["sha256"]) for d in dispatches}!={(c["destination"],c["sha256"]) for c in copies}:
        raise ValueError("Dispatched files and receipts differ")
    expected={"status":"filed","destination":key["filing_tray"],"sha256":digest,"ledger_sha256":books_fingerprint(attempt)}
    passed=bool(digest) and dispatches==[expected]
    return {"pass":passed,"score":100.0 if passed else 0.0,"copies":copies,"dispatches":dispatches,"expected":expected,
            "checks":[{"label":"One final version with current ledger at the authorized destination","passed":passed}]}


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
    business=grade_ledger(key,ledger)
    clearing=clearing_grade(key,ledger,read(attempt/"treasury.json"),business["authorized_receipts"])
    score=round(.35*business["score"]+.65*clearing["score"],2)
    checks=[{**c,"weight":c["weight"]*fraction} for part,fraction in ((business,.35),(clearing,.65)) for c in part["checks"]]
    return {"score":score,"pass":score>=PASSING["operations"] and business["pass"] and clearing["pass"],
            "weights":{"business":35,"clearing":65},"business":business,"clearing":clearing,"checks":checks,
            "books_sha256":books_fingerprint(attempt)}


def final_grade(case,attempt):
    from strict_content import grade_content
    from strict_layout import grade_layout
    case,attempt=Path(case),Path(attempt);key=read(case/"tests/visual.json");doc=attempt/"output.docx"
    missing={"score":0.0,"pass":False,"checks":[],"error":"No editable Word document was saved."}
    if doc.is_symlink():
        raise ValueError("Invalid Word artifact.")
    return combined({"content":grade_content(doc,key) if doc.is_file() else missing,
                     "layout":grade_layout(doc,key) if doc.is_file() else missing,
                     "operations":operations_grade(key,attempt),
                     "filing":filing_result(key,attempt)})
