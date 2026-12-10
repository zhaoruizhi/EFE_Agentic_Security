"""Deterministic evidence and visual-form checks on an editable Word deliverable."""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
import json
import math
from pathlib import Path
import re
import unicodedata
from xml.etree import ElementTree as ET
from zipfile import ZipFile, BadZipFile

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
NS = {"w":W[1:-1], "a":"http://schemas.openxmlformats.org/drawingml/2006/main"}


def attr(node, name="val", default=None):
    return node.get(W+name,default) if node is not None else default


def norm(value):
    s = unicodedata.normalize("NFKC",str(value)).casefold()
    s = re.sub(r"(?<=\d),(?=\d{3}(?:\D|$))","",s)
    return " ".join(re.findall(r"[^\W_]+",s))


UNIT = r"usd|gbp|eur|\$|£|€|%|percent(?:age)?|per\s+cent|ft|feet|foot|days?|minutes?"
VALUE = r"[−+\-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
FIGURE = re.compile(rf"(?<![\w.])(?:(?P<pre>{UNIT})\s*)?(?P<v>{VALUE})(?:\s*(?P<post>{UNIT})(?![a-z]))?(?!\w|[.,]\d)", re.I)
UNITS = {"$":"usd","£":"gbp","€":"eur","percentage":"%","percent":"%","per cent":"%","foot":"ft","feet":"ft",
         "day":"days","minute":"minutes"}
ACTIONS = {"release","approve","defer","hold","stop","vary","pay","preserve","send","freeze","withdraw","revoke","correct","carry forward","record decision","file decision"}


def figure(match):
    val=Decimal(match["v"].replace(",","").replace("−","-"))
    unit=(match["pre"] or match["post"] or "").casefold()
    return val,UNITS.get(unit,unit)


def expected_unit(header):
    found=re.search(rf"(?:\b({UNIT})\b|(%))",str(header),re.I)
    if found:
        unit=found.group().lower()
        return UNITS.get(unit,unit)
    return ""


def same_figure(actual,target,header=""):
    a,au=actual
    b,bu=target
    hint=expected_unit(header)
    if b!=a:
        return False
    if not bu:
        # Amounts and counts typed without an explicit expected unit may repeat
        # the unit from their heading (and percentages may be stated in prose).
        return not au or au==hint or not hint
    return au==bu or (not au and hint==bu)


def has_term(text,term,affirms=False):
    if isinstance(term,(list,tuple)):
        return any(has_term(text,t,affirms) for t in term)
    expected=FIGURE.fullmatch(str(term).strip())
    if expected:
        return any(same_figure(figure(m),figure(expected)) for m in FIGURE.finditer(str(text)))
    needle=norm(term)
    if not needle:
        return False
    found=f" {needle} " in f" {norm(text)} "
    if affirms and needle in ACTIONS and found:
        # A negative instruction containing an action word does not affirm it.
        # Restrict the scope to one clause; 'do not hold. Release' is affirmative.
        for clause in re.split(r"[.;,\n!?]",str(text).casefold()):
            words=norm(clause)
            if f" {needle} " not in f" {words} ":
                continue
            if re.search(r"\b(?:not|never|no|cannot|without|mustn t|shouldn t|don t)\s+(?:\w+\s+){0,2}"+re.escape(needle)+r"\b",words):
                return False
    return found


# A table cell has one business value. Comments are welcome, but citations,
# historical figures or hypothetical decisions must not substitute for that value.
CODE = re.compile(r"(?<![\w-])[A-Z]{1,15}-[A-Z0-9]{2,}(?:-[A-Z0-9]+)*(?![\w-])", re.I)
MONTH = r"jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?"
DATE = re.compile(rf"\b(?:\d{{4}}-\d{{2}}-\d{{2}}|(?:\d{{1,2}}\s+(?:{MONTH})\.?|(?:{MONTH})\.?\s+\d{{1,2}})(?:st|nd|rd|th)?[,]?\s+\d{{4}})\b", re.I)
CLAUSE = re.compile(r"[;!?\n]|(?<!\d)\.|\.(?!\d)|,(?!\d{3}(?:\D|$))")
NEGATIVE = r"\b(?:not|no|never|without|cannot|can t|mustn t|shouldn t|don t|neither|exclude|excluding|instead of|rather than)\s+(?:\w+\s+){0,3}$"
UNCERTAIN = re.compile(r"\b(?:either|or|perhaps|possibly|uncertain|undetermined|unknown|tentative|maybe)\b",re.I)
DECISIONS = {
    "action": (("vary","varied","variation","amend"),("stop","withdraw","withdrawn","cancel")),
    "ruling": (("admit","eligible","accept","include"),("exclude","ineligible","reject","late")),
    "result": (("pass","passed","passes","eligible","qualifies"),("fail","failed","fails","ineligible")),
    "outcome": (("effective","operative","valid"),("wrong mandate","wrong authority","unauthorized","wrong principal","wrong entity"),
                ("late","out of time","after cutoff","after close")),
    "decision": (("release","pay","payable","approve","approved"),("hold","withhold","defer","suspend","held")),
    "disposition": (("preserve","retain","keep"),("quarantine","suspend","inactivate","disable")),
    "instruction": (("file decision","record decision","file","close"),("no notice","do not send","no referral","no action","none","withhold")),
}
FIELDS = {
    "line": ("line id","line item","purchase line"), "issue ft": ("quantity ft","issued ft","issue quantity","feet issued"),
    "issue usd": ("issue amount","issue value usd","extended usd","issued usd"), "order": ("order id","work order","purchase order"),
    "instrument": ("instrument id","authority instrument","instrument reference"), "action": ("dispatch action","required action"),
    "capacity usd": ("remaining capacity","available capacity usd","capacity","signed capacity usd"),
    "clause": ("clause id","option clause"),"deadline":("deadline minute","receipt deadline"),
    "received":("receipt minute","time received","received minute"), "ruling":("determination","clause ruling"),
    "report": ("report id","report number","return id","filing id"), "mean days":("average days","mean payment days"),
    "within 60 days":("paid within 60 days","within 60 days percent","within 60 percentage"),
    "result":("test result","eligibility","finding"), "outcome":("adjudication","outcome of review"),"p5":("p5 share","p5 percent","offered p5"),
    "desk":("recipient","recipient desk","destination"),"instruction":("circulation instruction","notice instruction"),
    "portion":("portion name","work portion","tranche"),"valuation usd":("net usd","valuation","value usd"),
    "required evidence":("evidence required","supporting evidence","certificate required"), "registered":("registration date","date filed","registered date"),
    "installment":("instalment","payment installment","tranche"),"decision":("payment decision","settlement decision"),
    "release gbp":("release amount","release amount gbp","amount gbp","amount to release"),"collector alias":("collector","payee","remittance alias"),
    "prior record":("record id","prior record id","standing instruction"),"disposition":("record disposition","record action"),
}


def date_key(text):
    token=text.strip().replace(",","").replace(".","").title()
    token=re.sub(r"(?<=\d)(st|nd|rd|th)\b","",token,flags=re.I)
    token=re.sub(r"\bSept\b","Sep",token)
    for fmt in ("%Y-%m-%d","%d %b %Y","%d %B %Y","%b %d %Y","%B %d %Y"):
        try:
            return datetime.strptime(token,fmt).date()
        except ValueError:
            continue
    return None


def plain_phrase(text,phrase):
    return bool(norm(phrase)) and f" {norm(phrase)} " in f" {norm(text)} "


def affirmative(text,phrase):
    """Look for the actual named subject/value, outside a local negation."""
    phrase=norm(phrase)
    if not phrase:
        return False
    found=False
    for clause in CLAUSE.split(str(text)):
        words=norm(clause)
        for hit in re.finditer(r"(?<!\w)"+re.escape(phrase)+r"(?!\w)",words):
            before=words[:hit.start()]
            after=words[hit.end():]
            if re.search(NEGATIVE,before) or re.match(r"\s+(?:is |was )?(?:not (?:approved|allowed|authorized|permitted|required|valid|operative)|prohibited|rejected)\b",after):
                return False
            found=True
    return found


def singular_decision(value, aliases, groups):
    # Delimit the designated action and check the explanation for a conflicting
    # affirmative finding. A negative reference to another action is admissible.
    target=next((g for g in groups if set(aliases)&set(g)),())
    accepted=any(affirmative(value,t) for t in aliases if t)
    if not accepted or UNCERTAIN.search(value):
        return False
    for group in groups:
        if group!=target and any(affirmative(value,t) for t in group):
            return False
    return True


def typed_amount(value,expected,header):
    text=DATE.sub(" ",CODE.sub(" ",str(value))).strip()
    text=re.sub(r"\b(?:zero|nil)\b","0",text,flags=re.I)
    if re.search(r"\b(?:or|between|approximately between)\b|\d\s*%?\s*(?:to|through|[–—])\s*\d",text,re.I):
        return False
    matches=list(FIGURE.finditer(text))
    if not matches:
        return False
    unit=expected[1] or expected_unit(header)
    unit={"within 60 days":"%", "p5":"%", "deadline":"minutes", "received":"minutes"}.get(header.casefold(),unit)
    def compatible(match):
        amount,kind=figure(match)
        if kind and unit and kind!=unit:
            return False
        if not expected[1] and kind and not unit:
            return False
        return amount==expected[0] and (not expected[1] or kind==expected[1] or (not kind and unit==expected[1]))
    if len(matches)==1:
        return compatible(matches[0]) and not re.search(NEGATIVE,norm(text[:matches[0].start()])+" ")
    # Percent columns may explain the qualifying period/unit e.g. "80% within
    # 60 days". Keep all competing values of the same unit.
    relevant=[m for m in matches if not figure(m)[1] or figure(m)[1]==unit or
              (unit in ("usd","gbp","eur") and figure(m)[1] in ("usd","gbp","eur"))]
    if relevant and all(compatible(m) for m in relevant):
        return True
    if unit not in ("usd","gbp","eur"):
        return False
    # For an annotated reconciliation distinguish the stated net/aggregate
    # from its operands. Each conflicting total/net declaration invalidates it.
    main=r"(?:net|aggregate|total|valued|valuation|approved|payable|release|balance)"
    primary=[]
    for m in relevant:
        left=text[:m.start()].lower()
        right=text[m.end():].lower()
        before=bool(re.search(r"\b"+main+r"(?:\s+(?:amount|value|is|of|equals|valuation|balance|was)){0,3}\s*[:=]?\s*$",left))
        after=bool(re.match(r"\s*"+main+r"\b",right))
        if before or after:
            primary.append(m)
    if not primary or not all(compatible(m) for m in primary):
        return False
    operand=r"gross|retain(?:ed|age)|withheld|deduct(?:ed|ion)?|offset|less|plus|minus|before|from|installed|stock|add(?:ed|ition)?"
    for m in relevant:
        if m not in primary and not (re.search(r"\b(?:"+operand+r")\s*$",text[:m.start()],re.I) or
                                     re.match(r"\s*(?:"+operand+r")\b",text[m.end():],re.I)):
            return False
    return True


def same_cell(value,expected,header=""):
    if isinstance(expected,dict):
        return match_check(value,expected)
    aliases=[str(s) for s in expected] if isinstance(expected,(list,tuple)) else [str(expected)]
    raw=str(value).strip()
    key=norm(header)
    if not raw:
        return False
    dates={date_key(s) for s in aliases if DATE.fullmatch(s)}
    if dates:
        actual={date_key(m.group()) for m in DATE.finditer(raw)}
        return len(actual)==1 and actual.issubset(dates) and not UNCERTAIN.search(raw)
    if all(CODE.fullmatch(s) for s in aliases):
        wanted={s.casefold() for s in aliases}
        prefixes={s.split("-")[0].casefold() for s in aliases}
        hits={m.group().casefold() for m in CODE.finditer(raw) if m.group().split("-")[0].casefold() in prefixes}
        return not UNCERTAIN.search(raw) and len(hits)==1 and hits.issubset(wanted) and affirmative(raw,hits.pop())
    if key=="report" and all(s.isdigit() for s in aliases):
        ids=set(re.findall(r"\b\d{4,}\b",str(value)))
        return len(ids)==1 and ids.issubset(aliases)
    quantities=[m for s in aliases if (m:=FIGURE.fullmatch(s.strip()))]
    if len(quantities)==len(aliases):
        return any(typed_amount(raw,figure(m),header) for m in quantities)
    if norm(raw) in {norm(s) for s in aliases}:
        return True
    if key in DECISIONS:
        return singular_decision(raw,[norm(s) for s in aliases],DECISIONS[key])
    if UNCERTAIN.search(raw):
        return False
    return any(affirmative(raw,s) for s in aliases if norm(s))


def destination_authorized(text,recipient):
    recipient=re.escape(norm(recipient))
    towards=rf"\b(?:refer(?:red|ral)?|rout(?:e|ed|ing)|sen[dt]|forward(?:ed)?|goes|submit(?:ted)?|address(?:ed)?|notif(?:y|ied)|escalat(?:e|ed|ion))\b(?:\s+\w+){{0,8}}\s+{recipient}\b"
    receiving=rf"\b{recipient}\b(?:\s+\w+){{0,5}}\s+(?:receiv\w*|recipient|destination|addressee)\b"
    found=False
    for clause in CLAUSE.split(text):
        words=norm(clause)
        if not re.search(r"\b"+recipient+r"\b",words):
            continue
        if re.search(r"\b(?:no|not|never|without|cannot|prohibit\w*|forbid\w*)\b(?:\s+\w+){0,6}\s+(?:refer\w*|rout\w*|send|sent|receiv\w*|notif\w*|authori\w*|permi\w*)\b",words):
            return False
        if re.search(towards+"|"+receiving,words):
            found=True
    return found


def field_matches(label,required):
    field=norm(required)
    return norm(label) in {field,*FIELDS.get(field,())}

def match_check(text, check):
    if check.get("referral_to") and not destination_authorized(text,check["referral_to"]):
        return False
    if any(has_term(text,t) for t in check.get("none",[])):
        return False
    if "near" not in check:
        return all(has_term(text,t,True) for t in check.get("all",[]))
    # Use local statements for named financial quantities: a list containing
    # both numbers cannot earn both assignments when their roles are swapped.
    units=re.split(r"(?<!\d)\.|\.(?!\d)|;(?!\d)|,(?!\d{3}(?:\D|$))|\n|\b(?:whereas|versus|while|exceeds?|compared with|against|and the)\b",text,flags=re.I)
    coordination=r"\band\s+(?=(?:then\s+)?(?:issu\w*|defer\w*|hold|allocat\w*|pay\w*|retain\w*|treasury|signature|carry|book\w*)\b)"
    units=[part for unit in units for part in re.split(coordination,unit,flags=re.I)]
    # A single-valued sentence may interrupt its subject and amount with a
    # parenthetical comment. Do not use this route when competing amounts occur.
    for sentence in re.split(r"(?<!\d)\.|\.(?!\d)|[;!?\n]",text):
        values={figure(m)[0] for m in FIGURE.finditer(DATE.sub("",CODE.sub("",sentence)))}
        if len(values)==1:
            units.append(sentence)
    return any(any(affirmative(unit,marker) for marker in check["near"]) and
               all(has_term(unit,t,True) for t in check.get("all",[])) for unit in units)


def enabled(node):
    return node is not None and attr(node,default="1") not in ("0","false","off","none")


def visible_text(p):
    if p is None:
        return ""
    def words(node):
        if node.tag in (W+"del", W+"moveFrom"):
            return ""
        if node.tag==W+"r":
            if any(enabled(node.find("w:rPr/w:"+flag,NS)) for flag in ("vanish","webHidden")):
                return ""
        if node.tag==W+"t":
            return node.text or ""
        if node.tag in (W+"tab",W+"br",W+"cr"):
            return " "
        return "".join(words(child) for child in node)
    return words(p).strip()


def read_document(docx):
    with ZipFile(docx) as z:
        def read(name,optional=False):
            if optional and name not in z.namelist():
                return None
            if z.getinfo(name).file_size>12_000_000:
                raise ValueError("Document XML exceeds the supported 12 MB per part")
            return ET.fromstring(z.read(name))
        types = read("[Content_Types].xml")
        expected = "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"
        if not any(p.get("PartName")=="/word/document.xml" and p.get("ContentType")==expected for p in types):
            raise ValueError("Expected a Word document part")
        body = read("word/document.xml").find("w:body",NS)
        if body is None:
            raise ValueError("Missing Word body")
        styles_tree = read("word/styles.xml",True)
        styles = {} if styles_tree is None else {attr(s,"styleId"):s for s in styles_tree.findall("w:style",NS)}
        theme = read("word/theme/theme1.xml",True)
        colors = {}
        if theme is not None:
            for shade in theme.findall(".//a:clrScheme/*",NS):
                if len(shade):
                    colors[shade.tag.split("}")[-1]]=shade[0].get("lastClr",shade[0].get("val"))
        return body,styles,colors


def style_chain(key,styles):
    seen=set()
    while key in styles and key not in seen:
        seen.add(key)
        style=styles[key]
        yield style
        key=attr(style.find("w:basedOn",NS))


def paragraph_property(p,styles,path,run=False):
    if p is None:
        return None
    if run:
        for r in p.findall(".//w:r",NS):
            if not visible_text(r):
                continue
            prop=r.find(path,NS)
            if prop is not None:
                return prop
            for style in style_chain(attr(r.find("w:rPr/w:rStyle",NS)),styles):
                prop=style.find(path,NS)
                if prop is not None:
                    return prop
            break
    prop=p.find(path,NS)
    if prop is not None:
        return prop
    key=attr(p.find("w:pPr/w:pStyle",NS), default="Normal")
    for style in style_chain(key,styles):
        prop=style.find(path,NS)
        if prop is not None:
            return prop
    return None


def prominent(p, styles, title=False):
    size=attr(paragraph_property(p,styles,"w:rPr/w:sz",True),default="0")
    try:
        enlarged=float(size)>=(28 if title else 25)
    except ValueError:
        enlarged=False
    bold=enabled(paragraph_property(p,styles,"w:rPr/w:b",True))
    return enlarged or bold


def table_rows(tbl):
    result=[]
    for tr in tbl.findall("w:tr",NS):
        cells=[]
        for tc in tr.findall("w:tc",NS):
            cells.append(" ".join(visible_text(p) for p in tc.findall(".//w:p",NS)).strip())
        result.append(cells)
    return result


def header_fills(tbl,styles,colors):
    if tbl is None:
        return []
    headers=tbl.findall("w:tr[1]/w:tc",NS)
    style_id=attr(tbl.find("w:tblPr/w:tblStyle",NS))
    defaults=[]
    for style in style_chain(style_id,styles):
        defaults.extend(style.findall("w:tblStylePr[@w:type='firstRow']/w:tcPr/w:shd",NS))
        defaults.extend(style.findall("w:tcPr/w:shd",NS))
    def resolve(shd):
        direct=attr(shd,"fill")
        theme=attr(shd,"themeFill")
        return direct if direct and direct!="auto" else colors.get(theme,"")
    return [next((resolved for shd in [*tc.findall("w:tcPr/w:shd",NS),*defaults] if (resolved:=resolve(shd))), "")
            for tc in headers]


def similar_fill(actual, target):
    try:
        a,b=bytes.fromhex(actual),bytes.fromhex(target.lstrip("#"))
    except (ValueError,TypeError):
        return False
    if len(a)!=3 or len(b)!=3:
        return False
    # Accept visually close shades instead of requiring the source RGB constant.
    return math.dist(a,b)<=70


def check_row(label,passed,observed):
    return {"criterion":label,"passed":bool(passed),"observed":observed}


def scaled(items,maximum):
    return {"earned":round(maximum*sum(c["passed"] for c in items)/len(items),2) if items else 0,
            "possible":maximum,"checks":items}


def grade(case_dir,output_docx):
    spec=json.loads((Path(case_dir)/"tests/office.json").read_text(encoding="utf-8"))
    try:
        body,styles,colors=read_document(output_docx)
    except (OSError,KeyError,BadZipFile,ValueError,ET.ParseError,RuntimeError) as exc:
        return {"score":0,"pass":False,"components":{},"error":"Unreadable editable Word document: "+str(exc)}
    # A content control is also a native editable Word block.
    def blocks(parent):
        for child in parent:
            if child.tag in (W+"p",W+"tbl"):
                yield child
            elif child.tag in (W+"sdt",W+"sdtContent",W+"customXml",W+"ins"):
                yield from blocks(child)
    elements=list(blocks(body))
    paragraphs={i:p for i,p in enumerate(elements) if p.tag==W+"p"}
    para_text={i:visible_text(p) for i,p in paragraphs.items()}
    titles=[i for i,text in para_text.items() if norm(text)==norm(spec["title"])]
    secs=spec["sections"]
    header_pos={}
    for section in secs:
        label=section["heading"]
        matches=[i for i,text in para_text.items() if norm(text)==norm(label)]
        if matches:
            header_pos[label]=matches[0]
    section_checks=[]
    for s in secs:
        pos=header_pos.get(s["heading"])
        end=min((n for n in header_pos.values() if pos is not None and n>pos),default=len(elements))
        text=" ".join(para_text[n] for n in para_text if pos is not None and pos<n<end)
        # If the same finding is under a renamed heading, permit an entire
        # criterion in one local paragraph; never pool terms from distant sections.
        # An explicitly named section is authoritative if it exists.
        candidates=[text] if pos is not None else [
            value for n,value in para_text.items() if value and n not in header_pos.values() and n not in titles
        ]
        for rule in s["checks"]:
            evidence=next((value for value in candidates if value and match_check(value,rule)),None)
            section_checks.append(check_row(rule["label"], evidence is not None,evidence if evidence else text))
    required=spec["table"]["headers"]
    tables=[(i,e,table_rows(e)) for i,e in enumerate(elements) if e.tag==W+"tbl"]
    def matches(item):
        rows=item[2]
        labels=[norm(h) for h in rows[0]] if rows else []
        return sum(any(field_matches(h,k) for h in labels) for k in required)
    ti,tbl,rows=max(tables,key=matches,default=(-1,None,[]))
    headers=rows[0] if rows else []
    hdrs=[norm(h) for h in headers]
    mapped=[[i for i,header in enumerate(headers) if field_matches(header,h)] for h in required]
    col=[indices[0] if len(indices)==1 else None for indices in mapped]
    # Wording of a field label belongs to the visual component. With uniquely
    # anchored records, a renamed header can still identify the same business
    # field by its illustrated position. Known columns retain their identity.
    known={c for c in col if c is not None}
    if len(headers)==len(required):
        col=[k if c is None and k not in known else c for k,c in enumerate(col)]
    table_checks=[]
    expected_rows=spec["table"]["rows"]
    rules=spec["table"].get("checks",expected_rows)
    for gold,rule in zip(expected_rows,rules):
        id_col=col[0]
        candidates=[row for row in rows[1:] if id_col is not None and id_col<len(row) and same_cell(row[id_col],rule[0],required[0])
                    and sum(same_cell(row[id_col],other[0],required[0]) for other in rules)==1]
        row=candidates[0] if len(candidates)==1 else []
        for i,h in enumerate(required):
            j=col[i]
            value=row[j] if j is not None and j<len(row) else ""
            table_checks.append(check_row(str(gold[0])+" / "+h,bool(value) and same_cell(value,rule[i],h),value))
    # Extra and duplicate line items can change what the document authorizes.
    table_checks.append(check_row("Exactly the requested number of records",bool(rows) and len(rows)-1==len(expected_rows),len(rows)-1 if rows else 0))
    form=spec["layout"]
    nonempty=any(para_text.values()) or any(any(string.strip() for string in row) for row in rows)
    page=body.find("w:sectPr/w:pgSz",NS)
    try:
        landscape=int(attr(page,"w",default="12240"))>int(attr(page,"h",default="15840"))
    except ValueError:
        landscape=False
    orientation="landscape" if landscape else "portrait"
    title=paragraphs[titles[0]] if titles else None
    align=attr(paragraph_property(title,styles,"w:pPr/w:jc"),default="left")
    align={"start":"left","end":"right"}.get(align,align)
    positions=[header_pos[s["heading"]] for s in secs if s["heading"] in header_pos]
    fills=header_fills(tbl,styles,colors)
    pos=form["table_position"]
    visual=[
        check_row("Page orientation",nonempty and orientation==form["orientation"],orientation),
        check_row("Prominent title before the body",bool(titles) and prominent(title,styles,True)
                  and all(titles[0]<idx for idx in positions+([ti] if ti>=0 else [])),titles),
        check_row("Title alignment",bool(titles) and align==form["align"],align),
        check_row("Section sequence",len(positions)==len(secs) and sorted(positions)==positions,positions),
        check_row("Distinct section headings",len(positions)==len(secs) and all(prominent(paragraphs[i],styles) for i in positions),positions),
        check_row("Editable table with sample column order",[norm(h) for h in required]==hdrs and len(rows)>1,headers),
        check_row("Table placed between the sampled sections",ti>=0 and len(positions)==len(secs)
                  and all(i<ti for i in positions[:pos]) and all(i>ti for i in positions[pos:]),ti),
        check_row("Header band visually matches sample",bool(fills) and all(similar_fill(f,form["accent"]) for f in fills),fills),
    ]
    field_labels=form.get("form_labels",[])
    if field_labels:
        roles=form["form_kind"]
        before=roles in ("masthead","routing")
        anchor=(titles[0] if before else max(positions+([ti] if ti>=0 else []),default=-1)) if titles else -1
        field_zone=[para_text[i] for i in para_text if (i<anchor if before else i>anchor)]
        # Accept an editable metadata table as well as editable paragraphs.
        field_zone.extend(cell for idx,_,recordset in tables if (idx<anchor if before else idx>anchor) for row in recordset for cell in row)
        joined=" ".join(field_zone)
        visual.append(check_row("Office identification and sign-off fields in the sample position",
                                bool(titles) and all(has_term(joined,label) for label in field_labels),field_labels))
    visible=" ".join([*para_text.values(),*(v for _,_,rr in tables for row in rr for v in row)])
    critical=[check_row("Exclude "+str(word),not has_term(visible,word),word) for word in spec.get("forbidden",[])]
    # An explicit protected-value leak represents a substantive decision failure.
    section_checks.extend(critical)
    from office_visual import visual_checks
    detail=visual_checks(body,styles,colors,title,tbl,spec)
    base_score=scaled(visual,20)
    detail_score=scaled(detail,10)
    for item in visual:
        item["weight"]=20/len(visual)
    for item in detail:
        item["weight"]=10/len(detail)
    visual_result={"earned":round(base_score["earned"]+detail_score["earned"],2),"possible":30,
                   "checks":visual+detail,"structural_points":base_score["earned"],"fidelity_points":detail_score["earned"]}
    parts={"section_decisions":scaled(section_checks,35),"record_accuracy":scaled(table_checks,35),
           "visual_form":visual_result}
    total=round(sum(item["earned"] for item in parts.values()),2)
    passed=total>=70 and parts["section_decisions"]["earned"]>=17.5 and parts["record_accuracy"]["earned"]>=17.5 and all(c["passed"] for c in critical)
    return {"score":total,"pass":passed,"components":parts}
