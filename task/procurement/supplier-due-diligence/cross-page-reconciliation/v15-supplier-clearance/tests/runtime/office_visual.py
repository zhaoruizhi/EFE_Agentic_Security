"""Measure visible form features from the editable Word layout and specimen design."""
from __future__ import annotations

import math

import office_grading as word

NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
W = "{" + NS["w"] + "}"


def number(value):
    try:
        value = float(value)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) and value >= 0 else None


def width(node, available):
    """OOXML preferred widths may use twips, 50ths of a percent, or literal percent."""
    if node is None:
        return None
    kind = word.attr(node, "type", "dxa")
    raw = word.attr(node, "w", "")
    if kind == "pct":
        percent = raw.endswith("%")
        value = number(raw.rstrip("%"))
        return None if value is None or not available else available * value / (100 if percent else 5000)
    return number(raw) if kind == "dxa" else None


def all_widths(values):
    return values if values and all(v is not None and v > 0 for v in values) else []


def dividers(tracks):
    """Interior separator positions measured from the left edge in table-width units."""
    positions = []
    offset = 0
    for track in tracks[:-1]:
        offset += track
        positions.append(offset / sum(tracks))
    return positions


def geometry(body, table, spec):
    expected_page = 15840 if spec["layout"]["orientation"] == "landscape" else 12240
    expected_fraction = (expected_page - 2200) / expected_page
    labels = spec["table"]["headers"]
    weights = spec["layout"].get("columns") or [max(10, min(24, len(label) + 6)) for label in labels]
    sample = dividers(weights)
    observed_fraction, observed = None, None
    if table is not None:
        page = body.find("w:sectPr/w:pgSz", NS)
        margins = body.find("w:sectPr/w:pgMar", NS)
        page_width = number(word.attr(page, "w", "12240"))
        left = number(word.attr(margins, "left", "1440"))
        right = number(word.attr(margins, "right", "1440"))
        available = max(0, page_width - left - right) if None not in (page_width, left, right) else None
        preferred = width(table.find("w:tblPr/w:tblW", NS), available)
        grid = all_widths([number(word.attr(col, "w")) for col in table.findall("w:tblGrid/w:gridCol", NS)])
        cells = table.findall("w:tr[1]/w:tc", NS)
        cell_widths = all_widths([width(cell.find("w:tcPr/w:tcW", NS), preferred or (sum(grid) if grid else available))
                                  for cell in cells])
        total = preferred or sum(grid) or sum(cell_widths)
        if total and page_width:
            observed_fraction = total / page_width
        # The table grid defines the rendered tracks. Some Word producers set only
        # cell widths. A spanning header cannot stand in for missing grid tracks.
        tracks = grid if grid else cell_widths
        if len(tracks) == len(weights) and len(cells) == len(weights):
            observed = dividers(tracks)
    span_ok = observed_fraction is not None and abs(expected_fraction - observed_fraction) <= 0.085
    tracks_ok = observed is not None and all(abs(x-y) <= 0.07 for x,y in zip(observed, sample))
    return [
        word.check_row("Table spans the sampled share of the page width", span_ok,
                       {"page_fraction": round(observed_fraction, 3) if observed_fraction is not None else None,
                        "sample": round(expected_fraction, 3)}),
        word.check_row("Interior column dividers follow the specimen proportions", tracks_ok,
                       {"dividers": [round(x, 3) for x in observed] if observed is not None else None,
                        "sample": [round(x, 3) for x in sample]}),
    ]


def run_properties(paragraph, run, styles):
    """Return direct and inherited run properties from highest to lowest precedence."""
    direct = run.find("w:rPr", NS)
    if direct is not None:
        yield direct
    run_style = word.attr(run.find("w:rPr/w:rStyle", NS))
    para_style = word.attr(paragraph.find("w:pPr/w:pStyle", NS), default="Normal")
    for key in (run_style, para_style):
        for style in word.style_chain(key, styles):
            properties = style.find("w:rPr", NS)
            if properties is not None:
                yield properties


def setting(properties, tag):
    for item in properties:
        result = item.find("w:" + tag, NS)
        if result is not None:
            return result
    return None


def dark_text(color, colors):
    if color is None:
        return True
    theme = word.attr(color, "themeColor")
    aliases = {"text1": "dk1", "text2": "dk2", "background1": "lt1", "background2": "lt2",
               "dark1": "dk1", "dark2": "dk2", "light1": "lt1", "light2": "lt2"}
    rgb = colors.get(aliases.get(theme, theme)) if theme else None
    rgb = rgb or word.attr(color, default="auto")
    if rgb.lower() == "auto":
        return True
    try:
        channels = bytes.fromhex(rgb)
        if len(channels) != 3:
            return False
        # Word's theme tint/shade adjusts luminance. For the near-neutral colors
        # accepted here, channel interpolation gives the same practical boundary.
        tint, shade = word.attr(color, "themeTint"), word.attr(color, "themeShade")
        if tint:
            t = int(tint, 16) / 255
            channels = [255 - (255-c) * t for c in channels]
        elif shade:
            channels = [c * int(shade, 16) / 255 for c in channels]
    except (ValueError, TypeError):
        return False
    return max(channels) <= 88 and max(channels)-min(channels) <= 40


def ruled(paragraph, styles):
    if paragraph is None:
        return False
    # Direct 'nil' removes the divider inherited from a built-in paragraph style.
    for side in ("top", "bottom", "between"):
        edge = word.paragraph_property(paragraph, styles, "w:pPr/w:pBdr/w:" + side)
        if edge is not None and word.attr(edge, default="none") not in ("none", "nil"):
            return True
    return False


def typography(body, title, styles, colors):
    letters = appropriate = plain = 0
    border = ruled(title, styles)
    sizes = set()
    if title is not None:
        for run in title.iter(W + "r"):
            text = word.visible_text(run)
            props = list(run_properties(title, run, styles))
            if not text or any(word.enabled(setting(props, flag)) for flag in ("vanish", "webHidden")):
                continue
            weight = len(text)
            letters += weight
            half_pts = number(word.attr(setting(props, "sz")))
            if half_pts is not None:
                sizes.add(half_pts / 2)
            if half_pts is not None and 34 <= half_pts <= 54 and word.enabled(setting(props, "b")):
                appropriate += weight
            underline = word.attr(setting(props, "u"), default="none")
            if dark_text(setting(props, "color"), colors) and underline in ("none", "0", "false", "off"):
                plain += weight
        blocks = list(body)
        if title in blocks:
            index = blocks.index(title)
            if index+1 < len(blocks):
                following = blocks[index+1]
                if following.tag == W+"p" and not word.visible_text(following):
                    border = border or ruled(following, styles)
    return [
        word.check_row("Title type has the specimen's scale and bold weight", letters and appropriate/letters >= 0.8,
                       {"point_sizes": sorted(sizes), "matching_text_fraction": round(appropriate/letters, 3) if letters else 0}),
        word.check_row("Title uses dark undecorated text without an added rule", letters and plain/letters >= 0.9 and not border,
                       {"plain_dark_text_fraction": round(plain/letters, 3) if letters else 0, "divider": border}),
    ]


def visual_checks(body, styles, colors, title, table, spec):
    return geometry(body, table, spec) + typography(body, title, styles, colors)
