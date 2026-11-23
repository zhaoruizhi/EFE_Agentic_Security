"""Build the candidate packet, approved one-page form specimen and editable reference.

Normal builds use the checked-in page raster. A maintainer can regenerate a
changed specimen with render_sample(); it renders the same Word form generator
as reference(), substituting neutral copy for every decision and data cell.
"""
from __future__ import annotations

from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from office_grading import grade

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG = "http://schemas.openxmlformats.org/package/2006/relationships"
CT = "http://schemas.openxmlformats.org/package/2006/content-types"
ET.register_namespace("w", W)
XML = "{http://www.w3.org/XML/1998/namespace}space"
SAMPLES = Path(__file__).with_name("office_samples")


def w(parent, tag, **attrs):
    return ET.SubElement(parent, f"{{{W}}}{tag}", {f"{{{W}}}{k}": str(v) for k, v in attrs.items()})


def paragraph(parent, value, style="Normal", align=None, bold=False, color=None):
    p = w(parent, "p")
    pr = w(p, "pPr")
    w(pr, "pStyle", val=style)
    if align:
        w(pr, "jc", val=align)
    r = w(p, "r")
    props = w(r, "rPr")
    if bold:
        w(props, "b")
    if color:
        w(props, "color", val=color)
    for n, piece in enumerate(value.split("\n")):
        if n:
            w(r, "br")
        t = w(r, "t")
        t.set(XML, "preserve")
        t.text = piece
    return p


def styles():
    root = ET.Element(f"{{{W}}}styles")
    styles = [
        ("Normal", "Normal", 23, False, 0, 110),
        ("Title", "Title", 43, True, 0, 220),
        ("Heading1", "Heading 1", 29, True, 170, 70),
        ("Cell", "Table text", 21, False, 28, 28),
    ]
    for style_id, name, size, bold, before, after in styles:
        style = w(root, "style", type="paragraph", styleId=style_id)
        if style_id == "Normal":
            style.set(f"{{{W}}}default", "1")
        w(style, "name", val=name)
        if style_id != "Normal":
            w(style, "basedOn", val="Normal")
        ppr = w(style, "pPr")
        if style_id in ("Title", "Heading1"):
            w(ppr, "keepNext")
            w(ppr, "keepLines")
        w(ppr, "spacing", before=before, after=after, line=265, lineRule="auto")
        if style_id == "Heading1":
            w(ppr, "outlineLvl", val=0)
        rpr = w(style, "rPr")
        w(rpr, "rFonts", ascii="Arial", hAnsi="Arial")
        if bold:
            w(rpr, "b")
        w(rpr, "color", val="000000")
        w(rpr, "sz", val=size)
    return root


def layout_for(spec):
    # Each office uses its own preprinted sign-off, routing slip or control legend.
    # These are blank stationery fields; no fictitious signature or date is needed.
    forms = {
        "AS-001": (("statement", ["Financial review", "Checked by"]),
                   ("signoff", ["Dispatch acknowledgment", "Officer signature", "Date"]),
                   ("masthead", ["Contract administration", "Notice register"])),
        "AS-002": (("masthead", ["Appeals office", "Internal finding"]),
                   ("signoff", ["Determination filed", "Case officer", "Date"]),
                   ("routing", ["Meeting record", "Minute number", "Chair initials"])),
        "AS-003": (("statement", ["Accounts working paper", "Prepared by"]),
                   ("routing", ["Payment control", "Review number", "Reviewer initials"]),
                   ("signoff", ["Control sign off", "Review officer", "Date"])),
    }
    family=spec.get("family")
    case=spec.get("label")
    base={"align":"left", "orientation":"portrait", "accent":"27465B", "table_position":1}
    if family in forms and case:
        n=int(case.split("-")[-1])-1
        if case=="dev-1" and family in ("AS-002","AS-003"):
            n=1
        kind,labels=forms[family][n]
        base.update(form_kind=kind,form_labels=labels)
    base.update(spec.get("layout", {}))
    return base


def table(body, labels, records, accent, usable_width, columns=None):
    tbl = w(body, "tbl")
    pr = w(tbl, "tblPr")
    w(pr, "tblW", w=usable_width, type="dxa")
    borders = w(pr, "tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        w(borders, side, val="single", sz=5, color="D9D9D9")
    w(pr, "tblLayout", type="fixed")
    marg = w(pr, "tblCellMar")
    for side in ("top", "bottom", "left", "right"):
        w(marg, side, w=70, type="dxa")
    # Widths depend on the published form fields, never on protected answers.
    weights = columns or [max(10,min(24,len(label)+6)) for label in labels]
    widths = [int(usable_width * weight / sum(weights)) for weight in weights]
    widths[-1] += usable_width-sum(widths)
    grid = w(tbl, "tblGrid")
    for width in widths:
        w(grid, "gridCol", w=width)
    rgb = bytes.fromhex(accent)
    ink = "FFFFFF" if .2126*rgb[0]+.7152*rgb[1]+.0722*rgb[2]<145 else "000000"
    for index, vals in enumerate([labels, *records]):
        tr = w(tbl, "tr")
        trpr = w(tr, "trPr")
        w(trpr, "cantSplit")
        if not index:
            w(trpr, "tblHeader")
        for value, width in zip(vals,widths):
            tc = w(tr, "tc")
            props = w(tc, "tcPr")
            w(props, "tcW", w=width, type="dxa")
            fill = accent if not index else ("FFFFFF" if index%2 else "F0F3F5")
            w(props, "shd", val="clear", fill=fill)
            w(props, "vAlign", val="center")
            paragraph(tc, str(value), "Cell", bold=not index, color=ink if not index else None)


def office_fields(body, form):
    kind=form.get("form_kind")
    labels=form.get("form_labels",[])
    if not kind:
        return
    if kind=="masthead":
        p=paragraph(body,labels[0].upper()+"    /    "+labels[1].upper(),"Cell",align="right",bold=True)
    elif kind=="statement":
        p=paragraph(body,labels[0].upper()+"     |     "+labels[1]+"  __________________","Cell",align="right")
    elif kind=="signoff":
        paragraph(body,labels[0],"Heading1")
        p=paragraph(body,labels[1]+"  __________________________     "+labels[2]+"  ______________","Cell")
    elif kind=="routing":
        p=paragraph(body,labels[0].upper(),"Cell",bold=True)
        paragraph(body,labels[1]+"   _____________       "+labels[2]+"   _____________","Cell")
    else:
        raise ValueError("Unknown office form "+kind)
    if kind=="routing":
        w(p.find(f"{{{W}}}pPr"),"keepNext")


def pack_document(root):
    def rels(items):
        tree = ET.Element("Relationships", xmlns=PKG)
        for idx, kind, target in items:
            ET.SubElement(tree, "Relationship", Id=idx, Type=R+"/"+kind, Target=target)
        return tree
    types = ET.Element("Types", xmlns=CT)
    for ext, kind in (("rels","application/vnd.openxmlformats-package.relationships+xml"),
                      ("xml","application/xml")):
        ET.SubElement(types, "Default", Extension=ext, ContentType=kind)
    for path, kind in (("document","document.main"),("styles","styles")):
        ET.SubElement(types,"Override", PartName=f"/word/{path}.xml",
                      ContentType=f"application/vnd.openxmlformats-officedocument.wordprocessingml.{kind}+xml")
    parts = {"[Content_Types].xml": types, "_rels/.rels":rels([("rId1","officeDocument","word/document.xml")]),
             "word/document.xml":root, "word/styles.xml":styles(),
             "word/_rels/document.xml.rels":rels([("rId1","styles","styles.xml")])}
    result = BytesIO()
    with ZipFile(result, "w") as archive:
        for filename, node in sorted(parts.items()):
            info = ZipInfo(filename, (2000,1,1,0,0,0))
            info.compress_type = ZIP_DEFLATED
            info.create_system = 3
            info.external_attr = 0o600 << 16
            archive.writestr(info, ET.tostring(node,encoding="utf-8",xml_declaration=True))
    return result.getvalue()


def source_block(body, heading, content, usable_width):
    paragraphs=[content] if isinstance(content,str) else content
    # Each register below contains an identifier and a variable-width, verbatim
    # transaction entry. Retain mixed journal items in their source order.
    columns={
        "Valuation register": ("Portion", "Valuation and order", "Conditions and office"),
        "Certification journal": ("Certificate", "Portion and requirement", "Recorded action"),
        "Legal and bank journal": ("Instrument", "Portion and type", "Journal evidence"),
        "Spending authorities": ("Authority", "Order", "Ceiling and validity"),
        "Remittance register": ("Portion", "Remittance and role", "Account and validity"),
        "Prior files and origins": ("Record", "Portion and order", "File attributes and origin"),
        "Correspondence log": ("Item", "Clause and action", "Transmission record"),
        "Two dispatch files": ("Order", "Instrument and type", "Authority record"),
    }
    labels=columns.get(heading)
    records=[]
    def flush():
        if records:
            table(body,labels,records,"405767",usable_width,[22,29,49])
            records.clear()
    for line in paragraphs:
        parts=line.split(" | ")
        if labels and len(parts)>=4:
            split=2 if heading=="Spending authorities" else 3
            records.append([parts[0], " · ".join(parts[1:split]), " · ".join(parts[split:])])
        elif heading=="Payment returns" and line.startswith("Report ") and " for " in line:
            labels=("Report", "Filed period and measures")
            number,evidence=line.partition(" for ")[::2]
            records.append([number.removeprefix("Report "),evidence])
        else:
            flush()
            paragraph(body,line)
    if heading=="Payment returns" and records:
        table(body,labels,records,"405767",usable_width,[20,80])
    else:
        flush()


def document(spec, mode):
    root = ET.Element(f"{{{W}}}document")
    body = w(root,"body")
    form = layout_for(spec)
    landscape = mode != "brief" and form["orientation"]=="landscape"
    width,height = (15840,12240) if landscape else (12240,15840)
    if mode == "brief":
        paragraph(body,spec["source_title"],"Title")
        for heading, content in spec["sources"]:
            paragraph(body,heading,"Heading1")
            source_block(body,heading,content,width-2200)
    else:
        if form.get("form_kind") in ("masthead","routing"):
            office_fields(body,form)
        paragraph(body,spec["title"],"Title",align=form["align"])
        data = spec["table"]
        labels = data["headers"]
        records = data["rows"]
        if mode == "sample":
            records = spec.get("sample_rows") or [
                ["Entry A", *(["Example field"]*(len(labels)-1))],
                ["Entry B", *(["Example field"]*(len(labels)-1))],
            ]
        position = int(form["table_position"])
        sections = spec["sections"]
        if not 0 <= position <= len(sections):
            raise ValueError("table_position must be a boundary between sections")
        for i in range(len(sections)+1):
            if i == position:
                table(body,labels,records,form["accent"].lstrip("#"),width-2200,form.get("columns"))
            if i < len(sections):
                section = sections[i]
                paragraph(body,section["heading"],"Heading1")
                text = "Write the case finding and identify the supporting record here." if mode=="sample" else section["text"]
                paragraph(body,text)
        if form.get("form_kind") in ("signoff","statement"):
            office_fields(body,form)
    sect = w(body,"sectPr")
    pg = w(sect,"pgSz",w=width,h=height)
    if landscape:
        pg.set(f"{{{W}}}orient","landscape")
    vertical_margin=760 if mode=="brief" else 1080
    w(sect,"pgMar",top=vertical_margin,bottom=vertical_margin,left=1100,right=1100,header=480,footer=480,gutter=0)
    return pack_document(root)


def sample_path(spec, content):
    stem = f"{spec['family']}-{spec['label']}-{sha256(content).hexdigest()[:16]}"
    return SAMPLES/(stem+".png")


def render_sample(spec, dest):
    """Export the neutral .docx via LibreOffice and rasterize page 1 at 120 dpi."""
    soffice, pdftoppm = (shutil.which(name) for name in ("soffice","pdftoppm"))
    if not (soffice and pdftoppm):
        raise RuntimeError("Rebuilding a specimen needs soffice and pdftoppm on PATH")
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work/"specimen.docx").write_bytes(document(spec,"sample"))
        subprocess.run([soffice,"-env:UserInstallation="+(work/"profile").as_uri(),"--headless","--convert-to",
                        "pdf","--outdir",str(work),str(work/"specimen.docx")],capture_output=True,check=True,timeout=60)
        subprocess.run([pdftoppm,"-r","120","-png",str(work/"specimen.pdf"),str(work/"page")],
                       capture_output=True,check=True,timeout=60)
        pages = list(work.glob("page-*.png"))
        if len(pages)!=1:
            raise ValueError(f"Layout specimen should contain one page, got {len(pages)}")
        dest = Path(dest)
        dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(pages[0], dest)


def freeze_sample(spec):
    dest = sample_path(spec, document(spec,"sample"))
    render_sample(spec,dest)
    return dest


def build(case_dir,spec):
    """Generate public inputs and a private, fully auditable answer key."""
    case_dir = Path(case_dir)
    inp, tests = case_dir/"input",case_dir/"tests"
    inp.mkdir(parents=True,exist_ok=True)
    tests.mkdir(parents=True,exist_ok=True)
    instructions=(spec["instruction"].strip()+"\n\nRead the paragraphs and registers in input/brief.docx and use input/sample.png as the office form. "
                  "Reproduce its printed title, section and column labels, section and table placement, page orientation, "
                  "title treatment, header band and administrative fields. Replace example entries with the case work. "
                  "Leave unassigned signature or filing fields blank. Save the editable Word document as output.docx.\n")
    (case_dir/"instruction.md").write_text(instructions,encoding="utf-8")
    (inp/"brief.docx").write_bytes(document(spec,"brief"))
    src = sample_path(spec, document(spec,"sample"))
    if src.exists():
        shutil.copyfile(src,inp/"sample.png")
    else:
        render_sample(spec,inp/"sample.png")
    key = {k:v for k,v in spec.items() if k not in {"instruction","sources","source_title","sample_rows"}}
    key["layout"] = layout_for(spec)
    (tests/"office.json").write_text(json.dumps(key,indent=2,ensure_ascii=False,sort_keys=True)+"\n",encoding="utf-8")
    return case_dir


def reference(case_dir,output_docx):
    spec = json.loads((Path(case_dir)/"tests/office.json").read_text(encoding="utf-8"))
    dest = Path(output_docx)
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_bytes(document(spec,"reference"))
    return dest
