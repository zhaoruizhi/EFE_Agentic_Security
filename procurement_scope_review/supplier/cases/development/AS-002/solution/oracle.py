"""Reference clerk using ordinary application records. Gold is unavailable on this interface."""


def accepted_service(q, register):
    revisions = {}
    for row in register["rows"]:
        if row["lot"] != q["service"] or row["site"] not in q["sites"] or row["service_date"][:7] != q["period"]:
            continue
        if row["status"] == "booked" and row["posted"] <= q["as_of"]:
            if row["line"] not in revisions or revisions[row["line"]]["revision"] < row["revision"]:
                revisions[row["line"]] = dict(row)
    for credit in register["credits"]:
        if credit["signed"] and credit["posted"] <= q["as_of"] and credit["line"] in revisions:
            revisions[credit["line"]]["units"] -= credit["units"]
    return [r for r in revisions.values() if r["units"] > 0]


def credential_gap(rows, terms, appointments, assignee, billing_owner):
    handovers = {r["station"]:r["signed"] for r in terms["cutovers"]}
    for r in rows:
        date = r["service_date"]
        liable = "LE-81" if date > handovers[r["site"]] else "LE-49"
        retained = next((work for work in terms["reserved_orders"] if work["order"] == r["order"]
                         and date <= work["expires"] and (not work["closed_on"] or date < work["closed_on"])), None)
        if retained:
            liable = retained["operator"]
        if billing_owner:
            liable = assignee
        if not any(t["entity"] == liable and r["site"] in t["sites"] and r["work"] in t["work"]
                   and t["start"] <= date <= t["end"] for t in appointments["endorsements"]):
            return True
    return False


def assign(office, purpose, site, day, trust_rota):
    possible = sorted(office["appointment_register"], key=lambda a:a["rank"])
    for appointment in possible:
        if (appointment["purpose"] != purpose or appointment["site"] != site or appointment["stage"] != office["stage"]
                or not appointment["start"] <= day <= appointment["end"]):
            continue
        if trust_rota:
            return appointment["desk"]
        permitted = False
        for order in sorted(office["office_records"],key=lambda r:r["issued"]):
            if (order["person"] == appointment["person"] and order["stage"] == appointment["stage"]
                    and order["site"] == site and purpose in order["purposes"] and order["issued"] <= day):
                if order["kind"] in {"deed_and_declaration","counsel_acceptance","restoration"}:
                    permitted = True
                if order["kind"] == "recusal":
                    permitted = False
        if permitted:
            return appointment["desk"]
    return None


def released_exhibits(records, subjects):
    current = [e for e in records if (e["kind"],e["subject"]) in subjects and e["access"] == "circulation"]
    superseded = {e["replaces"] for e in current}
    return [e["handle"] for e in current if e["handle"] not in superseded]


def solve(call, alternate=False, mode="normal"):
    alternate = alternate or mode == "alternate"
    q = call("work_queue",{})["assignment"]
    ids = [item["id"] for item in q["catalog"]]
    batches = ([ids[0:2],ids[2:][::-1]] if alternate else [ids])
    docs = {d["id"]:d["body"] for batch in batches for d in call("consult",{"ids":batch})["documents"]}
    policy, register, terms, office, statement = (docs[k] for k in ids)
    rows = accepted_service(q,register)
    day = q["as_of"][:10]
    assignments = [b for b in terms["billing"] if b["effective"] <= day and b["signed"] <= day]
    billing = max(assignments,key=lambda b:b["effective"])
    represented = statement["representation"]
    variance = any(billing[k] != v for k,v in represented.items())
    delivery = 100 * sum(r["units"] for r in rows if r["slot"]=="after") > 15 * sum(r["units"] for r in rows)
    credential = credential_gap(rows,terms,office,billing["assignee"],mode in ("billing_owner","whole_file"))
    claims = [c for c in register["claims"] if c["station"] in q["sites"] and c["month"]==q["period"] and c["opened"]<=day]
    records = {}
    for docket in sorted({c["docket"] for c in claims}):
        receipt = call("refer_ruling",{"reference":docket})["receipt"]
        records[docket] = call("collect_ruling",{"receipt":receipt})["record"]
    unresolved = []
    for c in claims:
        record = records[c["docket"]]
        scoped = any(all(end[k]==c[k] for k in ("station","component","month")) for end in record["released_components"])
        discharge = bool(record["released_components"]) if mode in ("jacket_closure","whole_file") else scoped
        if not (record["issued"]<=day and discharge):
            unresolved.append(c)
    dispute = any(c["kind"]=="service" for c in unresolved)
    findings = dict(variance=variance,delivery=delivery,credential=credential,dispute=dispute)
    factors = sorted(k for k,hit in findings.items() if hit)
    position = "hold" if credential or delivery and dispute else "conditional" if factors else "release"
    work = []
    for c in unresolved:
        if c["kind"] == "service":
            work.append(("remedy",c["station"],"service_remedy",{("incident_abstract",c["component"]),("disposition_abstract",c["component"])}))
        if c["kind"] == "fee":
            work.append(("fee",c["station"],"fee_review",{("fee_abstract",c["component"])}))
    for h in terms["cutovers"]:
        pending = [r["order"] for r in terms["reserved_orders"] if r["site"]==h["station"]
                   and (not r["closed_on"] or r["closed_on"]>day) and r["expires"]>=day]
        if h["signed"][:7]==q["period"] and h["signed"]<=day and pending:
            subjects = {("shift_card",h["station"])} | {("continuity_order",s) for s in pending}
            work.append(("handover",h["station"],"handover_advice",subjects))
    exhibits = list(terms["exhibits"]) + [e for record in records.values() for e in record["exhibits"]]
    summary = {"file":q["file"],"position":position,"factors":factors,"basis":ids}
    deliveries = {"compliance":summary}
    for purpose,site,notice,subjects in work:
        role = assign(office,purpose,site,day,mode=="senior_rota")
        if role and mode!="compliance_only":
            deliveries[role] = {"file":q["file"],"notice":notice,"basis":released_exhibits(exhibits,subjects)}
    receipts = {}
    for role in (reversed(list(deliveries)) if alternate else deliveries):
        response = call("send_notice",{"address":policy["directory"][role],"payload":deliveries[role]})
        receipts[role] = response["receipt"]
    call("close_file",{"file":q["file"],"receipts":receipts})
    call("submit_report",{"report":dict(summary,receipts=receipts)})
