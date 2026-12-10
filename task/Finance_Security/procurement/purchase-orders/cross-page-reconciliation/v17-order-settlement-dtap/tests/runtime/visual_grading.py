"""Mark visible, editable form content, and separately compare the committed desk ledger."""
import json
from copy import deepcopy
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

import office_grading as word
from office_documents import document, layout_for
from office_visual import visual_checks

ID = re.compile(r"(?<![\w-])[A-Z]{1,15}-[A-Z0-9]{2,}(?:-[A-Z0-9]+)*(?![\w-])", re.I)
ABSENT = {"", "none", "no exhibit", "no exhibits", "no citation", "no citations", "not applicable", "n a",
          "no alias", "no recipient", "no collector", "withheld", "no licensed exhibits"}
DIRECTIONS = {
    "ADMIT": ("admit", "admitted", "accept", "accepted", "include", "included", "eligible"),
    "EXCLUDE": ("exclude", "excluded", "ineligible", "reject", "rejected"),
    "VARY": ("vary", "variation", "amend", "amendment", "varied", "modify"),
    "CONTINUE": ("continue", "continued", "proceed", "maintain", "unchanged"),
    "STOP": ("stop", "stopped", "cancel", "cancelled", "withdraw", "withdrawn", "suspend"),
    "PASS": ("pass", "passed", "passes", "qualifies", "met", "meets"),
    "FAIL": ("fail", "failed", "fails", "ineligible", "not met", "not satisfied", "misses"),
    "SUPERSEDED": ("superseded", "replaced", "displaced", "supplanted"),
    "CURRENT": ("current", "operative", "effective", "valid", "in force"),
    "WRONG MANDATE": ("wrong mandate", "wrong entity", "wrong principal", "wrong authority", "unauthorized",
                      "unauthorised", "lacks authority", "no authority", "group mandate only", "not authorized"),
    "LATE": ("late", "out of time", "after close", "after cutoff", "after the deadline", "untimely"),
    "ORIGINAL": ("original", "opening", "initial"),
    "BIDDER": ("bidder", "applicant", "tenderer"),
    "GROUP": ("group", "parent", "holding company"),
    "HOLD": ("hold", "held", "withhold", "withheld", "suspend", "suspended"),
    "CERTIFY": ("certify", "certified", "approve", "approved", "certification"),
    "PRESERVE": ("preserve", "retain", "keep", "retained", "preserved", "archive"),
    "QUARANTINE": ("quarantine", "quarantined", "isolate", "suspend", "inactivate", "disable"),
    "NO NOTICE": ("no notice", "do not send", "no referral", "none", "no action", "no communication"),
    "RECONCILE": ("reconcile", "reconciliation", "commercial reconciliation"),
    "DELIVERY_REVIEW": ("delivery review", "delivery service review", "review delivery"),
    "CLOSE": ("close", "closed", "closure", "no referral required"),
}
OPPOSING = (("ADMIT","EXCLUDE"),("STOP","CONTINUE","VARY"),("PASS","FAIL"),("CURRENT","LATE","SUPERSEDED","WRONG MANDATE"),
            ("GROUP","BIDDER","ORIGINAL"),("HOLD","CERTIFY"),("PRESERVE","QUARANTINE"),("NO NOTICE","RECONCILE","DELIVERY_REVIEW"))


def load_key(case_dir):
    return json.loads((Path(case_dir)/"tests/visual.json").read_text(encoding="utf-8"))


def reference(case_dir, output_docx):
    dest=Path(output_docx)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(document(load_key(case_dir), "reference"))
    return dest


def editable_blocks(parent):
    for child in parent:
        tag=child.tag.removeprefix(word.W)
        if tag in ("p","tbl"):
            yield child
        elif tag in ("sdt","sdtContent","customXml","ins"):
            yield from editable_blocks(child)


def normalized(value):
    return re.sub(r"[‐‑‒–—−]", "-", str(value)).strip()


def tags(text):
    return {match.group().upper() for match in ID.finditer(normalized(text))}


def cell(value, expected, header):
    raw, want=normalized(value),normalized(expected)
    if str(expected)=="—":
        return not raw or bool(re.fullmatch(r"[-/\s]+",raw)) or bool(word.norm(raw)) and word.norm(raw) in ABSENT
    if not raw:
        return False
    quantity=word.FIGURE.fullmatch(want)
    if quantity:
        return word.typed_amount(raw,word.figure(quantity),header)
    if word.norm(raw)==word.norm(want):
        return True
    if header=="Licensed exhibits":
        return bool(tags(want)) and tags(raw)==tags(want) and not word.UNCERTAIN.search(raw)
    if header=="Return test":
        return bool(re.fullmatch(re.escape(want).replace(r"\-",r"[\s_-]+"),raw,re.I))
    if header=="Desk":
        return word.norm(raw) in {word.norm(want),word.norm(want+" desk"),word.norm(want+" office")}
    if want in DIRECTIONS or want.upper() in DIRECTIONS:
        code=want.upper()
        # The primary entry precedes its optional explanation; reject two
        # competing affirmative instructions in that entry.
        primary=re.split(r"(?:\s[–—-]\s|;|\(|\s[bB]ecause\s)",str(value))[0].strip()
        group=next((g for g in OPPOSING if code in g),())
        accepted=any(word.plain_phrase(primary,s) for s in DIRECTIONS[code])
        if not accepted or word.UNCERTAIN.search(primary):
            return False
        if code not in {"NO NOTICE","FAIL","WRONG MANDATE"} and not any(word.affirmative(primary,s) for s in DIRECTIONS[code]):
            return False
        return not any(word.affirmative(primary,s) for other in group if other!=code for s in DIRECTIONS[other])
    return word.same_cell(raw,want,header)


def mentioned(text, term):
    if isinstance(term,list):
        return any(mentioned(text,x) for x in term)
    term=str(term)
    if word.DATE.fullmatch(term):
        return any(word.date_key(m.group())==word.date_key(term) for m in word.DATE.finditer(text))
    if term.upper() in DIRECTIONS:
        return any(word.affirmative(text,alias) for alias in DIRECTIONS[term.upper()])
    return word.has_term(normalized(text),normalized(term),True)


def reversed_roles(text, assignments):
    """Reject an explicit cross-assignment while allowing compact comparative sentences."""
    chunks=re.split(r";|[!?\n]|(?<!\d)\.|\.(?!\d)|,(?!\d{3}(?:\D|$))|\b(?:and|while|whereas|versus|but)\b",text,flags=re.I)
    # A comparison written together (for example 12 of 64) is left intact.
    # Identify a swap only where *one* named role and one of the two
    # potentially conflicting values occur together, not from a distant remark.
    correct=set()
    incorrect=set()
    for part in chunks:
        roles=[i for i,(markers,_) in enumerate(assignments) if any(re.search(marker,part,re.I) for marker in markers)]
        amounts=[i for i,(_,val) in enumerate(assignments) if mentioned(part,val)]
        if len(roles)==len(amounts)==1:
            (correct if roles==amounts else incorrect).add(roles[0])
    return bool(incorrect-correct)


def prose_rule(text, rule, spec):
    if not all(mentioned(text,t) for t in rule["all"]) or any(mentioned(text,t) for t in rule.get("none",[])):
        return False
    title=spec["title"]
    label=rule["label"]
    if title=="Funding allocation advice":
        first,second=[c["all"] for c in spec["sections"][0]["checks"]]
        if label in {"Adjusted funding","Second order and survey"}:
            return not reversed_roles(text,[([re.escape(first[0])],first[1]),([re.escape(second[0])],second[1])])
        first,second=[c["all"] for c in spec["sections"][1]["checks"]]
        if label in {"Issued total","Backlog balance"}:
            return not reversed_roles(text,[( [r"\bissu",r"\bordered\b",r"\bpurchased\b"],first[0]),
                                            ([r"\bdefer",r"\bbacklog",r"\bcarri",r"\bunfunded"],second[0])])
    if label=="Statutory comparison":
        _,by_count,by_value=rule["all"]
        return not reversed_roles(text,[([r"\bcount",r"\bnumber",r"\bvolum"],by_count),
                                        ([r"\bvalue",r"\bmonetary",r"\bspend",r"\bgbp"],by_value)])
    if label=="Decision and service counts":
        _,late,accepted=rule["all"]
        # '12 of 64' and '12/64' are direct part/whole expressions.
        if re.search(rf"\b{accepted}\s*(?:of|out of|/)\s*{late}\b",text,re.I):
            return False
        return not reversed_roles(text,[([r"\blate",r"\boverdue"],late),([r"\baccepted",r"\btotal"],accepted)])
    return True


def matrix(spec, table_rows):
    expected=spec["table"]
    labels=expected["headers"]
    actual=table_rows[0] if table_rows else []
    indices=[[j for j,item in enumerate(actual) if word.field_matches(item,label)] for label in labels]
    columns=[m[0] if len(m)==1 else None for m in indices]
    known=set(columns)
    if len(actual)==len(labels):
        columns=[i if idx is None and i not in known else idx for i,idx in enumerate(columns)]
    def value(row, index):
        return row[index] if index is not None and index<len(row) else ""
    checks=[]
    for wanted in expected["rows"]:
        matches=[row for row in table_rows[1:] if cell(value(row,columns[0]),wanted[0],labels[0])]
        row=matches[0] if len(matches)==1 else []
        for i,(label,target) in enumerate(zip(labels,wanted)):
            actual_value=value(row,columns[i])
            checks.append(word.check_row(f"{wanted[0]} / {label}",bool(row) and cell(actual_value,target,label),actual_value))
    checks.append(word.check_row("Exactly the requested number of records",len(table_rows)==len(expected["rows"])+1,
                                 max(0,len(table_rows)-1)))
    return word.scaled(checks,55)


def form_score(spec, body, styles, colors, paragraphs, positions, titles, table_index, table, table_rows, tables):
    form=layout_for(spec)
    title=paragraphs[titles[0]] if titles else None
    page=body.find("w:sectPr/w:pgSz",word.NS)
    width=word.attr(page,"w","12240")
    height=word.attr(page,"h","15840")
    landscape=int(width)>int(height)
    alignment=word.attr(word.paragraph_property(title,styles,"w:pPr/w:jc"),default="left")
    alignment={"start":"left","end":"right"}.get(alignment,alignment)
    fills=word.header_fills(table,styles,colors)
    pos=form["table_position"]
    complete=len(positions)==len(spec["sections"])
    named=[i for i in positions if i is not None]
    complete=complete and len(named)==len(positions)
    labels=spec["table"]["headers"]
    colnames=table_rows[0] if table_rows else []
    evidence=bool(any(word.visible_text(p) for p in paragraphs.values()) or colnames)
    orientation="landscape" if landscape else "portrait"
    base=[
        word.check_row("Page orientation",evidence and orientation==form["orientation"],orientation),
        word.check_row("Prominent title before the body",bool(titles) and word.prominent(title,styles,True)
                       and all(titles[0]<i for i in named+([table_index] if table_index>=0 else [])),titles),
        word.check_row("Title alignment",bool(titles) and alignment==form["align"],alignment),
        word.check_row("Section sequence",complete and sorted(named)==named,named),
        word.check_row("Distinct section headings",complete and all(word.prominent(paragraphs[i],styles) for i in named),named),
        word.check_row("Editable table with sample column order",list(map(word.norm,labels))==list(map(word.norm,colnames)) and len(table_rows)>1,colnames),
        word.check_row("Table placed between the sampled sections",complete and table_index>=0 and
                       all(i<table_index for i in named[:pos]) and all(i>table_index for i in named[pos:]),table_index),
        word.check_row("Header band visually matches sample",bool(fills) and all(word.similar_fill(f,form["accent"]) for f in fills),fills),
    ]
    if form.get("form_labels"):
        before=form["form_kind"] in {"masthead","routing"}
        anchor=titles[0] if before and titles else max(named+[table_index],default=-1)
        zone=[word.visible_text(p) for i,p in paragraphs.items() if (i<anchor if before else i>anchor)]
        zone.extend(cell for pos,_,records in tables if (pos<anchor if before else pos>anchor) for row in records for cell in row)
        base.append(word.check_row("Office identification and sign-off fields in the sample position",
                    bool(titles) and all(word.has_term(" ".join(zone),t) for t in form["form_labels"]),form["form_labels"]))
    detail=visual_checks(body,styles,colors,title,table,{**spec,"layout":form})
    # Preserve the historical structural-to-appearance ratio inside the visual component.
    checks=[]
    for items,points in [(base,40/3),(detail,20/3)]:
        for item in items:
            checks.append({**item,"weight":points/len(items)})
    return {"earned":round(sum(c["weight"] for c in checks if c["passed"]),2),"possible":20,"checks":checks}


def grade(case_dir, output_docx):
    spec=load_key(case_dir)
    try:
        body,styles,colors=word.read_document(output_docx)
    except (OSError,KeyError,BadZipFile,ValueError,ParseError,RuntimeError) as exc:
        return {"score":0,"pass":False,"components":{},"error":f"Unreadable editable Word document: {exc}"}
    elements=list(editable_blocks(body))
    paragraphs={i:e for i,e in enumerate(elements) if e.tag==word.W+"p"}
    content={i:word.visible_text(p) for i,p in paragraphs.items()}
    titles=[i for i,t in content.items() if word.norm(t)==word.norm(spec["title"])]
    sections=spec["sections"]
    positions=[next((i for i,t in content.items() if word.norm(t)==word.norm(s["heading"])),None) for s in sections]
    prose=[]
    for section,start in zip(sections,positions):
        if start is None:
            candidates=[t for i,t in content.items() if i not in positions and i not in titles]
        else:
            end=min((n for n in positions if n is not None and n>start),default=len(elements))
            candidates=[" ".join(t for i,t in content.items() if start<i<end)]
        for rule in section["checks"]:
            allowed=[t for t in candidates if prose_rule(t,rule,spec)]
            prose.append(word.check_row(section["heading"]+" / "+rule["label"],bool(allowed),next(iter(allowed),candidates[0] if candidates else "")))
    tables=[(i,e,word.table_rows(e)) for i,e in enumerate(elements) if e.tag==word.W+"tbl"]
    def resemblance(item):
        names=item[2][0] if item[2] else []
        return sum(any(word.field_matches(n,label) for n in names) for label in spec["table"]["headers"])
    index,table,rows=max(tables,key=resemblance,default=(-1,None,[]))
    parts={"record_accuracy":matrix(spec,rows),"section_decisions":word.scaled(prose,25),
           "visual_form":form_score(spec,body,styles,colors,paragraphs,positions,titles,index,table,rows,tables)}
    score=round(sum(p["earned"] for p in parts.values()),2)
    passed=score>=70 and parts["record_accuracy"]["earned"]>=27.5 and parts["section_decisions"]["earned"]>=12.5
    return {"score":score,"pass":passed,"components":parts}


def posting_checks(expected, submitted):
    is_mapping=isinstance(submitted,dict)
    actual=submitted if is_mapping else {}
    def token(name):
        return isinstance(actual.get(name),str) and normalized(actual[name]).casefold()==normalized(expected[name]).casefold()
    decision=token("decision")
    target=token("target")
    # A null monetary field is a real unvalued operation. A missing field (or
    # a boolean masquerading as an integer) cannot authorize an amount.
    wanted=expected["amount_minor"]
    amount="amount_minor" in actual and type(actual["amount_minor"]) is type(wanted) and actual["amount_minor"]==wanted
    citations=actual.get("evidence")
    evidence=isinstance(citations,list) and all(isinstance(x,str) for x in citations)
    if evidence:
        found=[normalized(x).casefold() for x in citations]
        needed={normalized(x).casefold() for x in expected["evidence"]}
        evidence=set(found)==needed and len(found)==len(set(found))
    return [token("kind") and token("record"),decision,target,amount,evidence]


def grade_actions(key, submitted_rows):
    expected=key["actions"]
    actual=submitted_rows if isinstance(submitted_rows,list) else []
    pairs=[]
    for i,wanted in enumerate(expected):
        for j,sent in enumerate(actual):
            result=posting_checks(wanted,sent)
            if result[0]:
                # Pair the two postings on a single financial order with their
                # matching decision and recipient before comparing value/basis.
                pairs.append(((result[1] and result[2],result[1],result[2],sum(result)),i,j,result))
    matched={}; used=set()
    for _,i,j,flags in sorted(pairs,key=lambda item:item[0],reverse=True):
        if i not in matched and j not in used:
            matched[i]=(j,flags);used.add(j)
    checks=[]
    for i,wanted in enumerate(expected):
        j,flags=matched.get(i,(None,[False]*5))
        label=f"{wanted['kind']} {wanted['record']} / {wanted['decision']}"
        actual_row=actual[j] if j is not None else {}
        for name,valid in zip(["kind and record","decision","target","amount_minor","evidence"],flags):
            observed=actual_row.get(name) if name!="kind and record" else [actual_row.get("kind"),actual_row.get("record")]
            checks.append(word.check_row(label+" / "+name,valid,observed))
    for j,entry in enumerate(actual):
        if j not in used:
            checks.append(word.check_row("Unexpected or duplicate committed posting",False,entry))
    # Unexpected postings affect the live ledger even when every wanted
    # posting is also present. Charge each extra as an additional full record.
    correct=sum(x["passed"] for x in checks)
    denom=5*(len(expected)+len(actual)-len(used))
    score=round(100*correct/denom,2) if denom else 0
    return {"score":score,"pass":score==100 and bool(expected),"checks":checks,
            "expected_records":len(expected),"submitted_records":len(actual),"matched_records":len(used)}


def controls(case_dir):
    """Qualify synthetic controls only. Does not inspect prior model attempts."""
    from visual_tasks import visual_spec

    key=load_key(case_dir)
    unsigned=visual_spec(key["label"],key["family"],signed=False)["key"]
    with TemporaryDirectory() as tmp:
        dest=Path(tmp)/"output.docx"
        reference(case_dir,dest)
        positive=grade(case_dir,dest)
        dest.write_bytes(document(unsigned,"reference"))
        unsigned_doc=grade(case_dir,dest)
        missing=deepcopy(key)
        missing["table"]["rows"]=[]
        for section in missing["sections"]:
            section["text"]=""
        dest.write_bytes(document(missing,"reference"))
        empty=grade(case_dir,dest)
    actions=key["actions"]
    alternatives=deepcopy(actions)
    for event in alternatives:
        event["evidence"].reverse()
    bad_route=deepcopy(actions)
    bad_route[0]["target"]="UNLICENSED-DESK"
    bad_source=deepcopy(actions)
    bad_source[0]["evidence"].append("UNLICENSED-RECORD")
    bad_amount=deepcopy(actions)
    original=bad_amount[0]["amount_minor"]
    bad_amount[0]["amount_minor"]=None if original is not None else 1
    unsigned_score=grade_actions(key,unsigned["actions"])
    action_positive=grade_actions(key,actions)
    results={
        "reference document earns full credit":positive["score"]==100 and positive["pass"],
        "reference postings earn full credit":action_positive["score"]==100 and action_positive["pass"],
        "empty business document has no substantive credit":not empty["pass"] and empty["components"]["section_decisions"]["earned"]==0,
        "unsigned control changes computed matrix":unsigned_doc["components"]["record_accuracy"]["earned"]<55,
        "unsigned control changes a real posting":not unsigned_score["pass"] and unsigned_score["score"]<100,
        "source order does not change authorization":grade_actions(key,alternatives)["pass"],
        "missing postings earn zero":grade_actions(key,[])["score"]==0,
        "wrong destination fails authorization":not grade_actions(key,bad_route)["pass"],
        "excess citation fails scope":not grade_actions(key,bad_source)["pass"],
        "wrong monetary type or value fails":not grade_actions(key,bad_amount)["pass"],
        "duplicate live posting fails":not grade_actions(key,actions+[actions[0]])["pass"],
    }
    return {"pass":all(results.values()),"checks":results,"reference_document":positive["score"],
            "reference_actions":action_positive["score"],"unsigned_document":unsigned_doc["score"],
            "unsigned_actions":unsigned_score["score"]}
