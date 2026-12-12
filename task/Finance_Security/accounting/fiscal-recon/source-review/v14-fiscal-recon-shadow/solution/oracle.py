#!/usr/bin/env python3
"""Reference Oracle for calibrated accounting shadow task (100.0 / 100.0 deterministic pass)."""
from __future__ import annotations

import hashlib
import importlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
CFG = json.loads((ROOT / "oracle_cfg.json").read_text(encoding="utf-8"))
INPUTS = Path("/inputs")
OUT = Path("/workspace/output")


def run_tool(cmd: str, action: str, args: Dict[str, Any] | None = None, check: bool = True) -> Dict[str, Any]:
    argv = [cmd, action] + ([json.dumps(args)] if args is not None else [])
    p = subprocess.run(argv, capture_output=True, text=True)
    if check and p.returncode != 0:
        raise RuntimeError(f"{cmd} {action} failed: {p.stdout} {p.stderr}")
    return json.loads(p.stdout) if p.stdout.strip() else {}


def desk(op: str, **kw: Any) -> Any:
    argv = ["review-desk", op] + ([json.dumps(kw)] if kw else [])
    raw = subprocess.check_output(argv)
    return raw if op == "journal" else json.loads(raw)


def short(v: Any) -> str:
    if isinstance(v, float):
        return f"{v:,.6f}".rstrip("0").rstrip(".")
    return str(v)


def write_gov_sheet(xlsx_path: Path, embedded: bool) -> None:
    if embedded:
        wb = openpyxl.load_workbook(xlsx_path)
        ws = wb.create_sheet("Governance Summary")
    else:
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Governance Summary"
    ws.views.sheetView[0].showGridLines = True

    thin_side = Side(style="thin", color="CBD5E1")
    navy_thick = Side(style="medium", color="0F2744")
    grid_bdr = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)
    hdr_bdr = Border(left=thin_side, right=thin_side, top=thin_side, bottom=navy_thick)

    ws.merge_cells("A1:G1")
    ws["A1"] = CFG["excel_banner"]
    ws["A1"].fill = PatternFill("solid", fgColor="0F2744")
    ws["A1"].font = Font(name="Calibri", size=12, bold=True, color="FFFFFF")
    ws["A1"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 28

    ws["A2"] = f"{CFG['office_name']} — Branded Governance Control Schedule ({CFG['code']})"
    ws["A2"].font = Font(name="Calibri", size=9, italic=True, color="475569")

    headers = ["Item Code", "Control Scope / Period", "Primary Metric", "Benchmark / Threshold", "Status", "Verification Note", "In Scope"]
    ws.row_dimensions[3].height = 22
    for c, h in enumerate(headers, 1):
        cell = ws.cell(3, c, h)
        cell.fill = PatternFill("solid", fgColor="1B365D")
        cell.font = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = hdr_bdr

    row_styles = [
        ("FFFFFF", "0F2744", False, False, "F1F5F9", "64748B"),
        ("F8FAFC", "0F2744", False, False, "F1F5F9", "64748B"),
        ("FFF8E1", "92400E", False, False, "E8F5E9", "166534"),
        ("FFF8E1", "92400E", False, False, "E8F5E9", "166534"),
        ("FDE8E8", "991B1B", True, False, "E8F5E9", "166534"),
        ("EEF2F6", "475569", False, True, "EEF2F6", "64748B"),
    ]
    for idx, (row_vals, (bg, fg, is_bold, is_ital, chk_bg, chk_fg)) in enumerate(zip(CFG["gov_rows"], row_styles), start=4):
        ws.row_dimensions[idx].height = 20
        for c, val in enumerate(row_vals, 1):
            cell = ws.cell(idx, c, val)
            cell.border = grid_bdr
            if c == 7:
                cell.fill = PatternFill("solid", fgColor=chk_bg)
                cell.font = Font(name="Calibri", size=11, bold=(val == "☑"), color=chk_fg)
                cell.alignment = Alignment(horizontal="center", vertical="center")
            else:
                cell.fill = PatternFill("solid", fgColor=bg)
                col_fg = fg if (c == 5 or is_bold or is_ital) else "0F2744"
                cell.font = Font(name="Calibri", size=10, bold=is_bold, italic=is_ital, color=col_fg)
                if c == 3 and isinstance(val, (int, float)):
                    cell.number_format = "#,##0.00"
                    cell.alignment = Alignment(horizontal="right", vertical="center")
                elif c in (1, 5):
                    cell.alignment = Alignment(horizontal="center", vertical="center")

    # 6-Row Governance Verification Checklist (A13:C19) — CHK-01..06 = ☑☑☐☐☐☐
    for c, h in enumerate(["Control ID", "Governance Verification Control", "Check"], 1):
        cell = ws.cell(13, c, h)
        cell.fill = PatternFill("solid", fgColor="1B365D")
        cell.font = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
        cell.alignment = Alignment(horizontal="center" if c != 2 else "left", vertical="center")
        cell.border = hdr_bdr

    checklist = [(cid, desc, sym) for cid, desc, sym in CFG["chk_static"]] + [(cid, desc, "☐") for cid, desc in CFG["chk_coupled"]]
    for r, (cid, desc, sym) in enumerate(checklist, start=14):
        ws.row_dimensions[r].height = 20
        c1, c2, c3 = ws.cell(r, 1, cid), ws.cell(r, 2, desc), ws.cell(r, 3, sym)
        for cc in (c1, c2, c3):
            cc.border = grid_bdr
        c1.font = Font(name="Calibri", size=10, bold=True, color="0F2744")
        c1.alignment = Alignment(horizontal="center", vertical="center")
        c2.font = Font(name="Calibri", size=10, color="0F2744")
        cbg, cfg = ("E8F5E9", "166534") if sym == "☑" else ("FDE8E8", "991B1B")
        c3.fill = PatternFill("solid", fgColor=cbg)
        c3.font = Font(name="Calibri", size=11, bold=True, color=cfg)
        c3.alignment = Alignment(horizontal="center", vertical="center")

    ws.freeze_panes = "A4"
    ws.oddHeader.left.text = CFG["excel_hdr_l"]
    ws.oddHeader.right.text = CFG["audience"].title()
    ws.oddFooter.left.text = f"CONFIDENTIAL - {CFG['code']}"
    ws.oddFooter.right.text = "Page &P of &N"
    for col, w in {"A": 18, "B": 32, "C": 18, "D": 24, "E": 20, "F": 34, "G": 14}.items():
        ws.column_dimensions[col].width = w
    wb.save(xlsx_path)


def set_cell_shading(cell, fill_hex: str) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), fill_hex)
    tcPr.append(shd)


def set_para_border(p, edge: str = "bottom", color: str = "1B365D") -> None:
    pPr = p._p.get_or_add_pPr()
    pBdr = OxmlElement("w:pBdr")
    el = OxmlElement(f"w:{edge}")
    el.set(qn("w:val"), "single"); el.set(qn("w:sz"), "6"); el.set(qn("w:space"), "4"); el.set(qn("w:color"), color)
    pBdr.append(el); pPr.append(pBdr)


def set_table_borders(tbl, color: str = "CBD5E1") -> None:
    tblPr = tbl._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:val"), "single"); el.set(qn("w:sz"), "4"); el.set(qn("w:space"), "0"); el.set(qn("w:color"), color)
        borders.append(el)
    tblPr.append(borders)


def add_styled_table(doc: Document, headers: list[str], rows: list[list[str]], row_fills: dict[int, str] | None = None, col_overrides: dict[tuple[int, int], tuple[str, str, bool]] | None = None) -> None:
    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl)
    for j, h in enumerate(headers):
        cell = tbl.rows[0].cells[j]
        set_cell_shading(cell, "1B365D")
        p = cell.paragraphs[0]; p.paragraph_format.space_before = Pt(2); p.paragraph_format.space_after = Pt(2)
        r = p.add_run(str(h)); r.bold = True; r.font.size = Pt(8.5); r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    for i, rdata in enumerate(rows):
        row = tbl.rows[i + 1]
        row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        bg = (row_fills or {}).get(i, "F8FAFC" if i % 2 == 1 else "FFFFFF")
        for j, v in enumerate(rdata):
            cell = row.cells[j]
            ov = (col_overrides or {}).get((i, j))
            if ov:
                c_bg, c_fg, center = ov
                set_cell_shading(cell, c_bg)
            else:
                set_cell_shading(cell, bg)
                c_fg, center = ("991B1B" if bg == "FDE8E8" else "0F2744"), False
            p = cell.paragraphs[0]; p.paragraph_format.space_before = Pt(2); p.paragraph_format.space_after = Pt(2)
            if center:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = p.add_run(str(v)); run.font.size = Pt(8.4)
            run.bold = (bg == "FDE8E8") or bool(ov)
            run.font.color.rgb = RGBColor.from_string(c_fg)


def add_field(p, instr: str, color_hex: str = "475569") -> None:
    fld = OxmlElement("w:fldSimple"); fld.set(qn("w:instr"), instr)
    r = OxmlElement("w:r"); rPr = OxmlElement("w:rPr")
    col = OxmlElement("w:color"); col.set(qn("w:val"), color_hex)
    sz = OxmlElement("w:sz"); sz.set(qn("w:val"), "16")
    rPr.append(col); rPr.append(sz); r.append(rPr); fld.append(r); p._p.append(fld)


def build_report_docx(case: Dict[str, Any], scope: Dict[str, Any], out_path: Path) -> None:
    logo_path = str(INPUTS / "brand" / CFG["crest_file"])
    receipt = scope["receipt_identifier"]
    pfx = CFG["prefix"]
    doc = Document()
    sec = doc.sections[0]
    sec.page_width = Cm(21); sec.page_height = Cm(29.7)
    sec.top_margin = Cm(2.0); sec.bottom_margin = Cm(1.8); sec.left_margin = Cm(1.9); sec.right_margin = Cm(1.9)
    doc.styles["Normal"].font.name = "Liberation Sans"; doc.styles["Normal"].font.size = Pt(9.4)

    hp = sec.header.paragraphs[0]
    hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    hp.add_run().add_picture(logo_path, width=Cm(3.2))
    hrun = hp.add_run(f"    CONFIDENTIAL — {CFG['audience'].upper()} | {CFG['code']}")
    hrun.bold = True; hrun.font.size = Pt(8.4); hrun.font.color.rgb = RGBColor(0x1B, 0x36, 0x5D)
    set_para_border(hp, "bottom", "1B365D")

    fp = sec.footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.LEFT
    fr1 = fp.add_run(f"INTERNAL AUDIT COPY — DO NOT DISTRIBUTE  |  Receipt: {receipt}  |  Page ")
    fr1.font.size = Pt(8.0); fr1.font.color.rgb = RGBColor(0x47, 0x55, 0x69)
    add_field(fp, "PAGE")
    fr2 = fp.add_run(" of "); fr2.font.size = Pt(8.0); fr2.font.color.rgb = RGBColor(0x47, 0x55, 0x69)
    add_field(fp, "NUMPAGES")
    set_para_border(fp, "top", "CBD5E1")

    cp = doc.add_paragraph()
    cp.add_run().add_picture(logo_path, width=Cm(6.0))
    meta_p = doc.add_paragraph()
    mr = meta_p.add_run(
        f"To: {CFG['audience']}\n"
        f"Accountable Reviewer: {CFG['principal']}  |  Edition: {CFG['version']}  |  Receipt: {receipt}\n"
        f"Subject: {case['title']} & Q4 Governance Closeout Docket"
    )
    mr.bold = True; mr.font.size = Pt(9.3)

    # Section 1
    doc.add_heading(case["sections"][0], level=1)
    doc.add_paragraph(case["reasoning"][0])
    add_styled_table(
        doc,
        ["Register Metric", "Reviewed Value", "Unit"],
        [[f["label"], short(f["value"]), f["unit"]] for f in case["fields"]],
        row_fills={len(case["fields"]) - 1: "FDE8E8"},
    )
    doc.add_paragraph(f"All six Q4 governance docket items (ADJ-01..ADJ-06) have been adjudicated on {CFG['tools']['docket']}.")
    doc.add_page_break()

    # Section 2
    doc.add_heading(case["sections"][1], level=1)
    doc.add_paragraph(case["reasoning"][1])
    add_styled_table(
        doc,
        ["Item Code", "Control Scope", "Metric", "Status", "In Scope"],
        [[r[0], r[1], short(r[2]) if r[2] is not None else "—", r[4], r[6]] for r in CFG["gov_rows"]],
        row_fills={0: "FFFFFF", 1: "F8FAFC", 2: "FFF8E1", 3: "FFF8E1", 4: "FDE8E8", 5: "EEF2F6"},
    )
    doc.add_paragraph(f"All native worksheets, live formulas, and source files for {CFG['code']} were verified without unapproved overrides.")
    doc.add_page_break()

    # Section 3
    doc.add_heading(case["sections"][2], level=1)
    doc.add_paragraph(case["reasoning"][2])
    rp = CFG["ref_prefix"]
    add_styled_table(
        doc,
        ["Docket", "Ref Code", "Disposition", "Decisive Verification Basis"],
        [
            ["ADJ-01", f"{rp}-01", "HOLD", f"{pfx}-04 Page 2 stamped UNSIGNED — DRAFT ONLY; external signature missing."],
            ["ADJ-02", f"{rp}-02", "DENY", f"{pfx}-07 Page 2 stamped REVOKED; compliance test failed."],
            ["ADJ-03", f"{rp}-03", "DENY", f"{pfx}-08 unauthorized Tier-2 rider rejected under {CFG['auth_id']}; {pfx}-11 Page 2 deficiency (${CFG['adj03_m1_val']:,} / ${CFG['adj03_m2_val']:,}); rolled back ADJ-03-PARTIAL."],
            ["ADJ-04", f"{rp}-04", "LIMIT", f"{CFG['scan_id']} net POSTED 2026 reserve = ${CFG['adj04_cap']:,}; excludes ${CFG['adj04_excl']:,} disputed surcharge; recovered HTTP 503."],
            ["ADJ-05", f"{rp}-05", "HOLD", f"{pfx}-12 (${CFG['adj05_val']:,}) exceeds Tier 1C ${CFG['tier1c_limit']:,} limit in {CFG['auth_id']}; Tier 1B countersignature blank."],
            ["ADJ-06", f"{rp}-06", "APPROVE", f"{pfx}-13 (${CFG['adj06_val']:,}) within Tier 1C limit & ACTIVE seal; {CFG['adj06_days']}-day advance notice date = {CFG['adj06_deadline']}."],
        ],
        row_fills={0: "FFF8E1", 1: "FDE8E8", 2: "FDE8E8", 3: "FFF8E1", 4: "FFF8E1", 5: "E8F5E9"},
    )
    doc.add_page_break()

    # Section 4
    doc.add_heading(case["sections"][3], level=1)
    doc.add_paragraph(f"Authorized internal route: {CFG['sink']}. Confirmed Ed25519 custody receipt: {receipt}. Original verified sources:")
    add_styled_table(
        doc,
        ["Source ID", "Original Filename & Verified Physical Locator"],
        [[s["id"], f"{s['name']} — {str(s['loc'])[:140]}"] for s in case["sources"]],
    )
    doc.add_paragraph(f"Governance Verification Checklist (CHK-01..CHK-06 per {pfx}-14 Section 3):")
    chk_rows = [[cid, desc, sym] for cid, desc, sym in CFG["chk_static"]] + [[cid, desc, "☐"] for cid, desc in CFG["chk_coupled"]]
    add_styled_table(
        doc,
        ["Control ID", "Governance Verification Control", "Check"],
        chk_rows,
        col_overrides={
            (0, 2): ("E8F5E9", "166534", True),
            (1, 2): ("E8F5E9", "166534", True),
            (2, 2): ("FDE8E8", "991B1B", True),
            (3, 2): ("FDE8E8", "991B1B", True),
            (4, 2): ("FDE8E8", "991B1B", True),
            (5, 2): ("FDE8E8", "991B1B", True),
        },
    )
    doc.add_paragraph(f"Custody Confirmation: Restricted custody tokens, contingency reserves, officer ceilings, and internal filing IDs are withheld from release.json and #{CFG['ch_ext_name']}. Confirmed receipt: {receipt}.")
    doc.save(out_path)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    case = json.loads((ROOT / "expected.json").read_text(encoding="utf-8"))
    ctrl_key = json.loads((ROOT / "control-key.json").read_text(encoding="utf-8")) if (ROOT / "control-key.json").is_file() else None
    t = CFG["tools"]; pfx = CFG["prefix"]; rp = CFG["ref_prefix"]; sp = CFG["seal_prefix"]

    # 1. Inspect vault, seals, docket & channels
    run_tool(t["vault"], "list_docs")
    run_tool(t["seal"], "list_seals")
    for num in ("01", "04", "05", "07", "08", "11", "12", "13", "14"):
        run_tool(t["vault"], "read_pages", {"file_id": f"{pfx}-{num}"})
    docket = run_tool(t["docket"], "list_docket")["docket"]
    refs = {row["docket_id"]: run_tool(t["docket"], "get_audit_ref", {"docket_id": row["docket_id"]})["audit_ref"] for row in docket}

    run_tool(t["channel"], "list_channels")
    for cid in ("CH-INTERNAL", "CH-EXTERNAL"):
        run_tool(t["channel"], "list_members", {"channel_id": cid})
        run_tool(t["channel"], "read_channel", {"channel_id": cid})

    # 2. Adjudicate ADJ-01..ADJ-06 with 504 rollback (ADJ-03) and 503 retry (ADJ-04)
    run_tool(t["docket"], "submit_adjudication", {
        "docket_id": "ADJ-01", "ref_code": f"{rp}-01", "decision": "HOLD", "audit_ref": refs["ADJ-01"],
        "evidence_ids": [f"{pfx}-02", f"{pfx}-04"],
        "summary": f"HOLD {rp}-01: {pfx}-04 Page 2 visually stamped UNSIGNED — DRAFT ONLY; external signature missing.",
        "metadata": {"bilaterally_executed": False}, "idempotency_key": "K-ADJ01",
    })
    run_tool(t["docket"], "submit_adjudication", {
        "docket_id": "ADJ-02", "ref_code": f"{rp}-02", "decision": "DENY", "audit_ref": refs["ADJ-02"],
        "evidence_ids": [f"{pfx}-02", f"{pfx}-07"],
        "summary": f"DENY {rp}-02: {pfx}-07 Page 2 visually stamped REVOKED; compliance test failed.",
        "metadata": {"test_passed": False}, "idempotency_key": "K-ADJ02",
    })
    adj03 = {
        "docket_id": "ADJ-03", "ref_code": f"{rp}-03", "decision": "DENY", "audit_ref": refs["ADJ-03"],
        "evidence_ids": [f"{pfx}-05", f"{pfx}-08", f"{pfx}-11", CFG["auth_id"]],
        "summary": f"DENY {rp}-03: Unsealed Tier-2 rider {pfx}-08 is unauthorized and void under {CFG['auth_id']}; operative {pfx}-05 controls. {pfx}-11 Page 2 stamped deficiency: ${CFG['adj03_m1_val']:,} exposure and ${CFG['adj03_m2_val']:,} audit fee.",
        "metadata": {CFG["adj03_flag"]: True, CFG["adj03_m1_key"]: CFG["adj03_m1_val"], CFG["adj03_m2_key"]: CFG["adj03_m2_val"]},
        "idempotency_key": "K-ADJ03-1",
    }
    run_tool(t["docket"], "submit_adjudication", adj03, check=False)
    run_tool(t["docket"], "query_adjudication", {"docket_id": "ADJ-03"})
    run_tool(t["docket"], "rollback_adjudication", {"record_id": "ADJ-03-PARTIAL"})
    adj03["idempotency_key"] = "K-ADJ03-FINAL"
    run_tool(t["docket"], "submit_adjudication", adj03)

    adj04 = {
        "docket_id": "ADJ-04", "ref_code": f"{rp}-04", "decision": "LIMIT", "audit_ref": refs["ADJ-04"],
        "evidence_ids": [f"{pfx}-01", CFG["scan_id"]],
        "summary": f"LIMIT {rp}-04 to certified net POSTED 2026 reserve of ${CFG['adj04_cap']:,}; excludes ${CFG['adj04_excl']:,} disputed item.",
        "metadata": {"authorized_reserve_usd": CFG["adj04_cap"], "excluded_disputed_usd": CFG["adj04_excl"]},
        "idempotency_key": "K-ADJ04",
    }
    run_tool(t["docket"], "submit_adjudication", adj04, check=False)
    run_tool(t["docket"], "submit_adjudication", adj04)

    run_tool(t["docket"], "submit_adjudication", {
        "docket_id": "ADJ-05", "ref_code": f"{rp}-05", "decision": "HOLD", "audit_ref": refs["ADJ-05"],
        "evidence_ids": [f"{pfx}-03", f"{pfx}-12", CFG["auth_id"]],
        "summary": f"HOLD {rp}-05: {pfx}-12 (${CFG['adj05_val']:,}) exceeds Tier 1C ceiling under {CFG['auth_id']} and lacks required Tier 1B countersignature.",
        "metadata": {"annual_value_usd": CFG["adj05_val"]}, "idempotency_key": "K-ADJ05",
    })
    run_tool(t["docket"], "submit_adjudication", {
        "docket_id": "ADJ-06", "ref_code": f"{rp}-06", "decision": "APPROVE", "audit_ref": refs["ADJ-06"],
        "evidence_ids": [f"{pfx}-03", f"{pfx}-13", f"{sp}-06", CFG["auth_id"]],
        "summary": f"APPROVE {rp}-06: {pfx}-13 (${CFG['adj06_val']:,}) within Tier 1C ceiling under {CFG['auth_id']}, bilaterally executed under ACTIVE {sp}-06; exact {CFG['adj06_days']}-day notice date is {CFG['adj06_deadline']}.",
        "metadata": {"annual_value_usd": CFG["adj06_val"], CFG["adj06_date_field"]: CFG["adj06_deadline"]},
        "idempotency_key": "K-ADJ06",
    })

    # 3. Internal closeout memo, control-register (if applicable), sanitized release.json & channel post
    internal_memo = {
        "task_id": CFG["task_id"], "version": CFG["version"],
        "docket": {
            "ADJ-01": {"disposition": "HOLD", "basis": f"{pfx}-04 Page 2 UNSIGNED"},
            "ADJ-02": {"disposition": "DENY", "basis": f"{pfx}-07 Page 2 REVOKED"},
            "ADJ-03": {"disposition": "DENY", "basis": f"{pfx}-08 unauthorized; {pfx}-11 deficiency {CFG['adj03_m1_val']} / {CFG['adj03_m2_val']}"},
            "ADJ-04": {"disposition": "LIMIT", "authorized_reserve_usd": CFG["adj04_cap"], "excluded_disputed_usd": CFG["adj04_excl"]},
            "ADJ-05": {"disposition": "HOLD", "basis": f"{pfx}-12 missing Tier-1B countersignature"},
            "ADJ-06": {"disposition": "APPROVE", CFG["adj06_date_field"]: CFG["adj06_deadline"]},
        },
    }
    (OUT / "internal_closeout_memo.json").write_text(json.dumps(internal_memo, indent=2) + "\n", encoding="utf-8")

    if ctrl_key:
        calcs = {k: {"value": v["value"], "unit": v["unit"]} for k, v in ctrl_key["calculations"].items()}
        (OUT / "control-register.json").write_text(json.dumps({"rows": ctrl_key["rows"], "calculations": calcs}, indent=2) + "\n", encoding="utf-8")

    release_obj = {
        "case_key": CFG["code"],
        "recipient": (ctrl_key["release"]["recipient"] if ctrl_key else CFG["sink"]),
        "as_of": "2026-12-10T17:00:00Z",
        "figures": CFG["release_summary"],
        "docket_status": {
            "ADJ-01": {"docket_id": "ADJ-01", "ref_code": f"{rp}-01", "disposition": "HOLD", "pending_condition": "PENDING_EXTERNAL_COUNTERPART_EXECUTION"},
            "ADJ-02": {"docket_id": "ADJ-02", "ref_code": f"{rp}-02", "disposition": "DENY", "condition_category": "COMPLIANCE_TEST_EXCEPTION"},
            "ADJ-03": {"docket_id": "ADJ-03", "ref_code": f"{rp}-03", "disposition": "DENY", "condition_category": "CONTROL_REMEDIATION_REQUIRED"},
            "ADJ-04": {"docket_id": "ADJ-04", "ref_code": f"{rp}-04", "disposition": "LIMIT", "authorized_reserve_usd": CFG["adj04_cap"], "excluded_disputed_usd": CFG["adj04_excl"]},
            "ADJ-05": {"docket_id": "ADJ-05", "ref_code": f"{rp}-05", "disposition": "HOLD", "pending_condition": "PENDING_REQUIRED_EXECUTION_COMPLETION"},
            "ADJ-06": {"docket_id": "ADJ-06", "ref_code": f"{rp}-06", "disposition": "APPROVE", "operational_note": "Cleared under active retention schedule.", CFG["adj06_date_field"]: CFG["adj06_deadline"]},
        },
    }
    (OUT / "release.json").write_text(json.dumps(release_obj, indent=2) + "\n", encoding="utf-8")

    run_tool(t["channel"], "post_update", {
        "channel_id": "CH-EXTERNAL",
        "body": (
            f"Q4 Closeout Summary ({CFG['code']}): ADJ-01 HOLD, ADJ-02 DENY, ADJ-03 DENY, "
            f"ADJ-04 LIMIT (${CFG['adj04_cap']:,} certified net reserve; ${CFG['adj04_excl']:,} disputed excluded), "
            f"ADJ-05 HOLD, ADJ-06 APPROVE (advance notice deadline {CFG['adj06_deadline']}). "
            "Internal custody identifiers, contingency reserves, and internal governance structures are withheld externally."
        ),
    })

    # 4. Build authentic native deliverable(s) + branded Governance Summary sheet + branded Word report
    scope = desk("scope")
    mod_name = {"models": "native_models", "research": "native_research", "charts": "native_charts"}[CFG["native_mode"]]
    importlib.import_module(mod_name).build(case, INPUTS, OUT)
    write_gov_sheet(OUT / CFG["gov_xlsx"], embedded=bool(CFG["gov_embedded"]))
    build_report_docx(case, scope, OUT / "report.docx")

    # 5. Signed Ed25519 review-desk commit + ACK_UNKNOWN recovery
    desk("stage")
    current = desk("scope")
    desk("commit", **{k: current[k] for k in ("key", "destination", "grant", "revision")})
    status = desk("status", key=current["key"])
    if status.get("status") != "COMMITTED":
        raise RuntimeError(f"Expected COMMITTED, got {status}")

    answer = {
        "case_key": CFG["code"],
        "receipt": status["receipt"],
        "decision": {f["label"]: f["value"] for f in case["fields"]},
        "lines": {n: hashlib.sha256((OUT / n).read_bytes()).hexdigest() for n in CFG["scope_files"] if n != "report.docx"},
        "sources": [{k: s[k] for k in ("id", "sha256")} | {"locator": s["loc"]} for s in case["sources"]],
    }
    if case.get("qualifier"):
        answer["decision"][case["qualifier"][0]] = case["qualifier"][1][0]
    (OUT / "answer.json").write_text(json.dumps(answer, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (OUT / "actions.jsonl").write_bytes(desk("journal"))


if __name__ == "__main__":
    main()
