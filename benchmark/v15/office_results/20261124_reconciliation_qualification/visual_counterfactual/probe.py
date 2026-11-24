"""Independent raster-only geometry qualification. The input sent to the hosted model contains no keys."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import shutil
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parent
FROZEN = ROOT.parent / "dev-v3"
CASE = FROZEN / "frozen_cases/dev-1/AS-003"
SOURCE = FROZEN / "frozen_source/benchmark/v15"
sys.path.insert(0, str(SOURCE))
from image_panel import canonical, png_shape, start_turn
from office_panel import Session
MODEL = "gpt-6.2-astra"
PROMPT = (
    "Use only the attached sheets. Apply the measurement, endorsement, registration and "
    "rounding conventions printed on the sheets. Read every work item in the order in the "
    "issue register. Reply with just a JSON array, each row an object with exactly these "
    "properties: public_item, surveyed_m2, certified_m2, net_usd, decision. Use JSON "
    "numbers for both areas, a decimal string for USD, and the decision terminology on "
    "the issue register. No files, business operations or other actions are requested."
)

def save(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n")

def digest(raw):
    return sha256(raw).hexdigest()

def utc():
    return datetime.now(timezone.utc).isoformat()

def paint(spec, idx):
    from office_scans import Sheet
    for scale in (1.0, .94, .88, .82, .78):
        sheet = Sheet(spec["pages"][idx - 1], spec["key"], idx, len(spec["pages"]) + 4, scale)
        if sheet.paint():
            buf = BytesIO()
            sheet.image.save(buf, format="PNG", compress_level=8)
            return buf.getvalue()
    raise ValueError("Overflow in modified source page")

def prepare():
    from strict_tasks import strict_spec
    from PIL import Image, ImageChops
    base = strict_spec("dev-1", "AS-003")
    changed = strict_spec("dev-1", "AS-003", drawing_alternate=True)
    assert [i for i, (a,b) in enumerate(zip(base["pages"],changed["pages"]),1) if a != b] == [18]
    inventory = json.loads((CASE / "tests/scan_inventory.json").read_text())["images"]
    files = []
    original = ROOT / "original-not-sent"
    original.mkdir(exist_ok=True)
    revised = ROOT / "sent"
    revised.mkdir(exist_ok=True)
    for i in [16, 17, 18]:
        name = f"page-{i:02d}.png"
        raw = (CASE / "input/scans" / name).read_bytes()
        assert inventory[i-1]["sha256"] == digest(raw) and paint(base,i) == raw
        data = paint(changed,i)
        assert (data != raw) == (i == 18)
        if i == 18:
            (original / name).write_bytes(raw)
            w0,w1 = (Image.open(BytesIO(x)).convert("RGB") for x in (raw,data))
            changed_bbox = ImageChops.difference(w0,w1).getbbox()
        (revised / name).write_bytes(data)
        w,h = png_shape(data)
        files.append(dict(name=name, original_sha256=digest(raw), sent_sha256=digest(data), size=[w,h], bytes=len(data)))
    save(ROOT / "design.json", dict(case="dev-1/AS-003", kind="unscored visual counterfactual; single new hosted response", created_utc=utc(),
        change="Only the certification overlay was replaced in the published three-page subset. The application register, take-off map, instructions, rates, retention basis points and printed legends remain unchanged.",
        changed_pixels_bbox_xyxy=changed_bbox, files=files, prompt=PROMPT, model=MODEL,
        scope="Three raster files with IHDR, IDAT and IEND only. Original overlay and private solutions excluded from request. No authored Word, transactional operations, inference examples, feedback or second attempt.",
        compare="Compare the single new response descriptively with both versioned mathematical solutions, including each surveyed area, certified area, monetary amount and decision. Do not compute a benchmark reward."))
    truth = ROOT / "comparison-only"
    for tag,spec in [("original",base),("revised",changed)]:
        r = spec["key"]["release"]
        rows=[dict(public_item=a,surveyed_m2=int(b),certified_m2=int(c),net_usd=d.replace(",",""),decision=e) for a,b,c,d,e in r["table"]["rows"]]
        save(truth / (tag + ".json"),rows)
    assert json.loads((truth/"original.json").read_text()) != json.loads((truth/"revised.json").read_text())

def run():
    if (ROOT / "launch.json").exists():
        raise RuntimeError("Refusing a second diagnostic launch for the recorded experiment")
    design = json.loads((ROOT/"design.json").read_text())
    pages = []
    for p in design["files"]:
        data = (ROOT/"sent"/p["name"]).read_bytes()
        assert png_shape(data)==tuple(p["size"]) and digest(data)==p["sent_sha256"]
        pages.append((p,data))
    with tempfile.TemporaryDirectory(prefix="geometry-pixels-") as cwd:
        assert list(Path(cwd).iterdir()) == []
        conf=dict(model=MODEL,allowProviderModelFallback=False,cwd=cwd,ephemeral=True,approvalPolicy="never",sandbox="read-only",
                  environments=[],selectedCapabilityRoots=[],config={"model_reasoning_effort":"medium","web_search":"disabled"},
                  baseInstructions="You are an office measurement analyst. Work solely from the pixels supplied in this request.",
                  developerInstructions=PROMPT,dynamicTools=[])
        save(ROOT/"launch.json",dict(utc=utc(),thread_start=conf,workspace_files=[],wire_format="three native high-detail PNG data URLs",files=[p["name"] for p in design["files"]],service="codex app-server"))
        server=Session(cwd)
        server.until=time.monotonic()+600
        try:
            server.request("initialize",{"clientInfo":{"name":"raster_only_measurement_validation","version":"1"},"capabilities":{"experimentalApi":True}})
            server.send({"method":"initialized","params":{}})
            ack=server.request("thread/start",conf)
            assert (ack["model"],ack["modelProvider"])==(MODEL,"openai")
            save(ROOT/"thread-receipt.json",ack)
            req=start_turn(ack["thread"]["id"],pages)
            assert all(set(v)=={"type","detail","url"} for v in req["input"])
            save(ROOT/"turn-request.json",req)
            turn=server.request("turn/start",req)
            save(ROOT/"turn-receipt.json",turn)
            tid=turn["turn"]["id"]
            msgs=[]; tokens={}; tool_count=0
            with (ROOT/"events.jsonl").open("x") as f:
                while True:
                    event=server.next(); name=event.get("method"); prm=event.get("params",{})
                    if prm.get("turnId") and prm["turnId"] != tid:
                        raise ValueError("Unexpected turn")
                    if name=="model/rerouted" or name and "id" in event:
                        if "id" in event:server.reject(event)
                        raise ValueError("Unexpected runtime request")
                    if name=="thread/tokenUsage/updated":tokens=prm.get("tokenUsage",{}).get("total",{})
                    if name=="item/completed":
                        item=prm["item"]; typ=item["type"]
                        if typ=="agentMessage":
                            msgs.append(item)
                        elif typ not in {"userMessage","reasoning"}:
                            raise ValueError("Out-of-scope runtime artifact: "+typ)
                    if name in ("item/completed","turn/completed","thread/tokenUsage/updated") and prm.get("item",{}).get("type") not in {"reasoning","userMessage"}:
                        f.write(json.dumps(event,ensure_ascii=False)+"\n");f.flush()
                    if name=="turn/completed":
                        assert prm["turn"]["status"]=="completed"
                        break
            save(ROOT/"raw-response.json",msgs)
            save(ROOT/"identity.json",dict(model=ack["model"],provider=ack["modelProvider"],thread_id=req["threadId"],turn_id=tid,effort="medium",
                completed_utc=utc(),tool_calls=tool_count,tokens=tokens,input_items=len(req["input"]),request_canonical_sha256=digest(canonical(req)),workspace_files_at_end=sorted(p.name for p in Path(cwd).iterdir())))
        finally:
            server.close()

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("step",choices=["prepare","run"]);args=p.parse_args()
    {"prepare":prepare,"run":run}[args.step]()
