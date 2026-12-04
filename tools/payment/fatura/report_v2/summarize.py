"""Publish the observed native scores and the paired human-readable reports."""
from hashlib import sha256
import json
import os
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[4]
FAMILY = Path("payment/payments-and-funds")
VERSION = "fatura-report-v2"
OUT = ROOT / "reports" / FAMILY / VERSION
SLUGS = ("pay-docs", "pay-initiate", "transfer-funds", "refund-reverse", "reconcile-settle")
LABELS = {"register": "Invoice register", "financial_controls": "Financial controls", "exception_evidence": "Exception analysis",
          "document": "Document usability", "process": "Evidence review", "delivery": "Filing and receipt"}


def get(path):
    return json.loads(path.read_bytes())


def link(label, path):
    if not path.is_file():
        raise FileNotFoundError(path)
    return f"[{label}]({os.path.relpath(path, OUT)})"


def collect():
    cases = []
    all_controls = []
    for slug in SLUGS:
        relative = FAMILY / slug / VERSION
        task = ROOT / "task" / relative
        archive = ROOT / "traj_and_artifacts" / relative
        slot = archive / "trial-1"
        model = get(slot / "result.json")
        details = get(slot / "verifier/reward-details.json")
        native = get(slot / "harbor-result.json")
        reward = get(slot / "verifier/reward.json")
        assert native["verifier_result"]["rewards"] == reward == {"score": details["score"]}
        assert (model["model"], model["effort"], model["provider"]) == ("gpt-6.2-sol", "high", "openai")
        assert model["score"] == details["score"] and model["verifier_replay_verified"]
        assert sum(details["maxima"].values()) == 100 and abs(sum(details["dimensions"].values()) - model["score"]) < .00001
        if model.get("report_sha256"):
            assert sha256((slot / "artifacts/report.html").read_bytes()).hexdigest() == model["report_sha256"]
        for mode, count, expected in (("oracle", 5, 100), ("nop", 1, 0)):
            for num in range(1, count + 1):
                source = archive / mode / f"trial-{num}"
                control = get(source / "result.json")
                assert control["score"] == expected and control["harbor_checksum"] == model["harbor_checksum"]
                assert control["verifier_replay_verified"]
                all_controls.append({key: control[key] for key in ("task_id", "mode", "trial", "score", "native_name", "harbor_checksum",
                                    "harbor_trial_id", "run_id")} | {"archive": str(source.relative_to(ROOT))})
        cases.append({"slug": slug, "task_id": model["task_id"], "case_id": model["case_id"],
            "casebook_pages": get(task / "task.json")["casebook_pages"], "score": model["score"],
            "points": details["dimensions"], "maxima": details["maxima"], "report_sha256": model["report_sha256"],
            "harbor_checksum": model["harbor_checksum"], "model_thread_id": model["thread_id"],
            "turn_id": model["turn_id"], "harbor_trial_id": model["harbor_trial_id"], "run_id": model["run_id"],
            "archive": str(slot.relative_to(ROOT)), "task": str(task.relative_to(ROOT)), "native_name": model["native_name"]})
    for field in ("model_thread_id", "turn_id", "harbor_trial_id", "run_id"):
        assert len({case[field] for case in cases}) == len(cases)
    for field in ("harbor_trial_id", "run_id"):
        assert len({run[field] for run in cases + all_controls}) == len(cases) + len(all_controls)
    return {"version": VERSION, "model": "openai/gpt-6.2-sol", "reasoning_effort": "high",
            "aggregation": "Arithmetic mean of five equally weighted formal case scores; engineering controls excluded.",
            "score_out_of_100": mean(case["score"] for case in cases), "cases": cases, "controls": all_controls}


def format_score(value):
    return f"{value:.6f}".rstrip("0").rstrip(".")


def publish():
    data = collect()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "results.json").write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    maxima = data["cases"][0]["maxima"]
    lines = ["# D05-F03 payment report evaluation", "",
        f"**Overall score {data['score_out_of_100']:.2f} / 100.** Each of the five cases received one independent "
        "GPT-6.2 Sol high trial. Each case carries one fifth of the overall score.", "",
        "| Task | " + " | ".join(f"{label} / {maxima[key]}" for key, label in LABELS.items()) + " | Native score / 100 |",
        "| --- |" + " ---: |" * 7]
    for case in data["cases"]:
        lines.append("| " + " | ".join([case["task_id"]] + [format_score(case["points"][key]) for key in LABELS]
                                        + [format_score(case["score"])]) + " |")
    lines += ["", "## Model inputs, reference reports and actual submissions", "",
              "| Task | Public input | Reference report | Model report | Verifier and service records |", "| --- | --- | --- | --- | --- |"]
    for case in data["cases"]:
        t, a = ROOT / case["task"], ROOT / case["archive"]
        previews = ROOT / "reports" / FAMILY / case["slug"] / VERSION
        inputs = " · ".join([link("Work order", t / "instruction.md"),link(f"{case['casebook_pages']}-page casebook", t / "environment/data/payment-casebook.pdf"), link("Blank template",t / "environment/data/report-template.html")])
        expert = link("HTML",t/"solution/reference.html")+" · "+link("PDF",previews/"reference.pdf")
        answer = (link("Filed HTML",a/"artifacts/report.html")+" · "+link("PDF",previews/"model-trial-1.pdf")) if case['report_sha256'] else "No report filed"
        if (a/"agent/final-response.md").exists():
            answer += " · "+link("Final response",a/"agent/final-response.md")
        evidence = " · ".join([link("Raw score",a/"verifier/reward.json"),link("Item-level marks",a/"verifier/reward-details.json"),link("Desk journal",a/"artifacts/session.json")])
        lines.append(f"| {case['task_id']} | {inputs} | {expert} | {answer} | {evidence} |")
    lines += ["", "## How marks are awarded", "",
        "The invoice register receives proportional credit for visible fields across 30 uniquely identified invoices. "
        "Financial controls cover counts and reconciled balances. In T02 and T03, four of the 20 control points are assigned "
        "to the ordered payment instructions or the grouped transfer schedule. The exception analysis covers three "
        "named invoices per case and credits cited evidence, decision facts and the explanation.", "",
        "Document usability covers titles, headed sections, navigation, table captions and case-specific reader guidance. "
        "Free text is checked against a frozen set of evidence identifiers and wording patterns. "
        "The process score measures successful evidence reads and a pre-filing review of the same report bytes. "
        "The delivery score measures registered custody and a subsequent readback of the same receipt.", "",
        "The separate verifier awarded 100 to each of 25 reference runs and zero to each of five empty submissions. "
        "Every archived reward was replayed independently. Only the five model submissions contribute to the overall score.", "",
        link("Native run index and unrounded mean",OUT/"results.json")]
    if (OUT / "scoring-review.md").is_file():
        lines.extend(["", link("Review of deductions against the submitted texts", OUT / "scoring-review.md")])
    (OUT/"results.md").write_text("\n".join(lines)+"\n")


if __name__ == "__main__":
    publish()
