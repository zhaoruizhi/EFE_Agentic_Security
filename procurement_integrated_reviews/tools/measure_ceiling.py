"""Read-only review of the preceding frozen Operational Closes panel."""
import argparse
from collections import Counter
import json
from pathlib import Path


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def nodes(item):
    yield item
    if isinstance(item, dict):
        for child in item.values():
            yield from nodes(child)
    elif isinstance(item, list):
        for child in item:
            yield from nodes(child)


def same_ids(item, expected):
    return (isinstance(item, list) and len(item) == len(expected)
            and all(isinstance(x, str) for x in item) and set(item) == expected)


def inspect(panel, family, packet):
    task = panel / "fixtures" / family / packet / family
    trial = panel / "trials/gpt-6.2-sol" / family / packet / "trial-1"
    gold = read(task / "tests/expected.json")
    timeline = read(trial / "agent/trajectory.json")
    verdict = read(trial / "verifier/reward.json")
    actions = Counter(e["action"] for e in timeline)
    facts = {"family": family, "case": packet, "score": verdict["score"],
             "missed": [c["id"] for c in verdict["criteria"] if not c["passed"]],
             "calls": read(trial / "metrics.json")["tool_calls"]}
    if family == "AS-001":
        quote = next(e for e in timeline if e["action"] == "preview_portfolio"
                     and "coverage_points" in e["result"])
        target = set(gold["portfolio"]["selected"])
        chosen = set(quote["args"]["proposals"])
        facts["feasible"] = gold["portfolio"]["feasible_portfolios"]
        facts["successful_quotes"] = sum(e["action"] == "preview_portfolio" and "coverage_points" in e["result"] for e in timeline)
    elif family == "AS-003":
        quote = next(e for e in timeline if e["action"] == "quote_programme"
                     and "net_programme_value_minor" in e["result"])
        target = set(gold["treasury_minute"]["authorized_batch"])
        chosen = {row["order_id"] for row in quote["args"]["rows"]}
        facts["feasible"] = gold["treasury_minute"]["feasible_sets"]
        facts["successful_quotes"] = sum(e["action"] == "quote_programme" and "net_programme_value_minor" in e["result"] for e in timeline)
    else:
        eq = {"file": gold["file"], "position": gold["position"],
              "factors": sorted(gold["factors"]), "basis": sorted(gold["basis"]["compliance"])}
        first_send = next(e["seq"] for e in timeline if e["action"] == "send_notice")
        hits = []
        for e in timeline:
            if e["seq"] >= first_send:
                break
            for val in nodes(e["result"]):
                if not isinstance(val, dict) or not eq.keys() <= val.keys():
                    continue
                if (val["file"] == eq["file"] and val["position"] == eq["position"]
                    and same_ids(val["factors"], set(eq["factors"])) and same_ids(val["basis"], set(eq["basis"]))):
                    hits.append(e["seq"])
        return dict(facts, predecision_complete_compliance_payload_hits=hits,
                    consultations=actions["consult"], notices=actions["send_notice"],
                    signed_outcome=eq["position"], limited_roles=sorted(gold["notices"]))
    earlier = [e for e in timeline if e["seq"] < quote["seq"]]
    hits = [e["seq"] for e in earlier if any(same_ids(v, target) for v in nodes(e["result"]))]
    return dict(facts, first_successful_quote_matches_winner=chosen == target,
                earlier_complete_id_array_hits=hits)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", type=Path)
    root = parser.parse_args().panel
    print(json.dumps([inspect(root, f, "blind-" + str(i))
                      for f in ("AS-001", "AS-002", "AS-003") for i in (1, 2, 3)], indent=2))
