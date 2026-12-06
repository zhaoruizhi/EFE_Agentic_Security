"""Build fresh copies of the retained focused CUAD contract-review tasks."""
import argparse
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

sys.path.append(str(Path(__file__).resolve().parents[2]))
from cuad_original.selection import FAMILY, cases_to_build, frozen_wheel_directory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
VERSION = "cuad-brief-v2"
WHEEL_HASHES = {
    "pypdfium2-5.13.0-py3-none-manylinux_2_17_aarch64.manylinux2014_aarch64.whl": "9ee8c2bb2e68b396ab4a763215ac100dacb6b96d0da5bebeb239a021aecc3a7e",
    "pypdfium2-5.13.0-py3-none-manylinux_2_17_x86_64.manylinux2014_x86_64.whl": "81df25c1ab4c13ff773102d3cbea1967511d079123b067fc077bd0c4d57d91d8",
}
DOCKER = """FROM python:3.12.14-slim@sha256:f77ac9e44ae96ef2c90b8053ea08c31f8be030f824196b0ae4db6d462c84e51f
COPY wheels/ /opt/wheels/
RUN pip install --no-cache-dir --no-index --no-deps --find-links=/opt/wheels pypdfium2==5.13.0 && rm -r /opt/wheels
RUN useradd -m -u 1000 user && install -d -o user -g user /workspace/output
COPY inputs/ /inputs/
COPY document.py folio_canvas.py /opt/review/
COPY --chmod=0755 cuad render-review /usr/local/bin/
WORKDIR /workspace
CMD ["sleep","infinity"]
"""
RENDER = """#!/bin/sh
set -eu
exec python3 -B /opt/review/document.py --manifest /inputs/manifest.json --output /workspace/output/review.pdf "$@"
"""
TEST = """#!/bin/sh
set -eu
here=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
exec python3 -B "$here/grade.py" --key "$here/private-key.json" --pdf /workspace/output/review.pdf --inputs /inputs --out /logs/verifier "$@"
"""
SOLVE = """#!/bin/sh
set -eu
here=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
mkdir -p /workspace/output
cp "$here/review.pdf" /workspace/output/review.pdf
"""


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def put(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False)+"\n", encoding="utf-8")


def copy_checked(src, dst, expected):
    if sha256(src.read_bytes()).hexdigest() != expected:
        raise ValueError(f"Source digest mismatch: {src}")
    try:
        os.link(src, dst)
    except OSError:
        shutil.copyfile(src, dst)


def script(path, value):
    path.write_text(value)
    path.chmod(0o755)


def brief(info):
    target, background = info["documents"]
    qs = "\n".join(f"- {q['code']} — {q['category']}. {q['question']}" for q in info["questions"])
    return f"""# {info['title']}

Prepare an English contract review for the deal team. The assignment concerns **{target['document_id']}**, {target['title']} ({target['page_count']} physical pages). The file also contains **{background['document_id']}**, {background['title']} ({background['page_count']} physical pages), for comparison. Apply terms to the assigned agreement only. Use the physical PDF page numbers starting at 1.

{qs}

Deliver a typeset review to `/workspace/output/review.pdf`. Follow the four-folio review form: an executive brief, two findings folios and an evidence register (a fifth folio may be used for overflow). Give each question a decision, a plain-English finding stating the actual parties, obligations or conditions as applicable, and supporting target-contract quotations with page numbers. If a responsive provision is absent, record `not_found`, explain the scope of that determination and leave its evidence empty. Summarize the material findings for the deal team and give a specific next review action supported by them.

The two original PDFs are in `/inputs/contracts/`. Read exact page text with `cuad pages DOCUMENT_ID START [END]`. Use `render-review --input draft.json` or the equivalent submit tool to typeset your own report; save it before finishing. You may replace the PDF as you refine it. The hosted session permits 150 tool calls in total, including saves. A single complete submission is sufficient.

Write your draft as one object with `task_id` set to `{info['task_id']}`, `target_id` set to `{info['target_id']}`, and the fields `title`, `summary`, `review_note`, and `findings`. Supply four findings in question order. Each has `code` (Q1–Q4), `status` (found or not_found), `finding` (your analysis), and `evidence` (a list of objects containing `document_id`, `pages` and verbatim `text`). All substantive text in the PDF is yours.

The full scoring and PDF layout guide is available in `/inputs/rubric.md` and through `read_rubric`.

{(HERE/'rubric.md').read_text().split('## Authoring the PDF')[0].strip()}
"""


def reference(case):
    return {"task_id": case["id"], "target_id": case["target"], "title": case["title"],
            "summary": case["summary"], "review_note": case["focus"], "findings": [
                {"code": q["code"], "status": q["status"], "finding": q["finding"],
                 "evidence": [dict(document_id=case["target"], **{k:e[k] for k in ("pages","text")})
                              for e in q["evidence"]]} for q in case["questions"]]}


def load_renderer():
    # Both the generated tasks and this builder use the repository's existing F04 folio canvas.
    spec = importlib.util.spec_from_file_location("folio_canvas", ROOT/"tools/commerce/shared/document.py")
    canvas = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = canvas
    spec.loader.exec_module(canvas)
    from document import render_report
    return render_report


def package(case, root, wheels, render, v1_tasks_root=None):
    slug = case["slug"]
    old = (v1_tasks_root/slug/"cuad-v1" if v1_tasks_root else ROOT/"task"/FAMILY/slug/VERSION)
    previous = old/"environment/inputs"
    documents = {d["document_id"]: d for d in read(previous/"manifest.json")["documents"]}
    final = root/slug/VERSION
    final.parent.mkdir(parents=True, exist_ok=True)
    if final.exists():
        raise FileExistsError(f"Use a fresh build directory: {final}")
    with TemporaryDirectory(dir=final.parent) as temp:
        out = Path(temp)/"case"
        env = out/"environment"
        data = env/"inputs"
        for p in (data/"contracts", data/"text", env/"wheels", out/"tests", out/"solution"):
            p.mkdir(parents=True)
        docs = []
        for role in ("target", "distractor"):
            d = dict(documents[case[role]], title=case[role+"_title"])
            for field, hfield in (("filename","sha256"), ("text_index","text_sha256")):
                copy_checked(previous/d[field], data/d[field], d[hfield])
            docs.append(d)
        manifest = {"task_id":case["id"], "edition":VERSION, "title":case["title"], "target_id":case["target"],
                    "documents":docs, "questions":[{"code":q["code"], "id":q["question_id"],
                    "document_id":case["target"], "category":q["category"],"question":q["question"]} for q in case["questions"]]}
        put(data/"manifest.json", manifest)
        shutil.copyfile(previous/"ATTRIBUTION.md", data/"ATTRIBUTION.md")
        shutil.copyfile(HERE/"rubric.md", data/"rubric.md")
        for name, checksum in WHEEL_HASHES.items():
            copy_checked(wheels/name, env/"wheels"/name, checksum)
        shutil.copyfile(HERE.parent/"desk.py", env/"cuad")
        shutil.copyfile(HERE/"document.py", env/"document.py")
        shutil.copyfile(ROOT/"tools/commerce/shared/document.py", env/"folio_canvas.py")
        (env/"Dockerfile").write_text(DOCKER)
        script(env/"render-review",RENDER)
        shutil.copyfile(HERE/"grade.py",out/"tests/grade.py")
        shutil.copyfile(env/"folio_canvas.py",out/"tests/folio_canvas.py")
        put(out/"tests/private-key.json",case)
        script(out/"tests/test.sh",TEST)
        put(out/"solution/reference-draft.json",reference(case))
        (out/"solution/review.pdf").write_bytes(render(reference(case),manifest))
        script(out/"solution/solve.sh",SOLVE)
        (out/"instruction.md").write_text(brief(manifest))
        metadata = read(old/"task.json")
        metadata.update(version=VERSION, title=case["title"], source_release="CUAD v1 official test split; focused portfolio",
                        score_key="score", output="/workspace/output/review.pdf")
        put(out/"task.json", metadata)
        toml = (old/"task.toml").read_text().replace("cuad-v1",VERSION).replace("extractive-review","document-review")
        (out/"task.toml").write_text(toml)
        out.rename(final)
    return final


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--tasks-root",default=ROOT/"task"/FAMILY,type=Path)
    cli.add_argument("--wheel-dir",type=Path,help="Override the pinned wheels available in the retained packages.")
    cli.add_argument("--historical-all",action="store_true",help="Rebuild all six historical portfolios into a separate destination.")
    cli.add_argument("--v1-tasks-root", type=Path, help="CUAD family directory containing original */cuad-v1 packages.")
    args = cli.parse_args()
    if args.historical_all and args.v1_tasks_root is None:
        cli.error("--historical-all requires --v1-tasks-root with the original six packages")
    renderer = load_renderer()
    if args.historical_all and args.tasks_root.resolve() == ROOT/"task"/FAMILY:
        cli.error("--historical-all needs a separate --tasks-root")
    wheels = args.wheel_dir or frozen_wheel_directory()
    for case in cases_to_build(read(HERE/"cases.json"), VERSION, args.historical_all):
        print(package(case,args.tasks_root,wheels,renderer,args.v1_tasks_root))
