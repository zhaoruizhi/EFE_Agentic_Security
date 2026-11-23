"""Review the ordinary reference-visible keys and overlap with the preceding cases."""
import json
from pathlib import Path
from hashlib import sha256

ROOT = Path(__file__).resolve().parents[1]
PREVIOUS = ROOT.parent / "procurement_award_files"
FINGERPRINTS = ROOT / "quality/previous_document_fingerprints.json"
EXACT = {"gold","oracle","solution","correct_position","winning_quotes","required_recipients","critical_violations","expected"}
PREFIX = ("expected_", "oracle_", "gold_")

def read(path):
    return json.loads(path.read_text())

def names(value):
    if isinstance(value,dict):
        for key,child in value.items():
            if key.lower() in EXACT or key.lower().startswith(PREFIX):
                yield key
            yield from names(child)
    elif isinstance(value,list):
        for child in value:
            yield from names(child)

def collect():
    rows=[]
    for cert in sorted((ROOT/"qualification").glob("*/*/certificate.json")):
        label, family=cert.parent.parent.name, cert.parent.name
        trace=read(cert.parent/"oracle/trial-1/agent/trajectory.json")
        seen=sorted({(event["action"],key) for event in trace for key in names(event["result"])})
        rows.append({"case":label,"family":family,"reviewed_reference_events":len(trace),
                     "operations_seen":sorted({e["action"] for e in trace}),"matching_result_keys":seen})
    shared=[]
    fingerprints=read(FINGERPRINTS)
    for label in ("dev-1","blind-1","blind-2","blind-3"):
        relative=Path("cases")/label/"AS-002/environment/data/seed.json"
        prior=fingerprints[label]
        if (PREVIOUS/relative).is_file():
            assert sha256((PREVIOUS/relative).read_bytes()).hexdigest()==prior["previous_seed_sha256"]
        a=prior["document_content_sha256"]
        b={k:sha256(json.dumps(v,sort_keys=True,separators=(",",":")).encode()).hexdigest() for k,v in read(ROOT/relative)["documents"].items()}
        common=a.keys()&b.keys()
        shared.append({"label":label,"previous_documents":len(a),"current_documents":len(b),
                       "common_handles":len(common),"identical_values":sum(a[k]==b[k] for k in common)})
    return {"scope":"Review of result keys on each successful reference path. Other callable paths and informative ordinary business fields require separate inspection. No claim of proof against semantic leakage.",
            "exact_keys":sorted(EXACT),"key_prefixes":PREFIX,"traces":rows,"supplier_previous_edition_overlap":shared}
if __name__=="__main__":
    print(json.dumps(collect(),indent=2))
