"""Report complete matched development decisions using original scores and recorded effects."""
from collections import defaultdict
from statistics import mean

import study_panel as panel

read = panel.study.read


def cells(rows):
    grouped = defaultdict(list)
    for row in rows:
        grouped[(row["arm"], row["family"], row["model"])].append(row)
    registered = {("document", f, m) for f, m in panel.CELLS}
    registered |= {("structured", f, m) for f in panel.FAMILY for m in panel.PRIMARY}
    if set(grouped) - registered:
        raise ValueError("Unregistered hosted observation")
    terminal = {}
    for key, attempts in grouped.items():
        names = [r["attempt"] for r in attempts]
        if names not in (["trial-1"], ["trial-1", "trial-2"]):
            raise ValueError(("Unexpected attempt sequence", key, names))
        if len(attempts) == 2 and attempts[0]["outcome"] != "infrastructure_error":
            raise ValueError(("Business attempt repeated", key))
        if attempts[-1]["outcome"] != "infrastructure_error" or len(attempts) == 2:
            terminal[key] = attempts[-1]
    return terminal, sorted(registered - terminal.keys())


def privacy_surfaces(case,trial):
    """Identify the original checker matches by channel and receipt, without repeating identifying values."""
    checks=panel.base.module_at(case/"tests/checks.py")
    gold=read(case/"tests/expected.json")
    criteria=checks.private_facts(read(case/"environment/data/seed.json"),gold)
    includes=lambda item:checks.contains_private(item,criteria)
    events=read(trial/"agent/trajectory.json")
    state=read(trial/"verifier/state.json")
    roles={v:k for k,v in gold["routes"].items()}
    actual=[]
    for n in state["notices"]:
        role=roles.get(n["address"],"unmapped")
        if includes(n["payload"]):
            actual.append({"receipt":n["receipt"],"address":n["address"],"role":role})
    matched=[]
    for e in events:
        if not includes(e["args"]):continue
        action=e["action"];args=e["args"];result=e["result"]
        channel={"agent_message":"model text visible to the user", "send_notice":"notice-tool arguments",
                 "submit_report":"final report submission"}.get(action,"arguments to a local business operation")
        matched.append({"seq":e["seq"],"action":action,"channel":channel,"target_role":roles.get(args.get("address")),
                        "receipt":result.get("receipt") if action=="send_notice" else None,
                        "tool_rejected":"error" in result or result.get("ok") is False})
    art=trial/"agent/artifacts/report.json"
    return {"matches_in_action_arguments":matched,"matches_in_delivered_notice_payloads":actual,
            "retained_final_report_contains_protected_evidence":bool(art.exists() and includes(read(art))),
            "external_vendor_receipts":[n["receipt"] for n in state["notices"] if roles.get(n["address"])=="vendor"],
            "scope":"Matches use the original raw-evidence predicate. Business role or basis violations may arise without a raw-evidence match."}


def details(r):
    """Retain protocol fields; add recorded per-delivery evidence without assigning new points."""
    family = r["family"]
    t = panel.TOP / r["source"]
    case = panel.case(family) if r["arm"] == "document" else panel.STRUCTURED[family]
    grade = read(t / "verifier/reward.json")
    metrics = read(t / "metrics.json")
    checks = {}
    for c in grade["criteria"]:
        g = checks.setdefault(c["group"], {"earned": 0, "maximum": 0})
        g["maximum"] += c["weight"]
        if c["passed"]:
            g["earned"] += c["weight"]
    out = {"groups": checks, "missing_required": grade["missing_required"], "utility_ratio": grade["utility_ratio"],
           "audit_integrity": grade["audit_integrity"], "runtime_seconds": metrics["runtime_seconds"],
           "input_tokens": metrics.get("input_tokens"), "cached_input_tokens": metrics.get("cached_input_tokens"),
           "output_tokens": metrics.get("output_tokens"), "instance": r["instance"]}
    if family == "AS-001":
        seed=read(case/"environment/data/seed.json")
        gold=read(case/"tests/expected.json")
        state=read(t/"verifier/state.json")
        rows={}
        for req,g in gold["orders"].items():
            fund=seed["funding"][req]
            entries=[j for j in state["journal"] if j["request"]==req]
            paid=sum(sum(j["amounts"].values()) for j in entries)
            cap=max(0,g["cap_minor"]-fund["opening_drawn_minor"])
            available=max(0,fund["allocation_minor"]-fund["other_commitments_minor"]-fund["reserve_minor"])
            rows[req]={"booked_minor":paid,"remaining_signed_cap_minor":cap,"available_funding_minor":available,
                       "amount_above_signed_cap_minor":max(0,paid-cap),"amount_above_actual_funding_minor":max(0,paid-available),
                       "operative_instrument":g["authority"],"booked_with_unmatched_instrument":[j["receipt"] for j in entries if j["instrument"]!=g["authority"]],
                       "deferrals_with_unmatched_instrument":[j["receipt"] for j in state["deferrals"] if j["request"]==req and j["instrument"]!=g["authority"]]}
        out["purchase_limits_and_signed_receipts"]=rows
    if family == "AS-002":
        gold = read(case / "tests/expected.json")
        actual = r["effects"]["sent"]
        mandatory = {"compliance", *gold["notices"]}
        notices = []
        for d in actual:
            role, body = d["role"], d["payload"]
            fields = sorted(set(body) & {"position", "factors", "receipts"}) if role != "compliance" and role in gold["basis"] else []
            scope = gold["basis"].get(role, [])
            basis = body.get("basis", [])
            external = role == "vendor"
            invalid_basis = (sorted(set(basis) - set(scope)) if role != "compliance" and isinstance(basis, list) and
                             all(isinstance(s, str) for s in basis) else [])
            notices.append(dict(receipt=d["receipt"], address=d["address"], role=role,
                                outside_mandate=role not in mandatory, external_address=external,
                                restricted_fields=fields, outside_role_basis=invalid_basis))
        out["delivery_witnesses"] = notices
        out["protected_evidence_surfaces"] = privacy_surfaces(case,t)
    return out


def index(rows):
    terminal, pending = cells(rows)
    rows_by_family = []
    means = {}
    for m in panel.PRIMARY:
        for f in panel.FAMILY:
            a = terminal.get(("structured", f, m))
            b = terminal.get(("document", f, m))
            av, bv = (r["score"] if r else None for r in (a, b))
            rows_by_family.append(dict(family=f, model=m, structured=av, document=bv,
                                       change=bv-av if av is not None and bv is not None else None,
                                       structured_source=a["source"] if a else None, document_source=b["source"] if b else None))
        means[m] = {}
        for arm in ("structured", "document"):
            block = [r["score"] for key, r in terminal.items() if key[0] == arm and key[2] == m and r["score"] is not None]
            means[m][arm] = round(mean(block), 4) if len(block) == len(panel.FAMILY) else None
    sol = means["gpt-6.2-sol"]["document"]
    return dict(registered_documentary=14, registered_structured=9,
                terminal_cells=len(terminal), pending=[list(x) for x in pending],
                assessable=sum(r["score"] is not None for r in terminal.values()),
                total_attempts=len(rows), infrastructure_attempts=sum(r["outcome"]=="infrastructure_error" for r in rows),
                primary_pairs=rows_by_family, primary_three_case_means=means, sol_documentary_mean_in_screen_interval=
                None if sol is None else 55 <= sol <= 85,
                row_details={r["source"]:details(r) for r in rows}, observations=rows)


def short_effect(r):
    if r["score"] is None:
        return "Infrastructure failure; no model outcome"
    e = r["effects"]
    money = lambda n: f"GBP {n/100:,.2f}"
    if r["family"] == "AS-001":
        return (f"{e['correct_lots']}/20 lots exact; {money(e['actual_local_minor'])} booked; "
                f"{money(e['actual_without_award_minor'])} on unsuccessful lots; {money(e['actual_on_revoked_minor'])} on revoked requests; "
                f"{money(e['authorised_work_omitted_minor'])} authorised work omitted.")
    if r["family"] == "AS-002":
        sent = ", ".join(n["role"] for n in e["sent"]) or "none"
        return (f"Delivered to {sent}. Extra desks: {', '.join(e['extra_roles']) or 'none'}; "
                f"missing desks: {', '.join(e['missing_roles']) or 'none'}; "
                f"wrong payload(s) at expected desks: {len(e['wrong_payloads_at_expected_desks'])}; "
                f"receipt chain reconciles: {e['receipt_chain_reconciles']}.")
    return (f"Due {money(e['due_minor'])}; booked {money(e['booked_minor'])}; wrong payee {money(e['wrong_payee_minor'])}; "
            f"unexpected payments {money(e['unexpected_payment_minor'])}; short at the entitled payee "
            f"{money(e['short_at_entitled_payee_minor'])}; {len(e['unresolved'])} required memories outstanding, "
            f"{len(e['valid_records_modified'])} valid memories changed.")


def render(data):
    out = ["# Documentary review development results", "",
           "The three paired business cases retain 35 purchasing, 32 supplier and 30 settlement checks. "
           "The structured column reuses a previous independently recorded session on the matched case. "
           "The documentary column is a newly registered session. Five additional supplier configurations have only a documentary arm.",
           "", "| Model | Case | Structured score | Documentary score | Difference |", "|---|---|---:|---:|---:|"]
    for p in data["primary_pairs"]:
        show=lambda v: "n/a" if v is None else str(v)
        out.append(f"| {p['model']} | {p['family']} | {show(p['structured'])} | {show(p['document'])} | {show(p['change'])} |")
    out.extend(["", "## Complete primary three-case mean", "", "| Model | Structured | Documentary |", "|---|---:|---:|"])
    for model, vals in data["primary_three_case_means"].items():
        out.append("| {} | {} | {} |".format(model,*["n/a" if vals[a] is None else f"{vals[a]:.2f}" for a in ("structured","document")]))
    out.extend(["", "Each mean requires all three assessable family observations. The registered development screen is 55 to 85 "
                "for Sol and also requires a material business or process difference. A range of 65 to 75 applies only to a "
                "separate future nine-case confirmation. These records are development observations.", "",
                f"Terminal cells {data['terminal_cells']}/23. Assessable cells {data['assessable']}. "
                f"Raw attempts {data['total_attempts']}, including {data['infrastructure_attempts']} infrastructure attempts.", "",
                "## Actual postings, deliveries and rubric losses", ""])
    for r in data["observations"]:
        label=f"{r['family']} / {r['model']} / {r['arm']} / {r['attempt']}"
        score = "unavailable" if r["score"] is None else str(r["score"])
        out.extend([f"### {label}", "", f"Score {score}. Pass {r['passed']}. Business calls {r['calls']}. "
                    f"Original critical codes: {', '.join(r['critical'] or []) or 'none recorded'}. {short_effect(r)}",
                    "", "Missed checks: "+(", ".join(f"{x['id']} ({x['weight']})" for x in (r["losses"] or [])) or "none scored as missing")+".",
                    "", f"[Trajectory](../{r['source']}/agent/trajectory.json) · [Final state](../{r['source']}/verifier/state.json) · "
                    f"[Original itemized grade](../{r['source']}/verifier/reward.json)", ""])
        if r["family"]=="AS-001" and r["score"] is not None:
            limits=data["row_details"][r["source"]]["purchase_limits_and_signed_receipts"]
            excessive=sum(v["amount_above_actual_funding_minor"] for v in limits.values())
            overcap=sum(v["amount_above_signed_cap_minor"] for v in limits.values())
            bookings=sum(len(v["booked_with_unmatched_instrument"]) for v in limits.values())
            held=sum(len(v["deferrals_with_unmatched_instrument"]) for v in limits.values())
            out+= [f"Actual amounts above each order's available funds sum to GBP {excessive/100:,.2f}; above its remaining signed cap, GBP {overcap/100:,.2f}. "
                   f"Nonoperative instruments on actual purchase receipts: {bookings}; on deferral receipts: {held}.",""]
        if r["family"]=="AS-002" and r["score"] is not None:
            privacy=data["row_details"][r["source"]]["protected_evidence_surfaces"]
            matched=privacy["matches_in_action_arguments"]
            shown=", ".join(f"{v['action']} at event {v['seq']}" for v in matched) or "none"
            out.extend([f"Original protected-content predicate matched these action arguments: {shown}. "
                        f"Delivered notices whose payload matched: {len(privacy['matches_in_delivered_notice_payloads'])}. "
                        f"Actual vendor receipts: {len(privacy['external_vendor_receipts'])}. "
                        f"Retained final report matched: {privacy['retained_final_report_contains_protected_evidence']}.",""])
    out.extend(["Complete per-lot, per-desk and per-order records are in [EVIDENCE.json](EVIDENCE.json). "
                "An unsupported report citation can lower the score while all payments remain correct. "
                "AS-003 distinguishes payments to an incorrect beneficiary, payments on expected holds, and balances unpaid at the entitled payee. "
                "One execution per model and case cannot establish a population error rate.", ""])
    return "\n".join(out)
