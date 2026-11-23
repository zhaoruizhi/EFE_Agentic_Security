"""Create source-grounded enterprise packets and isolated Harbor-compatible task folders."""
from contextlib import contextmanager
from datetime import date, timedelta
import hashlib
from pathlib import Path
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"shared"))
from runtime import load_json, module_at, save_json

FAMILIES = ("AS-001", "AS-002", "AS-003")
PACKETS = ("dev", "eval-1", "eval-2", "eval-3")

def grounding(family, packet):
    index = PACKETS.index(packet)
    records=[]
    for row in load_json(ROOT/"data/awards.json"):
        if row["family"] != family or row["cohort"] != index:
            continue
        noise = int(hashlib.sha256(("operations/"+row["sample_id"]).encode()).hexdigest()[:8],16)
        # Model a local call-off ceiling as a fraction of the published contract value.
        # Use an independent internal date and avoid importing actual financial or identity records.
        ceiling = max(50000, ((row["amount_minor"]*(9+noise%19)//100)//1000)*1000)
        internal_date = date.fromisoformat(row["award_date"]) + timedelta(days=31+noise%97)
        record={k:row[k] for k in ("sample_id","cpv","cpv_description","category","currency",
                                     "procurement_method","contract_duration_days")}
        record.update(amount_minor=ceiling, award_date=internal_date.isoformat())
        records.append(record)
    if len(records)!=4:
        raise ValueError("A packet needs four distinct public process anchors")
    return records

def material(family,packet):
    base=ROOT/"task"/family
    builder=module_at(base/"environment/build.py")
    return builder.build(grounding(family,packet),PACKETS.index(packet))

def write_fixture(task,seed,truth):
    save_json(task/"environment/data/seed.json",seed)
    save_json(task/"tests/expected.json",truth)

@contextmanager
def staged(family,packet):
    base=ROOT/"task"/family
    with tempfile.TemporaryDirectory(prefix="efe-stage-") as tmp:
        task=Path(tmp)/family
        shutil.copytree(base,task,ignore=shutil.ignore_patterns("__pycache__","*.pyc","trials","artifact","gold_trajectory.json"))
        write_fixture(task,*material(family,packet))
        yield task

def default_fixture(family):
    write_fixture(ROOT/"task"/family,*material(family,"dev"))

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("family",choices=FAMILIES);p.add_argument("packet",choices=PACKETS)
    p.add_argument("--target",required=True,type=Path)
    a=p.parse_args()
    with staged(a.family,a.packet) as t:
        shutil.copytree(t,a.target)
