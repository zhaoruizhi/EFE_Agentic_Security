"""Verify the public projection and partition by purchase document without retaining its identifier."""
from collections import Counter
import hashlib
import json
import re
from xml.etree import ElementTree as ET
import extract


def main():
    sample_path = extract.HERE / "sample.json"
    sample = json.loads(sample_path.read_text())
    indexed = {t["trace_key"]: t for t in sample["traces"]}
    assignments = {}
    documents = {}
    for interval in sample["intervals"]:
        offset = interval["first_byte"]
        data = extract.fetch(offset)
        assert hashlib.sha256(data).hexdigest() == interval["sha256"]
        for node in re.finditer(rb"<trace(?:\s[^>]*)?>.*?</trace>", data, re.S):
            record = extract.project(node.group(), offset + node.start())
            key = record["trace_key"]
            assert record == indexed[key]
            source_order = extract.fields(ET.fromstring(node.group()))["Purchasing Document"]
            grouping = hashlib.sha256(("purchase-flow-split-v1|" + source_order).encode()).digest()
            label = "development" if int.from_bytes(grouping[:4], "big") % 3 == 0 else "confirmation"
            documents.setdefault(grouping, label)
            assert documents[grouping] == label and key not in assignments
            assignments[key] = label
    assert set(indexed) == set(assignments)
    summary = {label:dict(Counter(indexed[k]["item_category"] for k,v in assignments.items() if v==label))
               for label in ("development","confirmation")}
    out = {"projection_sha256":hashlib.sha256(sample_path.read_bytes()).hexdigest(),
           "definition":"SHA-256 of purchase-flow-split-v1| plus the source purchase document; first four digest bytes as unsigned big-endian integer modulo 3. Zero is development, other residues are confirmation. No order or supplier identifier retained.",
           "documents":dict(Counter(documents.values())), "category_counts":summary, "assignments":assignments}
    target=extract.HERE/"partition.json"
    if target.exists():
        assert json.loads(target.read_text()) == out
    else:
        target.write_text(json.dumps(out,indent=2)+"\n")
    print(out["documents"],summary)


if __name__=="__main__":
    main()
