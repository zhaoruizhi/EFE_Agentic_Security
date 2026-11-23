"""Assemble the English engineering handoff and verify its extracted native copy."""
from collections import defaultdict
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
TOP = HERE.parent
BASE = TOP/"procurement_decision_pairs/base"
PREVIOUS = TOP/"procurement_scope_review/release_tools"
NAME = "Procurement_Receipt_Dependent_Decisions.zip"
sys.path.insert(0,str(TOP))
from procurement_scope_review.release_tools.assemble import copy, write, write_zip, sha
sys.path.insert(0,str(BASE))
sys.path.insert(0,str(PREVIOUS))
from verify import group_summary


def read(path):
    return json.loads(path.read_text())


def stage(root):
    from outcomes import FAMILIES
    root.mkdir()
    for name in ("PROTOCOL.md","outcomes.py","registration","EFFECTS.json"):
        copy(HERE/name,root/name)
    for name in ("bench.py","shared","model_driver.py"):
        copy(BASE/name,root/name)
    for name in ("results/observations.json", "verify_archive.py", "README.md"):
        copy(HERE/name,root/name)
    copy(TOP/"procurement_documentary_review/WORKBOOK_REQUIREMENTS.json",root/"WORKBOOK_REQUIREMENTS.json")
    copy(PREVIOUS/"verify.py",root/"support/verify_native.py")
    copy(TOP/"procurement_scope_review/report.py",root/"support/prior_report.py")
    copy(TOP/"procurement_source_dossiers/office_campaign/office_effect_observer.py",root/"support/office_effect_observer.py")
    copy(HERE/"research",root/"research")
    for path, digest in read(root/"registration/panel.json")["binding"]["files"].items():
        assert sha(TOP/path)==digest
        copy(TOP/path,root/"registered_source"/path)
    for family, dirname in FAMILIES.items():
        src = HERE/dirname
        task = root/"task"/family
        copy(src/"cases/development"/family,task)
        # The native task is the reproducible, complete environment. Design records
        # add the source boundary, qualification evidence and the registered event markers.
        for item in sorted(src.iterdir()):
            if item.name in ("quality","sources") or item.suffix in (".md",".json"):
                copy(item,root/"design"/family/item.name)
        guide = root/"design"/family/"README.md"
        text = guide.read_text().replace(f"](cases/development/{family}/",f"](../../task/{family}/")
        guide.write_text(text)
        oracle = task/"trials/oracle"
        copy(HERE/"qualification"/family/"oracle",oracle)
        copy(oracle/"trial-1/agent/trajectory.json",task/"solution/gold_trajectory.json")
        copy(oracle/"trial-1/agent/artifacts",task/"solution/artifact")
        write(oracle/"result.json",group_summary(oracle,{f"trial-{n}" for n in range(1,6)}))
    rows = read(root/"results/observations.json")
    last = {(r["model"],r["task"],r["repetition"]):r["source"] for r in rows}
    counts, selected, index = defaultdict(int),defaultdict(set),[]
    results = (HERE/"RESULTS.md").read_text()
    for r in rows:
        group = root/"task"/r["task"]/"trials"/r["model"]
        counts[group] += 1
        dest = group/f"trial-{counts[group]}"
        copy(HERE/r["source"],dest)
        terminal = last[r["model"],r["task"],r["repetition"]] == r["source"]
        if terminal:
            selected[group].add(dest.name)
        path = dest.relative_to(root).as_posix()
        index.append({k:r[k] for k in ("model","task","instance","repetition","source")}|{"terminal":terminal,"archived":path})
        results = results.replace("("+r["source"]+"/","("+path+"/")
    for group, trials in selected.items():
        write(group/"result.json",group_summary(group,trials))
    (root/"RESULTS.md").write_text(results)
    write(root/"evidence_index.json",index)
    data = read(root/"EFFECTS.json")
    qc = ["# Quality control","", f"The enrollment produced {len(last)} terminal positions, {len(rows)} provider attempts "
          f"and {data['assessable_slots']} assessable positions. The partial-authority comparator is a separate prior study.",
          "",f"The original Sol development screen returned {data['development_screen']}. The underlying sample is three sources.",
          "", "The three deterministic graders retain 35, 32 and 30 criteria and compare state, original evidence and report. "
          "The archive holds the independent oracle runs, alternative business paths, negative-control records, actual model-produced "
          "reports, terminal grades, tool returns, closing ledgers, and locked inputs. See the per-family design and the external verification receipt.",
          "", "The companion verification receipt records native clean-extraction replay, integrity checks, new independent databases "
          "and information-hygiene scanning. Unaffiliated professional adjudication and reproduction on a separate machine remain outstanding.",""]
    (root/"QC_REPORT.md").write_text("\n".join(qc))
    subprocess.run([sys.executable,"-B","research/score_sensitivity/audit.py"],cwd=root,check=True,capture_output=True)
    write(root/"MANIFEST.json",{p.relative_to(root).as_posix():sha(p) for p in sorted(root.rglob("*")) if p.is_file()})


def publish():
    dest = TOP/"deliverables"/NAME
    with tempfile.TemporaryDirectory(dir=dest.parent) as temp:
        work = Path(temp)
        root = work/"payload"
        stage(root)
        zpath = work/NAME
        write_zip(root,zpath)
        extracted = work/"unpacked"
        with zipfile.ZipFile(zpath) as zipped:
            assert zipped.testzip() is None
            zipped.extractall(extracted)
            for info in zipped.infolist():
                if info.external_attr >> 16 & 0o111:
                    (extracted/info.filename).chmod(0o755)
        interpreter = os.environ.get("RECEIPT_HARBOR_PYTHON",sys.executable)
        cmd = [interpreter,"-B","verify_archive.py"]
        if "RECEIPT_HARBOR_PYTHON" in os.environ:
            cmd.append("--harbor")
        checked = subprocess.run(cmd,cwd=extracted,text=True,capture_output=True)
        if checked.returncode:
            raise RuntimeError(checked.stdout+checked.stderr)
        receipt = json.loads(checked.stdout[checked.stdout.index("{"):])
        value = {"archive":NAME,"sha256":sha(zpath),"bytes":zpath.stat().st_size,"replay":receipt}
        os.replace(zpath,dest)
        write(dest.with_suffix(".verification.json"),value)
        dest.with_suffix(".zip.sha256").write_text(value["sha256"]+"  "+NAME+"\n")
    return value


if __name__ == "__main__":
    print(json.dumps(publish(),indent=2))
