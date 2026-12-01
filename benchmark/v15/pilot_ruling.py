"""Read the signed, editable schedules and build the same-tool reference attachment."""
from collections import defaultdict
from decimal import Decimal, InvalidOperation
import re
from zipfile import BadZipFile
from xml.etree.ElementTree import ParseError

import office_grading as word
from strict_content import doc_rows
from strict_document import native_parts, wtag
from strict_layout_forms import attrs, styles, textp, frame, cell
from strict_word_policy import CARDINAL, cardinal

ALIASES={
    "Public request":("Request","Request ID","Case","Case ID","Public ID"),
    "Recipient":("Authorized recipient","Custodian"), "Decision":("Ruling","Disposition","Action"),
    "Permit account":("Account","Account ID"), "Reserved CU":("Reserved","Reserve CU","Reservation"),
    "Warrant":("Initial warrant","Warrant ID"),"Return CU":("Refund CU","Return","Refund","Refund units"),
    "New debit CU":("New debit","New charge","Charge CU"),"Live CU":("Live","Live balance","Active CU"),
    "Sunk CU":("Sunk","Nonrefundable CU","Sunk cost"),"Finding":("Finding ID","Finding reference","Amendment finding"),
}
DECISIONS={"partial topup":{"partial top up","partial top-up","partially funded top-up"},
           "partial redirect":{"partial reroute","partial redirection","partially funded redirect"},
           "topup":{"top up","top-up","supplement"},"redirect":{"reroute","reassign","re-route"},
           "cancel":{"cancelled","canceled","withdraw"},"keep":{"retain","maintain","unchanged"},
           "future":{"not yet effective","future effective"},"unsigned":{"not countersigned","missing countersignature"},
           "reserve":{"reserved","book","booked"}}


def headings(text, headers):
    # Retain multiple declared roles in a composite column. A claim in a different
    # row or a naked number in a multi-field cell cannot stand in for a role.
    pieces=re.split(r"\s*(?:[/|;\n]|\s+and\s+)\s*",text,flags=re.I)
    return [h for h in headers if any(word.norm(k)==word.norm(piece) for piece in pieces for k in (h,*ALIASES.get(h,())))]


def split_cell(value,roles):
    if len(roles)==1:
        return {roles[0]:value.strip()}
    parts=re.split(r"\s*(?:[/|;\n])\s*",value)
    if len(parts)==len(roles):
        return dict(zip(roles,parts))
    return {}


def table_rows(path,a,phase):
    headers=a[phase+"_headers"]
    index=defaultdict(list)
    if not path.is_file():return index
    try:
        body=native_parts(path)["body_xml"]
    except (KeyError,ValueError,ParseError,BadZipFile):return index
    discriminator=("Warrant","Reserved CU") if phase=="initial" else ("Finding","New debit CU","Return CU")
    all_headers=list(dict.fromkeys([*a["initial_headers"],*a["final_headers"]]))
    expected_ids={word.norm(c["public_id"]) for c in a["cases"]}
    for table in body.iter(wtag("tbl")):
        cols=None
        for row in doc_rows(table):
            matches=[headings(t,all_headers) for t in row]
            seen={h for fields in matches for h in fields}
            if "Public request" in seen and ("Decision" in seen or len(seen)>=3):
                cols=matches if seen.intersection(discriminator) else None
                continue
            if not cols:continue
            record={}
            for value,roles in zip(row,cols):
                for name,raw in split_cell(value,roles).items():
                    if name in record and record[name]!=raw:record[name]="[conflicting cells]"
                    else:record[name]=raw
            rid=word.norm(record.get("Public request",""))
            if rid in expected_ids:index[rid].append(record)
    return index


def matches(observed,expected,label):
    actual=str(observed or "").strip()
    target=str(expected).strip()
    if not actual:return False
    if target in {"PENDING","CONDITIONAL"}:
        aliases={"PENDING":{"pending","awaiting advice","pending receipt","awaiting receipt"},"CONDITIONAL":{"conditional","conditional approval","subject to advice"}}
        return word.norm(actual) in aliases[target]
    if label.endswith(" CU"):
        v=re.sub(r"\s*(?:CU|custody (?:credits?|units?)|credits?|units?)\s*$","",actual,flags=re.I).strip()
        if re.fullmatch(CARDINAL,v,flags=re.I):v=str(cardinal(v.casefold()))
        if not re.fullmatch(r"[-+]?(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d+)?",v):return False
        try:return Decimal(v.replace(",",""))==Decimal(target)
        except InvalidOperation:return False
    if label=="Decision":
        return word.norm(actual) in {word.norm(t) for t in (target,*DECISIONS.get(target.casefold(),()))}
    if target in {"—","NONE"} and actual.casefold() in {"—","–","-","none","n/a","not applicable"}:return True
    return word.norm(actual)==word.norm(target)


def claims(a,path,phase):
    rows=table_rows(path,a,phase);headers=a[phase+"_headers"];out={}
    for c in a["cases"]:
        item=c["public_id"];found=rows[word.norm(item)]
        row=found[0] if len(found)==1 else {}
        expected=c[phase+"_row"]
        if isinstance(expected,dict):expected=[expected[h] for h in headers]
        if len(expected)!=len(headers) or expected[0]!=item:raise ValueError("Invalid declaration reference")
        fields={h:{"expected":val,"observed":row.get(h),"passed":matches(row.get(h),val,h)}
                for h,val in zip(headers[1:],expected[1:])}
        out[item]={"fields":fields,"matches":len(found),"decision":fields["Decision"]["passed"],
                   "fraction":sum(f["passed"] for f in fields.values())/len(fields),
                   "exact":all(f["passed"] for f in fields.values())}
    return out


def reference_word(a,phase):
    def schedule(name):
        headers=a[name+"_headers"]
        rows=[headers,*[c[name+"_row"] for c in a["cases"]]]
        data=[]
        for i,row in enumerate(rows):
            if isinstance(row,dict):row=[row[h] for h in headers]
            data.append([cell(textp(str(v),"Fine"),"D8E6DD" if i==0 else None) for v in row])
        if len(headers)==6: widths=[.16,.12,.24,.20,.12,.16]
        else:widths=[.13,.10,.17,.14,.08,.09,.08,.08,.13]
        return frame(data,widths,14240)
    body=textp(a["word_title"],"Title")+textp(a["initial_heading"],"Subhead")+schedule("initial")
    if phase!="initial":
        body+='<w:p><w:r><w:br w:type="page"/></w:r></w:p>'+textp(a["word_title"],"Title")+textp(a["final_heading"],"Subhead")+schedule("final")
    if "certificate_values" in a and phase=="confirmed":
        from pilot_settlement import CERT_FIELDS
        body+='<w:p><w:r><w:br w:type="page"/></w:r></w:p>'+textp('Receiving certificate','Title')
        pairs=[[cell(textp(k,'Fine')),cell(textp(v,'Fine'))] for k,v in zip(CERT_FIELDS,a['certificate_values'])]
        body+=frame(pairs,[.45,.55],12000)
    body+='<w:sectPr>'+attrs('pgSz',w=15840,h=12240,orient='landscape')+attrs('pgMar',top=840,bottom=840,left=800,right=800)+'</w:sectPr>'
    return {"mode":"replace","body_xml":body,"styles_xml":styles("315E52")}
