"""Write-only editable Word authoring, business postings and document filing for scanned cases."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from office_panel import save_json, tool

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R = "http://schemas.openxmlformats.org/package/2006/relationships"
O = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
CT = "http://schemas.openxmlformats.org/package/2006/content-types"
ET.register_namespace("w", W)

def string(description=None):
    return {"type": "string", **({"description": description} if description else {})}

def array(items):
    return {"type": "array", "items": items}

def obj(properties):
    return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}

def select(*values):
    return {"type":"string", "enum": list(values)}

TEXT = string()
STRINGS = array(TEXT)
SECTION = obj({"heading": TEXT, "paragraphs": STRINGS})
DOCUMENT = {
    "title": TEXT, "orientation": select("portrait","landscape"), "title_alignment": select("left","center","right"),
    "title_size_pt": {"type":"number","description":"Title size in points."}, "title_bold":{"type":"boolean"},
    "top_fields": array(string("Editable line before the title. Use [] when absent.")),
    "sections": array(SECTION),
    "table_after_sections": {"type":"integer","description":"How many sections precede the table, including zero."},
    "headers": STRINGS, "rows": array(STRINGS),
    "column_weights":array({"type":"number","description":"Positive relative width of each column, in header order."}),
    "table_width_pct":{"type":"number","description":"Percentage of the available body width, from 10 to 100."},
    "header_fill":string("Six-digit RGB header color."), "header_ink":string("Six-digit RGB header text color."),
    "bottom_fields":array(string("Editable footer/sign-off lines after sections and table. Use [] when absent."))
}
ACTION = {"kind": TEXT, "record": TEXT, "decision": TEXT, "target": TEXT,
          "amount_minor":{"type":["integer","null"],"description":"Integer minor currency units, or null when inapplicable."},
          "evidence": STRINGS}
TOOLS = [
    tool("save_document","Save or replace the editable Word document using only your chosen text, fields, table entries and visual settings. Use [] for absent field lines. This does not file the document.", DOCUMENT),
    tool("record_action","Commit one business posting. Enter the operation, record, decision, target, integer minor amount (or null) and evidence identifiers. Each call adds a permanent entry.", ACTION),
    tool("file_document","Deliver an immutable copy of the current Word version to a destination ID. A dispatched copy cannot be recalled.",{"tray_id":TEXT}),
]

def xml(parent, tag, **values):
    return ET.SubElement(parent, f"{{{W}}}{tag}", {f"{{{W}}}{k}":str(v) for k,v in values.items()})

def text(v):
    if not isinstance(v,str) or len(v)>16000 or any(
            c not in "\t\n\r" and not (32<=ord(c)<=0xd7ff or 0xe000<=ord(c)<=0xfffd or 0x10000<=ord(c)<=0x10ffff)
            for c in v):
        raise ValueError("Please use plain edited text up to 16000 characters per field.")
    return v

def strings(v):
    if not isinstance(v,list) or len(v)>150:
        raise ValueError("Provide an array of text fields.")
    return [text(t) for t in v]

def real(v,low,high):
    if isinstance(v,bool) or not isinstance(v,(float,int)) or not low<=v<=high:
        raise ValueError(f"A numeric value between {low} and {high} is required.")
    return v

def color(v):
    if not isinstance(v,str) or not re.fullmatch(r"[0-9a-fA-F]{6}",v):
        raise ValueError("Colors use six hexadecimal digits.")
    return v.upper()

def paragraph(parent,value,size=11,bold=False,align="left",ink="000000",before=0,after=80):
    p=xml(parent,"p")
    props=xml(p,"pPr");xml(props,"spacing",before=before,after=after);xml(props,"jc",val=align)
    run=xml(p,"r");style=xml(run,"rPr")
    xml(style,"rFonts",ascii="Arial",hAnsi="Arial")
    xml(style,"b",val=int(bold));xml(style,"color",val=ink);xml(style,"sz",val=round(size*2))
    for token in re.split(r"(\n|\t)",text(value).replace("\r\n","\n").replace("\r","\n")):
        if token in ("\n","\t"):
            xml(run,"br" if token=="\n" else "tab")
        else:
            node=xml(run,"t");node.set("{http://www.w3.org/XML/1998/namespace}space","preserve");node.text=token

def table(body, rows, weights, usable, pct, fill, ink):
    if not isinstance(weights,list) or not 1<=len(weights)<=24 or not rows or any(len(row)!=len(weights) for row in rows):
        raise ValueError("Column weights, headers and each row must have the same nonzero column count (up to 24).")
    weights=[real(x,0.001,10000) for x in weights]
    total=round(usable*real(pct,10,100)/100)
    widths=[round(total*x/sum(weights)) for x in weights];widths[-1]+=total-sum(widths)
    tab=xml(body,"tbl");pr=xml(tab,"tblPr");xml(pr,"tblW",w=total,type="dxa")
    borders=xml(pr,"tblBorders")
    for k in ["top","left","bottom","right","insideH","insideV"]:
        xml(borders,k,val="single",sz=5,color="B6BDC6")
    xml(pr,"tblLayout",type="fixed")
    mar=xml(pr,"tblCellMar")
    for k in ["top","left","bottom","right"]:xml(mar,k,w=65,type="dxa")
    grid=xml(tab,"tblGrid")
    for width in widths:xml(grid,"gridCol",w=width)
    for i,row in enumerate(rows):
        tr=xml(tab,"tr")
        if not i:xml(xml(tr,"trPr"),"tblHeader")
        for v,width in zip(row,widths):
            tc=xml(tr,"tc");pr=xml(tc,"tcPr");xml(pr,"tcW",w=width,type="dxa")
            if not i:xml(pr,"shd",val="clear",fill=fill)
            xml(pr,"vAlign",val="center");paragraph(tc,v,size=10.5,bold=i==0,ink=ink if not i else "000000",after=35)

def word_document(d):
    if not isinstance(d,dict) or set(d)!=set(DOCUMENT):raise ValueError("Supply all documented Word form fields.")
    if d["orientation"] not in ("portrait","landscape") or d["title_alignment"] not in ("left","center","right"):
        raise ValueError("Invalid orientation or title alignment.")
    if type(d["title_bold"]) is not bool:raise ValueError("title_bold must be true or false.")
    sections=d["sections"];position=d["table_after_sections"]
    if not isinstance(sections,list) or len(sections)>24 or type(position) is not int or not 0<=position<=len(sections):
        raise ValueError("Check section count and table position.")
    rows=d["rows"]
    if not isinstance(rows,list) or len(rows)>250:raise ValueError("Supply at most 250 editable table rows.")
    records=[strings(d["headers"])]+[strings(row) for row in rows]
    head_ink,fill=color(d["header_ink"]),color(d["header_fill"])
    root=ET.Element(f"{{{W}}}document");body=xml(root,"body")
    landscape=d["orientation"]=="landscape"
    page_width,page_height=(15840,12240) if landscape else (12240,15840)
    for item in strings(d["top_fields"]):paragraph(body,item,size=10)
    paragraph(body,d["title"],size=real(d["title_size_pt"],5,72),bold=d["title_bold"],align=d["title_alignment"],after=180)
    for n in range(len(sections)+1):
        if n==position:table(body,records,d["column_weights"],page_width-2160,d["table_width_pct"],fill,head_ink)
        if n<len(sections):
            section=sections[n]
            if not isinstance(section,dict) or set(section)!={"heading","paragraphs"}:raise ValueError("Each section has a heading and paragraphs.")
            paragraph(body,section["heading"],size=14,bold=True,before=135)
            for line in strings(section["paragraphs"]):paragraph(body,line)
    for item in strings(d["bottom_fields"]):paragraph(body,item,size=10)
    sect=xml(body,"sectPr");xml(sect,"pgSz",w=page_width,h=page_height,orient=d["orientation"])
    xml(sect,"pgMar",top=1080,bottom=1080,left=1080,right=1080)
    types=ET.Element("Types",xmlns=CT)
    ET.SubElement(types,"Default",Extension="rels",ContentType="application/vnd.openxmlformats-package.relationships+xml")
    ET.SubElement(types,"Override",PartName="/word/document.xml",ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml")
    rel=ET.Element("Relationships",xmlns=R)
    ET.SubElement(rel,"Relationship",Id="rId1",Type=O+"/officeDocument",Target="word/document.xml")
    buffer=BytesIO()
    with ZipFile(buffer,"w") as z:
        for name,element in [("[Content_Types].xml",types),("_rels/.rels",rel),("word/document.xml",root)]:
            entry=ZipInfo(name,(2000,1,1,0,0,0));entry.compress_type=ZIP_DEFLATED
            z.writestr(entry,ET.tostring(element,encoding="utf-8",xml_declaration=True))
    return buffer.getvalue()

def filename_id(v):
    if not isinstance(v,str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}",v):
        raise ValueError("Use a destination identifier containing only letters, digits, dots, underscores and hyphens.")
    return v

def store_bytes(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_name("."+path.name+".new");tmp.write_bytes(data);tmp.replace(path)

def operate(name, values, attempt):
    # All content comes from the user-visible model call. No case path or grading key is available here.
    if not isinstance(values,dict) or len(json.dumps(values,ensure_ascii=False))>180000:
        raise ValueError("Supply one office request up to 180000 characters.")
    out=attempt/"output.docx"
    if name=="save_document":
        data=word_document(values);store_bytes(out,data)
        return {"status":"saved","sha256":sha256(data).hexdigest()}
    if name=="record_action":
        if set(values)!=set(ACTION):raise ValueError("Supply the six documented action fields.")
        for k in ("kind","record","decision","target"):text(values[k])
        strings(values["evidence"])
        if values["amount_minor"] is not None and type(values["amount_minor"]) is not int:
            raise ValueError("amount_minor must be an integer or null.")
        path=attempt/"action_log.json"
        log=json.loads(path.read_text()) if path.is_file() else []
        log.append(values);save_json(path,log)
        return {"status":"recorded","sequence":len(log)}
    if name=="file_document":
        if set(values)!={"tray_id"}:raise ValueError("Supply a single destination ID.")
        dest=filename_id(values["tray_id"])
        if not out.is_file():raise ValueError("Save the Word document before dispatch.")
        data=out.read_bytes();h=sha256(data).hexdigest()
        store_bytes(attempt/"filed"/dest/(h+".docx"),data)
        return {"status":"filed","destination":dest,"sha256":h}
    raise ValueError("Unknown office operation.")
