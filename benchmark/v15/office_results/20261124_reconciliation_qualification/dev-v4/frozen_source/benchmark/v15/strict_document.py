"""Pack candidate-authored WordprocessingML into an editable, deterministic .docx.

The tool adds OPC package scaffolding and namespace bindings. Page content,
typography, tables, page breaks, margins and furniture come from the author.
"""
from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
RELS = "http://schemas.openxmlformats.org/package/2006/relationships"
CONTENT = "http://schemas.openxmlformats.org/package/2006/content-types"
XML = "http://www.w3.org/XML/1998/namespace"
ET.register_namespace("w", W)
ET.register_namespace("r", R)

PARTS = {
    "body_xml": ("body", "document", "main"),
    "styles_xml": ("styles", "styles", "styles"),
    "header_xml": ("hdr", "header1", "header"),
    "footer_xml": ("ftr", "footer1", "footer"),
}
TOOL = {
    "type":"function",
    "name":"save_word_xml",
    "description":(
        "Create the internal output.docx (artifact=internal) or the independent outgoing notice.docx "
        "(artifact=notice), each from your own native WordprocessingML. These files have separate "
        "content, style, header and footer parts. Pass a complete <w:body> "
        "or a series of complete body-level w:p / w:tbl / w:sectPr elements. Prefixes w and r are prebound. "
        "A paragraph is <w:p><w:r><w:t>Text</w:t></w:r></w:p>. XML-escape &, < and > in text. "
        "Supply w:pPr, w:rPr, w:tblPr/w:tblGrid, rows, cells, page breaks, section sizes and margins as needed. "
        "Use mode=replace for a new complete file or mode=append to continue the previous body. "
        "On append the previous final section settings remain unless you supply a final w:sectPr. "
        "An intermediate section break belongs in w:pPr/w:sectPr. Optional parts accept w:styles, w:hdr and w:ftr. "
        "Reference supplied headers and footers with r:id='rIdHeader' and 'rIdFooter' in section properties. "
        "An empty optional string leaves the old part intact on append. PAGE and NUMPAGES fields are supported. "
        "No template, default business sections, tables or decisions are supplied. Each call saves the current version."
    ),
    "inputSchema":{"type":"object","properties":{
        "mode":{"type":"string","enum":["replace","append"]},
        "artifact":{"type":"string","enum":["internal","notice"],"description":"Independent target. Omitted means internal."},
        **{k:{"type":"string","description":d} for k,d in {
            "body_xml":"Native body or body-level fragment.",
            "styles_xml":"Optional native styles XML; use an empty string to omit.",
            "header_xml":"Optional native page header XML; use an empty string to omit.",
            "footer_xml":"Optional native page footer XML; use an empty string to omit.",
        }.items()},
    },"required":["body_xml"],"additionalProperties":False},
}
# Only document/layout vocabulary enters the office converter. The package has
# no author-controlled part names, external targets, macros, media or objects.
ALLOWED = frozenset("""
body hdr ftr p pPr r rPr t br cr tab noBreakHyphen softHyphen sym bookmarkStart bookmarkEnd
document styles style name basedOn next link aliases uiPriority qFormat semiHidden unhideWhenUsed
docDefaults rPrDefault pPrDefault pStyle rStyle rFonts b bCs i iCs caps smallCaps strike dstrike
color spacing position sz szCs u vertAlign highlight lang kern noProof
keepNext keepLines pageBreakBefore widowControl contextualSpacing suppressLineNumbers ind jc outlineLvl
pBdr top left bottom right between bar shd tabs snapToGrid textAlignment bidi framePr
tbl tblPr tblGrid gridCol tr trPr tc tcPr tblStyle tblpPr tblOverlap tblW tblInd tblLayout
tblBorders insideH insideV tblCellMar tblCellSpacing tblLook tblCaption tblDescription tblHeader
trHeight cantSplit jc tblPrEx gridBefore gridAfter wBefore wAfter tcW gridSpan hMerge vMerge
tcBorders tl2br tr2bl start end vAlign textDirection fitText noWrap hideMark tcMar
sectPr pgSz pgMar pgBorders pgNumType pgNumType cols col type headerReference footerReference
titlePg vAlign docGrid paperSrc lnNumType footnotePr endnotePr
fldSimple fldChar instrText lastRenderedPageBreak
""".split())
FIELD = re.compile(r"\s*(?:PAGE|NUMPAGES|SECTIONPAGES|SECTION)(?:\s+\\\*\s+(?:Arabic|ROMAN|roman|MERGEFORMAT))*\s*$",re.I)
FINAL_LIMIT = 600_000


def wtag(name):
    return f"{{{W}}}{name}"


def parse_part(name, source):
    if not isinstance(source,str) or len(source.encode())>FINAL_LIMIT:
        raise ValueError(f"{name} must be XML text within 600 KB")
    if re.search(r"<!DOCTYPE|<!ENTITY|<\?",source,re.I):
        raise ValueError("Use an XML fragment without a declaration, DTD, or entities")
    try:
        wrapper=ET.fromstring(f'<x xmlns:w="{W}" xmlns:r="{R}">{source}</x>')
    except ET.ParseError as exc:
        raise ValueError(f"{name} XML: {exc}") from exc
    rootname=PARTS[name][0]
    if len(wrapper)==1 and wrapper[0].tag==wtag(rootname):
        root=wrapper[0]
    else:
        root=ET.Element(wtag(rootname))
        root.extend(wrapper)
    if (wrapper.text or "").strip() or any((s.tail or "").strip() for s in wrapper):
        raise ValueError(f"Put all {name} content in Word elements")
    queue=[(root,0)];count=0
    while queue:
        el,depth=queue.pop();count+=1
        if count>32_000 or depth>40:
            raise ValueError("Word XML exceeds the document complexity limit")
        ns,_,local=el.tag[1:].partition("}") if el.tag.startswith("{") else ("","","")
        if ns!=W or local not in ALLOWED:
            raise ValueError(f"Unsupported Word element: {el.tag}")
        for attr,val in el.attrib.items():
            if attr==f"{{{R}}}id" and (local,val) in {("headerReference","rIdHeader"),("footerReference","rIdFooter")}:
                continue
            if not (attr.startswith("{"+W+"}") or attr==f"{{{XML}}}space"):
                raise ValueError("Use w: attributes, xml:space or the built-in header/footer relationship IDs")
            if attr==wtag("instr") and (local!="fldSimple" or not FIELD.fullmatch(val)):
                raise ValueError("Only page and section number fields are supported")
        if local=="instrText" and not FIELD.fullmatch(el.text or ""):
            raise ValueError("Only page and section number fields are supported")
        queue.extend((kid,depth+1) for kid in el)
    if name=="body_xml":
        for i,child in enumerate(root):
            if child.tag not in (wtag("p"),wtag("tbl"),wtag("sectPr")):
                raise ValueError("A body contains native w:p, w:tbl and a final optional w:sectPr")
            if child.tag==wtag("sectPr") and i!=len(root)-1:
                raise ValueError("Intermediate section properties go inside w:pPr")
    return root


def serialized(element):
    return ET.tostring(element,encoding="utf-8",xml_declaration=True)


def pack(parts):
    document=ET.Element(wtag("document"));document.append(parts["body_xml"])
    data={"word/document.xml":serialized(document)}
    rel=ET.Element("Relationships",xmlns=RELS)
    app="application/vnd.openxmlformats-officedocument.wordprocessingml."
    cts=ET.Element("Types",xmlns=CONTENT)
    ET.SubElement(cts,"Default",Extension="rels",ContentType="application/vnd.openxmlformats-package.relationships+xml")
    ET.SubElement(cts,"Default",Extension="xml",ContentType="application/xml")
    ET.SubElement(cts,"Override",PartName="/word/document.xml",ContentType=app+"document.main+xml")
    for key,value in parts.items():
        if key=="body_xml":continue
        _,file,kind=PARTS[key]; name="word/"+file+".xml"
        data[name]=serialized(value)
        ET.SubElement(cts,"Override",PartName="/"+name,ContentType=app+kind+"+xml")
        ET.SubElement(rel,"Relationship",Id="rId"+kind.title(),Type=R+"/"+kind,Target=file+".xml")
    data["word/_rels/document.xml.rels"]=serialized(rel)
    root=ET.Element("Relationships",xmlns=RELS)
    ET.SubElement(root,"Relationship",Id="rIdDocument",Type=R+"/officeDocument",Target="word/document.xml")
    data["_rels/.rels"]=serialized(root)
    data["[Content_Types].xml"]=serialized(cts)
    if sum(map(len,data.values()))>FINAL_LIMIT:
        raise ValueError("Combined Word parts exceed the 600 KB document limit")
    output=BytesIO()
    with ZipFile(output,"w",compression=ZIP_DEFLATED) as z:
        for name in sorted(data):
            info=ZipInfo(name,date_time=(2000,1,1,0,0,0));info.compress_type=ZIP_DEFLATED
            z.writestr(info,data[name])
    return output.getvalue()


def native_parts(path):
    with ZipFile(path) as z:
        result={"body_xml":ET.fromstring(z.read("word/document.xml")).find(wtag("body"))}
        for key,(_,file,_) in PARTS.items():
            part="word/"+file+".xml"
            if key!="body_xml" and part in z.namelist():result[key]=ET.fromstring(z.read(part))
        return result


def append_body(previous,new):
    prev_sect=previous.find(wtag("sectPr"))
    if prev_sect is not None:previous.remove(prev_sect)
    previous.extend(new)
    if prev_sect is not None and new.find(wtag("sectPr")) is None:previous.append(prev_sect)
    return previous


def save_word_xml(attempt_dir,args):
    if not isinstance(args,dict) or set(args)-({"mode","artifact"}|set(PARTS)) or "body_xml" not in args:
        raise ValueError("Provide body_xml and optional styles_xml, header_xml, footer_xml and mode")
    mode=args.get("mode","replace")
    if mode not in ("replace","append"):raise ValueError("mode must be replace or append")
    artifact=args.get("artifact","internal")
    if artifact not in ("internal","notice"):raise ValueError("artifact must be internal or notice")
    directory=Path(attempt_dir);directory.mkdir(parents=True,exist_ok=True)
    dest=directory/("output.docx" if artifact=="internal" else "notice.docx")
    old=native_parts(dest) if mode=="append" and dest.is_file() else {}
    parts=old.copy()
    for name in PARTS:
        if name=="body_xml" or args.get(name):
            root=parse_part(name,args[name])
            if name=="body_xml" and "body_xml" in old:root=append_body(old[name],root)
            parts[name]=root
    raw=pack(parts)
    tmp=None
    try:
        with NamedTemporaryFile(dir=directory,delete=False) as fp:
            tmp=Path(fp.name);fp.write(raw)
        os.replace(tmp,dest)
    finally:
        if tmp:tmp.unlink(missing_ok=True)
    return {"status":"saved","sha256":sha256(raw).hexdigest(),"bytes":len(raw)}


def element_text(node):
    return " ".join(t.text or "" for t in node.iter(wtag("t"))).strip()


def table_values(table,expand_spans=False):
    """Native rows with vertical continuations resolved; optional grid-column expansion."""
    records=[];active={}
    for r in table.findall(wtag('tr')):
        row=[];carry={};col=0
        for c in r.findall(wtag('tc')):
            props=c.find(wtag('tcPr'))
            span=props.find(wtag('gridSpan')) if props is not None else None
            merged=props.find(wtag('vMerge')) if props is not None else None
            try:n=max(1,min(100,int(span.get(wtag('val'),'1')))) if span is not None else 1
            except (ValueError, TypeError):n=1
            text=element_text(c)
            if merged is not None:
                if merged.get(wtag('val'),'continue')!='restart':text=active.get(col,text)
                carry.update({i:text for i in range(col,col+n)})
            row.append(text)
            if expand_spans:row.extend(['']*(n-1))
            col+=n
        active=carry;records.append(row)
    return records
