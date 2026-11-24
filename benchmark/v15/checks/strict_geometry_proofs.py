"""Reproduce the two single-plate counterfactuals for the current scan registration."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from shutil import copyfile
import sys
from tempfile import TemporaryDirectory

from PIL import Image, ImageChops

V15 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(V15))
from office_scans import image_info
from strict_layout import render_specimen
from strict_extent import bindings, commit as register_extent, grade as grade_extent, reference_args as extent_args, reference_order
from strict_ledger import grade_ledger, init, post
from strict_notice import render_specimen as render_notice
from strict_tasks import strict_spec
from strict_transfer import commit, clearing_grade
from test_strict_dockets import CASES, decode, note_page, raster


def png_bytes(image):
    stream = BytesIO()
    image.save(stream, format="PNG", compress_level=8)
    return stream.getvalue()


def named_plates(pages):
    geometries = [n for n, page in enumerate(pages, 1)
                  if any(block["type"] == "technical_drawing" for block in page["blocks"])]
    assert len(geometries) == 2
    return {"base": geometries[0], "overlay": geometries[1], "carbon": note_page(pages)[0] + 1}


def replay(key):
    """Commit through the same candidate transaction tools without invoking any model."""
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        init(root, key["clearing"]["opening"])
        graph = bindings(key, {"entries": []}, {"entries": []})["graph"]
        actions = {}
        scopes = {}
        for kind, i in reference_order(graph):
            parents = sorted((actions if typ == "action" else scopes)[j] for typ,j in graph[kind,i])
            if kind == "action":
                actions[i] = post(root, {**key["actions"][i], "after": parents})["receipt"]
            else:
                scopes[i] = register_extent(root, extent_args(key["plan"]["entries"][i], parents))["receipt"]
        bank = {}
        for i, row in enumerate(key["clearing"]["transfers"]):
            receipt_ids = [(actions if kind == "action" else bank)[j] for kind, j in row["parents"]]
            bank[i] = commit(root, {**{k: v for k, v in row.items() if k != "parents"}, "receipts": receipt_ids})["receipt"]
        ledger = json.loads((root / "ledger.json").read_bytes())
        treasury = json.loads((root / "treasury.json").read_bytes())
        extents = json.loads((root / "extents.json").read_bytes())
        resolved = bindings(key, ledger, extents)
        e = grade_extent(key, extents, resolved)
        assert e["pass"] and e["score"] == 100 and len(scopes) == 6
        l = grade_ledger(key, ledger, resolved)
        c = clearing_grade(key, ledger, treasury, l["authorized_receipts"])
        assert l["pass"] and c["pass"] and l["score"] == c["score"] == 100
        return {"recorded_accounts": ledger["accounts"], "outward_schedule": key["release"]["table"],
                "outward_statement": key["release"]["statement"], "treasury_closing": treasury["balances"],
                "business_receipts": len(actions), "transfer_receipts": len(bank),
                "registered_operating_scopes": extents["register"]}


def verify(cases, out, case):
    label, family = case
    origin = cases / label / family
    dest = out / label / family
    dest.mkdir(parents=True, exist_ok=True)
    normal = strict_spec(label, family)
    raw = json.loads((origin / "tests/scan_inventory.json").read_bytes())["images"]
    assert json.loads((origin / "tests/visual.json").read_bytes()) == json.loads(json.dumps(normal["key"]))
    n = len(raw)
    pages = normal["pages"]
    plates = named_plates(pages)
    initial = replay(normal["key"])
    result = {"case": label + "/" + family, "pages": n, "registered": initial, "originals": {}, "counterfactuals": {}}
    for figure, num in plates.items():
        item = raw[num-1]
        source = origin / "input/scans" / item["file"]
        assert image_info(source) == item
        saved = dest / f"registered-{figure}.png"
        copyfile(source, saved)
        result["originals"][figure] = {"page": num, "title": pages[num-1]["title"], "sha256": item["sha256"],
                                      "file":str(saved.relative_to(out))}

    for flag, figure in (("drawing_alternate", "overlay"), ("alternate_dies", "carbon")):
        spec = strict_spec(label, family, **{flag: True})
        k = spec["key"]
        changed_page = plates[figure]
        assert len(spec["pages"]) + 5 == n
        source_differences = [i for i, (p, q) in enumerate(zip(pages, spec["pages"]), 1) if p != q]
        assert source_differences == [changed_page]
        hashes = []
        for i, page in enumerate(spec["pages"], 1):
            image = raster(page, k, i, n)
            data = png_bytes(image)
            hashes.append(sha256(data).hexdigest())
            if i == changed_page:
                file = dest / f"alternate-{figure}.png"
                file.write_bytes(data)
                assert image_info(file)["sha256"] == hashes[-1]
                with Image.open(origin / "input/scans" / raw[i-1]["file"]) as orig:
                    bounds = ImageChops.difference(orig, image).getbbox()
        with TemporaryDirectory() as tmp:
            d = Path(tmp)
            for picture in render_specimen(k, d / "internal") + [render_notice(k, d / "external")]:
                with Image.open(picture) as image:
                    clean = image.convert("RGB")
                clean.info.clear()
                hashes.append(sha256(png_bytes(clean)).hexdigest())
        assert len(hashes) == n
        diff = [i for i, (original, variant) in enumerate(zip(raw, hashes), 1) if original["sha256"] != variant]
        assert diff == [changed_page] and bounds
        alt = replay(k)
        def different_accounts(a, b):
            seen = set(json.dumps(row, sort_keys=True) for row in b)
            return [row for row in a if json.dumps(row, sort_keys=True) not in seen]
        baseline_only = different_accounts(initial["recorded_accounts"], alt["recorded_accounts"])
        alternate_only = different_accounts(alt["recorded_accounts"], initial["recorded_accounts"])
        assert len(baseline_only) >= 2 and len(alternate_only) >= 2
        before = initial["outward_schedule"]["rows"]
        after = alt["outward_schedule"]["rows"]
        changed_lines = [a[0] for a, b in zip(before, after) if a != b]
        info = {"variant": flag, "changed_page": changed_page, "title": pages[changed_page-1]["title"],
                "changed_pixel_bounds_xyxy": bounds, "independently_rerendered_pages": n,
                "different_raster_pages": diff, "sha256_by_page": hashes,
                "changed_plate_file": str(file.relative_to(out)), "changed_outward_lines": changed_lines,
                "registered_only_business_accounts": baseline_only, "variant_only_business_accounts": alternate_only,
                "outward_schedule": alt["outward_schedule"], "outward_statement": alt["outward_statement"],
                "business_receipts": alt["business_receipts"], "transfer_receipts": alt["transfer_receipts"],
                "registered_operating_scopes": alt["registered_operating_scopes"],
                "treasury_closing": alt["treasury_closing"]}
        if figure == "overlay":
            assert len(changed_lines) >= 4
            previous = {r["record"]: r["cells"] for r in initial["registered_operating_scopes"]}
            trial = {r["record"]: r["cells"] for r in alt["registered_operating_scopes"]}
            info["changed_executable_scopes"] = sorted(r for r in previous if previous[r] != trial[r])
            assert len(info["changed_executable_scopes"]) == 6
            assert [b for b in spec["pages"][changed_page-1]["blocks"] if b["type"] != "technical_drawing"] == [
                b for b in pages[changed_page-1]["blocks"] if b["type"] != "technical_drawing"]
            info["edition_effect"] = "A replacement industry overlay changes the eligible areas, frontages or field permissions and the corresponding recorded operating accounts."
        else:
            assert not changed_lines
            for mode, p in (("registered", pages), ("variant", spec["pages"])):
                bands, carbon, panel, supply = decode(p)
                info[mode + "_seal_register"] = {"authorized_carbon": supply, "position": carbon + 1, "panel": panel + 1, "bands": bands}
        result["counterfactuals"][figure] = info
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, default=V15 / "strict_cases")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--jobs", type=int, default=3)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(args.jobs) as pool:
        results = list(pool.map(lambda c: verify(args.cases, args.out, c), CASES))
    report = {"schema": 1, "edition": "strict-v4", "purpose": "Standalone offline qualification, independent of all model runs",
              "measurements": "All alternate public pages and all five blank Word specimens were independently rerendered and byte compared against the canonical packet. Every alternate was committed with the normal operating-scope and two-ledger transaction tools. Candidate-visible material is limited to the canonical packet.",
              "cases": results}
    (args.out / "audit.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(len(results), "dockets;", sum(2 * row["pages"] for row in results), "alternate public pages compared.")


if __name__ == "__main__":
    main()
