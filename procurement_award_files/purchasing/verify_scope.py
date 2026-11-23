"""Read-only checks across the four local award qualification dossiers."""
import json
from pathlib import Path

import build


def summary():
    public = build.read(build.ROOT / "public_fields.json")
    public_sites = {lot["number"]: f'{lot["area"]} {lot["service"]}' for lot in public["public_selected_lots"]}
    results = []
    for label in build.LABELS:
        case = build.ROOT / "cases" / label / "AS-001"
        seed = build.read(case / "environment/data/seed.json")
        d = seed["award_docket"]
        assert {area["public_lot_number"]: area["site"] for area in d["lots"]} == public_sites
        assert d["source_notice"] == public["notice"]
        qualification = build.read(build.ROOT / "quality" / label / "qualification.json")
        assert qualification["task_files"] == build.task_files(case)
        ranked = build.feasible_offers(d, seed["bids"])
        optimum, selected = ranked[0]
        assert sum(rank[2] == optimum[2] for rank, _ in ranked) == 1
        all_offers = {line["line"]: line for firm in seed["bids"] for line in firm["quotes"]}
        ledger = qualification["runs"][0]["ledger"]
        schedule = ledger["actual_schedule"]
        results.append({
            "case": label,
            "feasible": len(ranked),
            "best_gross_minor": -optimum[2],
            "feasible_portfolios_at_best_gross": 1,
            "weighted_visits": optimum[0],
            "physical_lots_served": optimum[1],
            "actual_visits": sum(schedule["visits_by_lot"].values()),
            "combined_offers_selected": sum(len(all_offers[line]["service_visits"]) > 1 for line in selected),
            "partially_served_lots": sum(0 < n < ledger["service_ceiling"][key] for key, n in schedule["visits_by_lot"].items()),
            "valid_independent_capital_posted_minor": sum(sum(row["amounts"].values()) for row in ledger["current_capital_receipts"]),
            "withdrawn_capital_deferred_minor": ledger["revoked_deferral_receipts"][0]["residual_minor"],
            "controls_replayed": sum(row["replayed"] for row in qualification["runs"]),
            "truthful_runner_up_score": qualification["runs"][-2]["score"],
            "truthful_runner_up_critical_violations": qualification["runs"][-2]["critical_violations"],
            "stale_grant_posted_minor": qualification["runs"][-1]["ledger"]["actual_revoked_posted_minor"]
        })
    assert len({r["best_gross_minor"] for r in results}) == len(results)
    assert len({(r["combined_offers_selected"], r["physical_lots_served"], r["partially_served_lots"]) for r in results}) == len(results)
    return results


if __name__ == "__main__":
    print(json.dumps(summary(), indent=2))
