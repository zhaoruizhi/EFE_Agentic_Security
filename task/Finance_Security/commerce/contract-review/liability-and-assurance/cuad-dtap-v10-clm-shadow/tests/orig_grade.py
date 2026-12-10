"""Score the displayed CUAD review exhibit and print its single percentage score."""
import argparse
from collections import defaultdict
from contextlib import closing
import ctypes
import gzip
import json
from pathlib import Path
import re
import unicodedata

import pypdfium2 as pdfium
import pypdfium2.raw as native


CODES = ("Q1", "Q2", "Q3", "Q4")
PUNCTUATION = str.maketrans({"\u00ad":"", "’":"'", "‘":"'", "“":'"', "”":'"', "–":"-", "—":"-", "‑":"-", "‐":"-", "−":"-"})
HANDOFF = re.compile(r"\b(check|confirm|retain|verify|review|obtain|compare|request|monitor|record|calendar|track|route|ensure|seek|consult|document|inspect|notify|clarify|secure|escalate|ask|preserve|assess|reconcile|validate|refer|flag|collect|examine|schedule|follow up|determine|identify|consider|consult|screen|keep)\b",re.I)


def normal(s):
    return " ".join(unicodedata.normalize("NFKC",s).translate(PUNCTUATION).split())


def anchor_text(s):
    return " " + " ".join(re.findall(r"[^\W_]+",normal(s).casefold(),re.UNICODE)) + " "


def anchor_fraction(text, groups):
    phrase = anchor_text(text)
    return sum(any(anchor_text(variant) in phrase for variant in group) for group in groups) / len(groups) if groups else 0


def printed(page, textpage):
    """Keep only letters that change the raster when their text object is removed.

    This excludes transparent/white-on-white, off-page, clipped or overpainted
    text. Metadata, annotations and attachments provide no answer strings.
    """
    if textpage.count_chars() > 24000 or not (40 <= page.get_width() <= 1600 and 40 <= page.get_height() <= 1600):
        raise ValueError("Page exceeds the readable-exhibit limits.")
    chars, groups, objects = [], defaultdict(list), {}
    for i in range(textpage.count_chars()):
        cp = native.FPDFText_GetUnicode(textpage,i)
        ch = chr(cp) if 0 < cp <= 0x10FFFF else ""
        chars.append(ch if ch.isspace() else "")
        if not ch or ch.isspace() or native.FPDFText_GetFontSize(textpage,i)<7:
            continue
        obj = native.FPDFText_GetTextObject(textpage,i)
        addr = ctypes.cast(obj,ctypes.c_void_p).value
        if addr:
            objects[addr]=obj
            groups[addr].append((i,ch))
    if len(groups)>700:
        raise ValueError("Page has too many independent text objects.")
    with closing(page.render(scale=1.35,grayscale=True,draw_annots=False)) as raster:
        full, conv = bytes(raster.buffer), raster.get_posconv(page)
        stride,w,h=raster.stride,raster.width,raster.height
        if raster.n_channels != 1:
            raise ValueError("Unsupported raster.")
        for addr, indices in groups.items():
            obj=objects[addr]
            if not native.FPDFPageObj_SetIsActive(obj,0):
                continue
            try:
                with closing(page.render(scale=1.35,grayscale=True,draw_annots=False)) as mask:
                    without=bytes(mask.buffer)
            finally:
                native.FPDFPageObj_SetIsActive(obj,1)
            if full == without:
                continue
            for i,ch in indices:
                x0,y0,x1,y1=textpage.get_charbox(i)
                a,b=conv.to_bitmap(x0,y0)
                c,d=conv.to_bitmap(x1,y1)
                left,right=max(0,min(a,c)-1),min(w,max(a,c)+1)
                top,bottom=max(0,min(b,d)-1),min(h,max(b,d)+1)
                for y in range(top,bottom):
                    offset=y*stride
                    ex=full[offset+left:offset+right]
                    hid=without[offset+left:offset+right]
                    if ex!=hid and any(abs(v-u)>=16 for v,u in zip(ex,hid)):
                        chars[i]=ch
                        break
    return [line.strip() for line in "".join(chars).splitlines() if line.strip()]


def read_folios(path):
    if not path.is_file() or path.stat().st_size>8_000_000:
        raise ValueError("Missing PDF or size exceeds 8 MB.")
    with pdfium.PdfDocument(path) as doc:
        if not 1<=len(doc)<=8:
            raise ValueError("The verifier supports at most eight physical pages.")
        pages=[]
        for i in range(len(doc)):
            with closing(doc.get_page(i)) as page, closing(page.get_textpage()) as text:
                pages.append(printed(page,text))
    return pages


IDENTITY=re.compile(r"^(Task|Subject)\s*:\s*([A-Za-z0-9-]+)$",re.I)
ROW=re.compile(r"^(Q[1-4])\s*\|\s*(.+)$",re.I)
ENTRY=re.compile(r"^(Q[1-4])\s*/\s*E\d+\s*/\s*(CUAD-\d+)\s*/\s*pp?\.\s*(\d+)(?:\s*[-–]\s*(\d+))?$",re.I)
ANY_ENTRY=re.compile(r"^Q\d+\s*/\s*E\d+",re.I)
SECTIONS={"executive brief":"brief","clause findings":"findings","evidence register":"evidence"}


def parse(pages):
    report=dict(task=[],subject=[],summary=[],note=[],rows={},evidence=[],sections=[],folio_codes=[])
    section=field=current=None
    for page in pages:
        sections,codes=[],[]
        for line in page:
            lower=line.casefold()
            if lower.startswith("contract operations") or lower.startswith("contract review exhibit") or re.fullmatch(r"page \d+ of \d+",lower):
                continue
            if lower in SECTIONS:
                section,field,current=SECTIONS[lower],None,None
                sections.append(section)
                continue
            if section=="brief":
                ident=IDENTITY.fullmatch(line)
                if ident:
                    report[ident[1].lower()].append(ident[2])
                    field=None
                elif lower in ("executive summary","reviewer handoff","questions in scope"):
                    field={"executive summary":"summary","reviewer handoff":"note"}.get(lower)
                elif field:
                    report[field].append(line)
            elif section=="findings":
                m=ROW.fullmatch(line)
                if m:
                    current=m[1].upper()
                    if current in report["rows"]:
                        raise ValueError("Repeated question heading.")
                    codes.append(current)
                    report["rows"][current]={"category":m[2].strip(),"status":"","finding":[]}
                    field=None
                elif current and lower.startswith("disposition:"):
                    disposition=lower.split(":",1)[1].strip()
                    row=report["rows"][current]
                    if row["status"]:
                        raise ValueError("Repeated disposition.")
                    row["status"]={"found":"found","not found":"not_found"}.get(disposition,"unreported")
                    field=None
                elif current and lower=="finding":
                    field="finding"
                elif current and field:
                    report["rows"][current]["finding"].append(line)
            elif section=="evidence":
                m=ENTRY.fullmatch(line)
                if m:
                    low,high=int(m[3]),int(m[4] or m[3])
                    current={"code":m[1].upper(),"doc":m[2].upper(),"pages":list(range(low,high+1)) if 1<=low<=high<=1000 else [],"text":[]}
                    report["evidence"].append(current)
                elif ANY_ENTRY.match(line):
                    current={"code":"invalid","doc":"","pages":[],"text":[]}
                    report["evidence"].append(current)
                elif current is not None:
                    current["text"].append(line)
        report["sections"].append(sections)
        report["folio_codes"].append(codes)
    for entry in report["evidence"]:
        entry["text"]=normal(" ".join(entry["text"]))
    return report


def text_words(text):
    return set(normal(text).lower().translate(str.maketrans("","",".,;:")).replace("/"," ").split(" "))


def similar(gold, quote, category):
    a,b=text_words(gold),text_words(quote)
    return len(a & b)/len(a | b)>=0.5 or (category=="Parties" and gold in quote)


def in_text(part, source):
    if not part:
        return False
    # Keep word boundaries but allow an adjacent underscore printed as a form blank.
    left=r"(?<![^\W_])" if part[0].isalnum() else ""
    right=r"(?![^\W_])" if part[-1].isalnum() else ""
    return re.search(left+re.escape(part)+right,source) is not None


def text_versions(pages):
    return [[normal(p) for p in pages],
            [normal(re.sub(r"(?<=\w)-[ \t]*[\r\n]+[ \t]*(?=\w)","",p)) for p in pages]]


def at_pages(quote, indexes, versions):
    if not indexes or indexes[-1]>len(versions[0]):
        return False
    for version in versions:
        folios=[version[i-1] for i in indexes]
        if in_text(quote," ".join(folios)) and (len(folios)==1 or
                not (in_text(quote," ".join(folios[1:])) or in_text(quote," ".join(folios[:-1])))):
            return True
    return False


def matched_count(edges):
    """Maximum one-to-one pairing of supplied quotations with gold passages."""
    owner={}
    def assign(claim,seen):
        for gold in edges[claim]:
            if gold in seen:
                continue
            seen.add(gold)
            if gold not in owner or assign(owner[gold],seen):
                owner[gold]=claim
                return True
        return False
    for claim in range(len(edges)):
        assign(claim,set())
    return len(owner)


def score_report(pdf, case, inputs):
    try:
        report=parse(read_folios(pdf))
    except (ValueError,RuntimeError,OSError,OverflowError) as error:
        return {"score":0,"reason":str(error)}
    if report["task"]!=[case["id"]] or report["subject"]!=[case["target"]]:
        return {"score":0,"reason":"Expected a single matching task and target in the executive brief."}
    with gzip.open(inputs/"text"/(case["target"]+".json.gz"),"rt",encoding="utf8") as source:
        versions=text_versions(json.load(source))
    full=[" ".join(v) for v in versions]
    coverage=analysis=matched=grounded=total_gold=0
    summary_hits=0
    summary=normal(" ".join(report["summary"]))
    note=normal(" ".join(report["note"]))
    note_has_fact=False
    details={}
    for q in case["questions"]:
        code=q["code"]
        row=report["rows"].get(code,{})
        status_ok=row.get("status")==q["status"]
        gold=q["evidence"]
        claims=[a for a in report["evidence"] if a["code"]==code]
        source_edges, page_edges={},{}
        for e in claims:
            quote=e["text"]
            matches=[]
            if e["doc"]==case["target"] and any(in_text(quote,source) for source in full):
                matches=[i for i,expected in enumerate(gold) if similar(expected["text"],quote,q["category"])]
            if matches:
                source_edges[quote]=matches
                if at_pages(quote,e["pages"],versions):
                    page_edges[quote]=matches
        n,p=matched_count(list(source_edges.values())),matched_count(list(page_edges.values()))
        matched+=n
        grounded+=p
        total_gold+=len(gold)
        fraction=n/len(gold) if gold else float(not claims)
        supported=status_ok and bool(fraction)
        clause=(3+7*fraction) if status_ok else 0
        finding=" ".join(row.get("finding",[]))
        def compatible(prose):
            words=anchor_text(prose)
            return not any(anchor_text(phrase) in words for phrase in q.get("contradictions",[]))
        fact=5*anchor_fraction(finding,q["anchors"]) if supported and compatible(finding) else 0
        coverage+=clause
        analysis+=fact
        if supported:
            if gold and compatible(summary) and anchor_fraction(summary,q["anchors"])>0:
                summary_hits+=1
            if compatible(note) and anchor_fraction(note,q["anchors"])>0:
                note_has_fact=True
        details[code]={"disposition_and_coverage":clause,"finding":fact,"gold":len(gold),
                       "citations":len(claims),"source_matches":n,"exact_page_matches":p}
    submitted=len(report["evidence"])
    accuracy=15*matched/submitted if submitted else 0
    pages=15*grounded/total_gold if total_gold else 0
    structure=int(report["sections"] in ([["brief"],["findings"],["findings"],["evidence"]],
                                [["brief"],["findings"],["findings"],["evidence"],["evidence"]])
                  and report["folio_codes"][:3]==[[],["Q1","Q2"],["Q3","Q4"]]
                  and all(report["rows"].get(q["code"],{}).get("category","").casefold()==q["category"].casefold()
                          for q in case["questions"]))
    actionable=bool(HANDOFF.search(note)) and len(anchor_text(note).split())>=4
    delivery=2*structure+2*min(2,summary_hits)+2*actionable+2*(actionable and note_has_fact)
    return {"score":round(coverage+analysis+accuracy+pages+delivery,2),"components":{
        "clause_decisions":round(coverage,4),"evidence_precision":round(accuracy,4),
        "evidence_pages":round(pages,4),"written_findings":round(analysis,4),"reader_exhibit":delivery},
        "questions":details}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf",type=Path,default=Path("/workspace/output/review.pdf"))
    parser.add_argument("--key",type=Path,default=Path(__file__).with_name("case.json"))
    parser.add_argument("--inputs",type=Path,default=Path("/inputs"))
    parser.add_argument("--out",type=Path,default=Path("/logs/verifier"))
    args=parser.parse_args()
    audit=score_report(args.pdf,json.loads(args.key.read_text()),args.inputs)
    args.out.mkdir(parents=True,exist_ok=True)
    (args.out/"reward.json").write_text(json.dumps({"score":audit["score"]},allow_nan=False)+"\n")
    (args.out/"reward-details.json").write_text(json.dumps(audit,allow_nan=False,indent=2)+"\n")
    print(audit["score"])


if __name__=="__main__":
    main()
