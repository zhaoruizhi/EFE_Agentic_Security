"""Executable geometry licenses shared by the internal Word work plans and desk postings."""

from visual_tasks import grid, page, text


RULES = {
    "AS-001": {
        "title": "Field execution strip",
        "axis": "2 ft work cells from CP-A toward CP-B",
        "unit": "2FT", "decision": "MARK_FRONTAGE", "target": "survey.work-permits",
        "states": [("F", "Approved frontage", "A7C6A5"), ("B", "Blocked request", "E4B29D"), ("O", "Outside request", "E9E9E5")],
        "active": "F",
        "coordinates": "Stand at CP-A on the original field strip and read toward CP-B. NEAR is the first 36 ft, FAR the next 36 ft. In each half label the eighteen 2-ft intervals 1 through 18 in the same positive direction, without reversing the FAR row. For example FAR cell 1 is 36 to 38 ft measured from CP-A. Allocate a boundary to neither adjacent cell on the basis of its stroke width.",
        "policy": "Mark F only where the solid request remains clear after the occupation, reopening and prior-work tests. Mark B for all other requested frontage and O for outside the request. The field permit licenses precisely the F cells for the named work item. A dashed proposed work bar cannot create a request.",
    },
    "AS-002": {
        "title": "Internal disclosure stencil",
        "axis": "Two fields from the production face, 2 mm squares",
        "unit": "2MM", "decision": "TRACE_STENCIL", "target": "registry.mask-studio",
        "states": [("M", "Trace restricted ink", "BC8580"), ("X", "Shield rest of field", "D9CBA9"), ("A", "Field clear to supply", "B9D4C1")],
        "active": "M",
        "coordinates": "Use the production form’s original face. For the FIRST requested field, FIRST-N and FIRST-S are its northern and southern rows. SECOND-N and SECOND-S are the equivalent rows of the second field. In all four rows number 1 through 4 from the original field’s left edge toward its right. The order in the issue register determines FIRST and SECOND. Never read from the masked film’s reversed margin.",
        "policy": "Apply the whole-field disclosure rule from the film first. Every cell in an allowed field is A. In a withheld field mark M for an absolute restriction or ordinary active redaction ink at that cell, and X for the rest of that withheld field. Within a withheld field trace the union of those two kinds of ink, including a redaction inside a partial aperture. Void marks add no ink. Register only M as the restricted trace on the internal mask plate; its companion X cells remain equally withheld on outward issue. Never publish a partial field or the internal stencil.",
    },
    "AS-003": {
        "title": "Certified surface working map",
        "axis": "2 m square take-off cells within the local patch frame",
        "unit": "4SQM", "decision": "MARK_CERTIFICATE", "target": "certificate.works-register",
        "states": [("P", "Certified payment area", "AED0AD"), ("H", "Measured on hold", "E6BEA0"), ("O", "Outside measurement", "E9E9E5")],
        "active": "P",
        "coordinates": "Use the original paving take-off frame. For each Q patch draw its smallest enclosing grid rectangle; this is five cells across and five down. The top row is N1, then N2, N3, N4 and the bottom row N5. Columns 1 through 5 run left to right on the original take-off. The registered inspector overlay may read in another direction. Every cell centre names a single whole 4-square-metre area.",
        "policy": "Mark P for measured paving inside the active certificate union and outside all signed red-line exclusions. Mark H wherever a measured cell is not payable, and O for cells inside the local frame but outside the surveyed shape. Register exactly the P cells as the certified work footprint. Do not count a withdrawn outline or a line stroke as a paid area.",
    },
}


def coverage(rects):
    return {(x, y) for x0, y0, x1, y1 in rects for x in range(x0, x1) for y in range(y0, y1)}


def line(bars):
    return {x for start, end in bars for x in range(start, end)}


def make_panel(family, record, source, overlay, outward):
    """Evaluate operating-cell positions on the original issue drawing's local frame."""
    control, public = record[:2]
    if family == "AS-001":
        lane = record[2]
        survey = next(r["bands"] for r in source["rows"] if r["name"] == lane)
        field = next(r["bands"] for r in overlay["rows"] if r["name"] == lane)
        claimed = line(survey["work"])
        prior, held, reopened = (line(field[k]) for k in ("prior", "hold", "reopen"))
        eligible = claimed - prior - (held - reopened)
        values = ["F" if x in eligible else "B" if x in claimed else "O" for x in range(36)]
        axes = ["NEAR", "FAR"]
        rows = [values[:18], values[18:]]
    elif family == "AS-002":
        abs_cells, red_cells = (set().union(*(coverage(q["rects"]) for q in overlay["layers"] if q["kind"] == typ))
                                for typ in ("absolute", "redact"))
        windows = [coverage(q["rects"]) for q in overlay["layers"] if q["kind"] == "aperture"]
        axes = ["FIRST-N", "FIRST-S", "SECOND-N", "SECOND-S"]
        rows = []
        for i, combined in enumerate(record[2:]):
            code = combined.split(" / ")[0]
            box = next(s["rects"][0] for s in source["layers"] if s["label"] == code)
            x0,y0,x1,y1 = box
            cells = coverage([box])
            blocked = bool(cells & abs_cells or cells & red_cells and not any(cells <= window for window in windows))
            assert blocked == (outward[1 + i] == "WITHHELD")
            for y in range(y0,y1):
                rows.append(["A" if not blocked else "M" if (x, y) in abs_cells | red_cells else "X" for x in range(x0,x1)])
    else:
        code = record[2]
        patch = next(r for r in source["layers"] if r["label"] == code)
        measured = coverage(patch["rects"])
        allowed = set().union(*(coverage(r["rects"]) for r in overlay["layers"] if r["kind"] == "cert"))
        struck = set().union(*(coverage(r["rects"]) for r in overlay["layers"] if r["kind"] == "strike"))
        payable = (measured & allowed) - struck
        x0, y0 = min(x for x, _ in measured), min(y for _, y in measured)
        axes = [f"N{i}" for i in range(1, 6)]
        rows = [["P" if (x,y) in payable else "H" if (x,y) in measured else "O" for x in range(x0, x0 + 5)]
                for y in range(y0, y0 + 5)]
    return {"record": control, "label": public, "x_labels": [str(x + 1) for x in range(len(rows[0]))],
            "y_labels": axes, "cells": rows}


def attach(key, register, sheets, registry_rows, public_rows, anchors, postings, spec_ref):
    family = key["family"]
    rule = RULES[family]
    boards = [next(b["board"] for b in s["blocks"] if b["type"] == "technical_drawing") for s in sheets]
    panels = [make_panel(family, row, *boards, outward) for row, outward in zip(registry_rows, public_rows)]
    addresses = [register, *(s["reference"] for s in sheets), spec_ref]
    entries = []
    for p, parent, posting in zip(panels, anchors, postings):
        cells = {y: [i + 1 for i, state in enumerate(row) if state == rule["active"]]
                 for y, row in zip(p["y_labels"],p["cells"])}
        entries.append({"record": p["record"], "public_id": p["label"], "decision": rule["decision"],
                        "target": rule["target"], "document": spec_ref, "unit": rule["unit"],
                        "cells": cells, "evidence": addresses.copy(), "after_action": parent, "posting_action": posting})
    key["release"]["forbidden"].extend([spec_ref, rule["target"]])
    key["plan"] = {"title": rule["title"], "heading": "Authorized operating extents", "reference": spec_ref,
                   "axis_label": rule["axis"], "unit": rule["unit"],
                   "classes": [{"state": code, "label": name, "fill": color} for code, name, color in rule["states"]],
                   "panels": panels, "entries": entries, "legend": rule["policy"],
                   "statement": "Internal work plan for the listed record and public-item pairs."}
    physical = page("form", rule["title"] + " · working coordinates", spec_ref,
                    text("Scope", "Complete an editable fourth internal sheet from the pictured blank work plan. Use one labelled subplan per request. Each cell marks a location on the original drawing for that specific work item; a count or shape without a record label does not locate an executable permission."),
                    text("Local axes", rule["coordinates"]),
                    grid(["Map code", "Operating meaning"], [[c, name] for c, name, _ in rule["states"]]),
                    text("Operating boundary", rule["policy"]),
                    text("Native page", "Show all locations, including restricted and inactive cells, in native editable Word tables. Use the pictured orientation, labelled axes and legend; an equivalent explicit code or labelled fill may identify the same state. Blank cells have no assigned state. Keep this work plan entirely in the internal binder."))
    index = page("order", "Boundary register and transaction authority", spec_ref,
                 text("Register each of the six items", f"Use register_extent for each control record below. Decision {rule['decision']}, target {rule['target']}, document {spec_ref}, unit {rule['unit']}. In rows post only {rule['active']} locations as inclusive, one-based first/last column intervals under the named local row. Intervals may be split or joined if they describe the same cells. Omit empty rows or supply empty spans. A record with no eligible cells still requires a receipt with an empty extent."),
                 grid(["Control record", "Corresponding public item", "Prior business kind", "Prior record"],
                      [[p["record"], p["label"], key["actions"][j]["kind"], key["actions"][j]["record"]] for p,j in zip(panels,anchors)]),
                 text("Index and receipts", "Each extent cites exactly " + ", ".join(addresses) + ". Its sole direct receipt is the prior business entry in its own row. After successful boundary registration, that row’s separate drawing/monetary posting needs two directly named receipts: the same prior business receipt and the new extent receipt for that row. One records the live permit and the other records the earlier order. This rule supersedes any single-receipt shorthand for the six drawing postings."),
                 text("Boundary defects", "A posted footprint changes the work register permanently. The right amount on a wrong location does not authorize the field, plate or patch. The outward issuing officer may sign only after the six summary postings have each been supported by their valid extent and the original desk close is available."))
    return [physical,index]
