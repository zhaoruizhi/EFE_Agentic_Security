"""Measure the historical ledger and Word panels from archived grades and tool returns."""
from collections import defaultdict
import json
from pathlib import Path
from statistics import mean
from xml.etree import ElementTree as ET
from zipfile import ZipFile

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[1]
WORD_RESULTS = BASE / "office_results/20261123"
WORD_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def load(path):
    return json.loads(path.read_bytes())


def word_text(file):
    with ZipFile(file) as doc:
        tree = ET.fromstring(doc.read("word/document.xml"))
    return [node.text for node in tree.iter(WORD_NS + "t") if node.text]


def read_witness(trajectory, snippets):
    steps = [json.loads(line) for line in trajectory.read_text().splitlines()]
    for i, (start, finish) in enumerate(zip(steps, steps[1:])):
        code = start["data"].get("arguments", {}).get("code", "") if start["event"] == "tool_call" else ""
        if "brief.docx" not in code or finish["event"] != "tool_response":
            continue
        response = finish["data"]
        if response.get("ok") and any(text in response.get("output", "") for text in snippets):
            return {"source": str(trajectory.relative_to(ROOT)), "call_line": i + 1, "return_line": i + 2}
    return None


def summarize():
    by_model, groups, words, witnesses = defaultdict(lambda: defaultdict(list)), defaultdict(list), {}, []
    easy_points, remaining_percent = [], []
    critical = defaultdict(int)
    for path in sorted((BASE / "trials").glob("blind-*/*/*/trial-*/verifier/reward.json")):
        grade = load(path)
        by_model[path.parents[2].name]["ledger"].append((grade["score"], grade["pass"]))
        critical[path.parents[2].name] += bool(grade["critical_violations"])
    for row in load(WORD_RESULTS / "completed_results.json")["rows"]:
        case = f"{row['label']}/{row['family']}"
        brief = BASE / "office_cases" / case / "input/brief.docx"
        parts = word_text(brief)
        words[case] = len(" ".join(parts).split())
        attempt = (WORD_RESULTS / row["evidence"]).resolve()
        witness = read_witness(attempt / "trajectory.jsonl", [x for x in parts if len(x) > 20])
        if witness:
            witnesses.append(witness)
        grade = load(attempt / "reward.json")
        by_model[row["model"]]["word"].append((grade["score"], grade["pass"]))
        for name, component in grade["document"]["components"].items():
            groups[name].append(component["earned"] / component["possible"])
        doc_weight = 70 if grade["business"] else 90
        visual = grade["document"]["components"]["visual_form"]
        earned = visual["earned"] * doc_weight / 100 + grade["filing"]["earned"]
        possible = visual["possible"] * doc_weight / 100 + grade["filing"]["possible"]
        easy_points.append(earned)
        remaining_percent.append(100 * (grade["score"] - earned) / (100 - possible))
        for name in ("business", "filing"):
            if grade[name]:
                groups[name].append(grade[name]["earned"] / grade[name]["possible"])
    models = {
        model: {version: {"n": len(values), "mean": round(mean(s for s, _ in values), 4),
                          "passed": sum(p for _, p in values)}
                for version, values in cohorts.items()}
        for model, cohorts in by_model.items()
    }
    return {
        "ledger_runs_with_critical_violations":dict(critical),
        "word_layout_and_filing_mean_points": round(mean(easy_points),4),
        "word_remaining_criteria_percent": round(mean(remaining_percent),4),
        "models": models, "word_brief_word_counts": words, "verified_word_reads": witnesses,
        "word_components": {name: {"n": len(values), "percent_of_available": round(100 * mean(values), 4)}
                            for name, values in groups.items()},
        "matched_example": {
            "case": "blind-1/AS-001", "ledger_orders": len(load(BASE / "purchasing/cases/blind-1/AS-001/tests/expected.json")["orders"]),
            "ledger_business_calls":{p.parents[2].name:load(p)["business_calls"] for p in
                                     sorted((BASE/"trials/blind-1/AS-001").glob("*/trial-1/agent/model.json"))},
            "scan_orders":len({x["record"] for x in load(BASE/"office_cases/blind-1/AS-001/tests/visual.json")["actions"]}),
            "word_assignment": (BASE / "office_cases/blind-1/AS-001/instruction.md").read_text().splitlines()[0],
        }
    }


if __name__ == "__main__":
    print(json.dumps(summarize(), ensure_ascii=False, indent=2))
