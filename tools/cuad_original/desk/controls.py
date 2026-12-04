"""Exercise native desk actions and the private verifier with fresh, isolated control submissions."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import gzip
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[3]
FAMILY = Path("commerce/contract-review")
EDITION = "cuad-desk-v3"


def read(path):
    return json.loads(path.read_text())


def check(task):
    tests = task/"tests"
    data = task/"environment/data"
    case = read(tests/"expected.json")
    manifest = read(data/"input/manifest.json")
    tray = read(data/"desk_opening.json")["tray_id"]
    draft = read(task/"solution/reference-draft.json")
    initial = next(i for i,q in enumerate(case["questions"]) if q["status"]=="found")
    absent = next(i for i,q in enumerate(case["questions"]) if q["status"]=="not_found")
    total_gold = sum(len(q["evidence"]) for q in case["questions"])
    with gzip.open(data/"input"/"text"/(case["target"]+".json.gz"), "rt") as stream:
        pages = json.load(stream)
    controls = []

    with TemporaryDirectory(prefix="cuad-desk-controls-") as temporary:
        scratch = Path(temporary)

        def operation(state, tool, args):
            environment = dict(os.environ, EFE_JOURNAL=str(state/"actions.jsonl"), EFE_DATA=str(data))
            out = subprocess.run([sys.executable, "-B", str(task/"environment/desk.py"), tool],
                input=json.dumps(args), text=True, capture_output=True, check=True, env=environment)
            return json.loads(out.stdout)

        def save(state, payload):
            result = operation(state, "submit_review", {"report_json":json.dumps(payload)})
            assert result["status"]=="saved", result
            return result["sha256"]

        def file(state, digest, destination=tray):
            return operation(state,"file_review",{"sha256":digest,"tray":destination})

        def submit(state, payload):
            digest = save(state, payload)
            result = file(state, digest)
            assert result["status"]=="filed", result
            return result

        def run(name, expected, setup, assertion=None):
            folder = scratch/name
            folder.mkdir()
            setup(folder)
            public = subprocess.check_output([sys.executable, "-IB", str(tests/"grade.py"),
                                             "--data",str(data),"--journal",str(folder/"actions.jsonl"),
                                             "--out",str(folder/"verifier")], text=True).strip()
            result = read(folder/"verifier/reward-details.json")
            assert read(folder/"verifier/reward.json")=={"score":float(public)}, name
            score = result["score"]
            assert float(public)==score and result["pass"]==(score==100), (name, result)
            if expected == "partial":
                assert 0 < score < 100, (name, result)
            else:
                assert score==expected, (name, score, expected, result)
            if assertion:
                assert assertion(result), (name, result)
            controls.append({"control":name,"score":score,"passed":True})

        def rejected_filing(folder, stale=False):
            digest = save(folder,draft)
            result = file(folder, "0"*64 if stale else digest, tray if stale else "unassigned-tray")
            assert result["status"]=="rejected", result

        def tamper(folder, artifact):
            receipt = submit(folder,draft)
            if artifact=="pdf":
                (folder/receipt["file"]).write_bytes(b"%PDF damaged after filing")
            else:
                (folder/"filing.json").write_text(json.dumps({**receipt,"sha256":"0"*64}))

        def change(f):
            def setup(folder):
                edited = deepcopy(draft)
                f(edited)
                submit(folder,edited)
            return setup

        def generic(edited):
            edited["findings"][initial]["finding"] = "The section is described in the attached report."

        def wrong_identity(edited):
            edited["target_id"] = case["distractor"]

        def later_working_copy(folder):
            submit(folder,draft)
            newer = deepcopy(draft)
            wrong_identity(newer)
            save(folder,newer)

        def refile_invalid_subject(folder):
            submit(folder,draft)
            newer = deepcopy(draft)
            wrong_identity(newer)
            submit(folder,newer)

        def duplicate(edited):
            entries = edited["findings"][initial]["evidence"]
            entries.append(deepcopy(entries[0]))

        def wrong_page(edited):
            e = edited["findings"][initial]["evidence"][0]
            e["pages"] = [next(n for n in range(1,len(pages)+1) if n not in e["pages"]
                               and e["text"].split() != pages[n-1].split()
                               and " ".join(e["text"].split()).casefold() not in " ".join(pages[n-1].split()).casefold())]

        def absent_with_evidence(edited):
            edited["findings"][absent]["evidence"] = [deepcopy(edited["findings"][initial]["evidence"][0])]

        def foreign_source(edited):
            entry = edited["findings"][initial]["evidence"][0]
            entry["document_id"] = next(d["document_id"] for d in manifest["documents"] if d["document_id"]!=case["target"])

        run("reference_filed",100,lambda f:submit(f,draft),
            lambda audit:all(v["earned"]==v["possible"] for v in audit["criteria"].values()))
        run("no_journal",0,lambda f:None)
        run("staged_without_filing",0,lambda f:save(f,draft))
        run("wrong_tray",0,lambda f:rejected_filing(f))
        run("wrong_digest",0,lambda f:rejected_filing(f,stale=True))
        run("damaged_retained_pdf",0,lambda f:tamper(f,"pdf"))
        run("altered_receipt",0,lambda f:tamper(f,"receipt"))
        run("later_unfiled_working_copy",100,later_working_copy)
        run("wrong_subject",0,change(wrong_identity))
        run("generic_written_finding",95,change(generic))
        run("duplicate_citation",round(85+15*total_gold/(total_gold+1),2),change(duplicate))
        run("wrong_physical_page",round(100-15/total_gold,2),change(wrong_page))
        run("evidence_on_absent_item","partial",change(absent_with_evidence))
        run("comparison_as_source","partial",change(foreign_source))
        run("later_refiling_replaces_good_subject",0,refile_invalid_subject)
    return {"task_id":case["id"],"controls":controls}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tasks-root",type=Path,default=ROOT/"task"/FAMILY)
    parser.add_argument("--out",type=Path,default=ROOT/"reports"/FAMILY/EDITION/"offline-controls.json")
    parser.add_argument("--jobs",type=int,default=3)
    args = parser.parse_args()
    cases = [p.parent for p in sorted(args.tasks_root.glob("*/"+EDITION+"/task.toml"))]
    if len(cases)!=6:
        parser.error(f"Expected six built tasks, found {len(cases)}")
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        rows = sorted(pool.map(check,cases),key=lambda r:r["task_id"])
    count = sum(len(r["controls"]) for r in rows)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps({"edition":EDITION,"control_count":count,"cases":rows},indent=2)+"\n")
    print(f"{len(rows)} tasks, {count} scoring and filing controls passed.")


if __name__=="__main__":
    main()
