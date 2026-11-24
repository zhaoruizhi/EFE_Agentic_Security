"""Build a portable original-evidence HTML from a completed image panel and Word renders."""
import argparse
import base64
from hashlib import sha256
import json
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from image_diagnosis import summarize
from visual_case import write_json

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REPORT = ROOT / "benchmark/reports/v15_图像卷宗_逐题原始材料.html"
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
NAMES = {
    ("blind-1", "AS-001"): "双订单资金分配与结转", ("blind-2", "AS-001"): "调度授权继承与停单",
    ("blind-3", "AS-001"): "期权通知与现场计量", ("blind-1", "AS-002"): "凭证申诉与证据入卷",
    ("blind-2", "AS-002"): "付款申报更正裁定", ("blind-3", "AS-002"): "放行决定与披露范围",
    ("blind-1", "AS-003"): "结算认证与例外处理", ("blind-2", "AS-003"): "受益人核定与分配",
    ("blind-3", "AS-003"): "历史付款指令纠正", ("dev-1", "AS-001"): "采购资金分配",
    ("dev-1", "AS-002"): "付款申报更正裁定", ("dev-1", "AS-003"): "资金分配支付令",
}
GROUPS = {"visual_form": "表单版式", "record_accuracy": "逐条记录", "section_decisions": "裁定与论据",
          "rows": "逐行核验", "layout": "表单版式", "decisions": "裁定依据"}


def read(path):
    return json.loads(path.read_bytes())


def doc_text(path):
    with ZipFile(path) as doc:
        body = ET.fromstring(doc.read("word/document.xml")).find(W + "body")
    def line(node):
        return "".join(n.text or "" if n.tag == W + "t" else "\t" if n.tag == W + "tab" else "\n"
                       for n in node.iter() if n.tag in (W+"t", W+"tab", W+"br", W+"cr"))
    return "\n".join(line(block) if block.tag == W+"p" else "\n".join(
        "\t".join(line(cell) for cell in row.findall(W+"tc")) for row in block.findall(W+"tr"))
        for block in body if block.tag in (W+"p", W+"tbl"))


class Exhibit:
    def __init__(self, out, renders):
        self.out, self.renders, self.assets = out, renders, {}
        self.support = out.with_name(out.name + "_qualification")

    def asset(self, path):
        raw = path.read_bytes()
        h = sha256(raw).hexdigest()
        if h not in self.assets:
            self.assets[h] = base64.b64encode(raw).decode("ascii")
        return h

    def file(self, path):
        return {"hash": self.asset(path), "name": path.name, "path": path.relative_to(ROOT).as_posix()}

    def doc(self, path):
        if not path.is_file():
            return None
        f = self.file(path)
        previews = sorted((self.renders / f["hash"]).glob("page-*.webp"),
                          key=lambda p: int(p.stem.split("-")[-1]))
        if not previews:
            raise ValueError(f"Missing Word page previews for {path}")
        return {**f, "pages": [self.asset(p) for p in previews], "text": doc_text(path)}

    def run(self, row, base=None):
        attempt = (base or self.out) / row["evidence"]
        slot = attempt.parent / "result.json"
        if not slot.is_file() or read(slot) != row:
            raise ValueError(f"Original slot differs from index: {slot}")
        files = {k: self.file(attempt / k) for k in row["files"][attempt.name]
                 if not k.endswith(".docx")}
        filed = [self.file(f) for f in sorted((attempt / "filed").glob("*/*.docx"))]
        errors = [self.file(f) for a in sorted(attempt.parent.glob("attempt-*"))
                  if a != attempt for f in sorted(a.rglob("*")) if f.is_file()]
        for aname, inventory in row["files"].items():
            for k, expected in inventory.items():
                if self.asset(attempt.parent / aname / k) != expected:
                    raise ValueError(f"Changed archived evidence at {attempt.parent / aname / k}")
        trace = attempt / "trajectory.jsonl"
        msgs = []
        if trace.is_file():
            for line in trace.read_text().splitlines():
                event = json.loads(line)
                if event.get("event") == "agent_message":
                    data = event.get("data")
                    msgs.append(data if isinstance(data, str) else data.get("text", str(data)))
        return {**{k:v for k,v in row.items() if k != "files"}, "files": files, "slot": self.file(slot),
                "errors": errors, "filed": filed, "messages": msgs, "output": self.doc(attempt/"output.docx"),
                "trajectory":files.get("trajectory.jsonl"), "actions":files.get("action_log.json"),
                "launch":files.get("launch.json"), "reward":files.get("reward.json")}

    def build(self, result, register):
        cases = []
        for label in ("blind-1","blind-2","blind-3","dev-1"):
            for family in ("AS-001","AS-002","AS-003"):
                case = HERE / "office_cases" / label / family
                expected = case / "tests/visual.json"
                reference = self.support / "references" / label / family
                g = {"key":self.file(expected), "word":self.doc(reference/"output.docx"),
                     "actions":self.file(reference/"action_log.json"), "reward":self.file(reference/"reward.json"),
                     "filed":[self.file(f) for f in sorted((reference/"filed").glob("*/*.docx"))]}
                if (reference/"controls.json").is_file():
                    g["controls"] = self.file(reference/"controls.json")
                tool_control = self.support / "candidate_controls" / label / family
                if (tool_control / "tool_control.json").is_file():
                    g["toolControl"] = self.file(tool_control / "tool_control.json")
                    g["toolGrade"] = self.file(tool_control / "reward.json")
                scans = []
                inventory = read(case / "tests/scan_inventory.json")["images"]
                for item in inventory:
                    page = self.file(case/"input/scans"/item["file"])
                    if page["hash"] != item["sha256"]:
                        raise ValueError(f"Page fingerprint mismatch at {page['path']}")
                    scans.append({**page, "width":item["width"], "height":item["height"]})
                if label != "dev-1":
                    bound = register["cases"][f"{label}/{family}"]
                    assert g["key"]["hash"] == bound["private_key_sha256"]
                    assert [x["hash"] for x in scans] == [x["sha256"] for x in bound["images"]]
                rs = [self.run(r) for r in result["rows"] if (r["label"],r["family"]) == (label,family)]
                if len(scans) < 6 or len(rs) != (0 if label=="dev-1" else 6):
                    raise ValueError(f"Incomplete case or rollout registration for {label}/{family}")
                if label=="dev-1":
                    development=self.support/"development"
                    for slot in sorted((development/label/family).glob("*/trial-*/result.json")):
                        row=read(slot)
                        attempt=slot.parent/f"attempt-{row['attempt']}"
                        if (development/row["evidence"]).resolve()!=attempt.resolve():
                            raise ValueError(f"Development slot path disagrees with its summary: {slot}")
                        ack=read(attempt/"launch.json")
                        if [p["sha256"] for p in ack["pages"]] != [p["hash"] for p in scans]:
                            raise ValueError("The development run saw a different image revision")
                        rs.append(self.run(row, development))
                cases.append({"id":f"{label}/{family}","name":NAMES[label,family],"family":family,"label":label,
                              "title":read(expected)["title"],"input":scans,"gold":g,"runs":rs})
        return cases


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out",type=Path);parser.add_argument("renders",type=Path)
    parser.add_argument("--html",type=Path,default=REPORT)
    args=parser.parse_args();out=args.out.resolve()
    result=read(out/"results.json");reg=read(out/"registration.json")["binding"]
    evidence=Exhibit(out,args.renders)
    cases=evidence.build(result,reg)
    diag=summarize()
    write_json(out/"comparison.json",diag)
    files={"results":out/"results.json","register":out/"registration.json","report":out/"RESULTS.md",
           "protocol":HERE/"IMAGE_PROTOCOL.md","diagnosis":out/"comparison.json","driver":HERE/"image_panel.py",
           "grader":HERE/"visual_grading.py","assessment":HERE/"image_assessment.py"}
    if (out/"verification.json").is_file():files["verification"]=out/"verification.json"
    observations = read(out/"examples.json")
    files["逐场复核实例"] = out/"examples.json"
    for key, filename in (("开发场登记", "registration.json"), ("开发场结果", "results.json")):
        path = evidence.support / "development" / filename
        if path.is_file():
            files[key] = path
    for probe in sorted((evidence.support/"probes").glob("gpt-*/evidence.json")):
        files["两页视觉预检 · "+probe.parent.name]=probe
    sample=next(r for c in cases for r in c["runs"] if r.get("launch"))
    conf=read(ROOT/sample["launch"]["path"])["thread_start"]
    preflight=[]
    probes=evidence.support/"probes"
    for section in sorted(probes.glob("*")):
        if not section.is_dir():continue
        record={"id":section.name,"png":[],"doc":[],"records":[]}
        for f in sorted(section.rglob("*")):
            if not f.is_file():continue
            if f.suffix==".png":record["png"].append(evidence.file(f))
            elif f.suffix==".docx":record["doc"].append(evidence.file(f))
            elif f.suffix in (".md",".json",".jsonl"):record["records"].append(evidence.file(f))
        preflight.append(record)
    data={"observations":observations,"preflight":preflight,"assets":evidence.assets,"cases":cases,"prompt":conf["baseInstructions"]+"\n\n"+conf["developerInstructions"],
          "tools":conf["dynamicTools"], "groupLabels":GROUPS, "diagnosis":diag,
          "results":{**{k:v for k,v in result.items() if k!="rows"},
                     "attempts":sum(len(r["files"]) for r in result["rows"]),
                     "interruptions":sum("infrastructure_error.json" in fs for r in result["rows"] for fs in r["files"].values())},"globalFiles":{k:evidence.file(p) for k,p in files.items()},
          "interpretation":"本轮每题有多页卷宗，包括手写签批与版本冲突。模型通过图像阅读后交付可编辑 Word，并在模拟业务台账逐笔写入和归档。每题逐条业务记录 30.25 分、正文裁定与依据 13.75 分、版式 11 分、实际业务写入 35 分、最终归档 10 分。"}
    payload=json.dumps(data,ensure_ascii=False,separators=(",",":")).replace("<",r"\u003c").replace(">",r"\u003e").replace("&",r"\u0026")
    template=(HERE/"report_views/image.html").read_text()
    if template.count("EXHIBIT_DATA_HERE")!=1:raise ValueError("Missing exhibit template placeholder.")
    args.html.write_text(template.replace("EXHIBIT_DATA_HERE",payload))
    print(f"{len(cases)} cases, {result['assessed']} assessed, {len(evidence.assets)} embedded assets. {args.html}")


if __name__=="__main__":
    main()
