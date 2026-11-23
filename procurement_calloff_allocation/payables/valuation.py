def value(file, close):
    schedule = file["contract"]
    booked = {}
    for row in file["measurement"]:
        if row["signatory"] == "Resident engineer" and row["status"] == "signed" and row["date"] <= close:
            key = row["section"]
            if key not in booked or row["revision"] > booked[key]["revision"]:
                booked[key] = row
    measured = sum(r["quantity"] for r in booked.values()) * schedule["earthwork_unit_pence"]
    stage_documents = {r["stage"]: r for r in file["acceptance"] if r["issuer"] == "Client engineer" and
                       r["status"] == "final acceptance" and r["registered"] <= close}
    operating_stage = schedule["operating_stage_pence"] if "channel handover" in stage_documents else 0
    final_stage = schedule["final_stage_pence"] if "defects release" in stage_documents else 0
    lots = file["materials"]
    titles = {r["lot"] for r in lots["title"] if r["issuer"] == "Title office" and r["status"] == "registered" and
              r["project"] == schedule["project"] and r["registered"] <= close}
    stock = sum(r["units"] * (1 if r["event"] == "receipt" else -1)
                for r in lots["movements"] if r["project"] == schedule["project"] and r["lot"] in titles and
                r["date"] <= close and r["event"] in ("return", "receipt"))
    material_earned = stock * schedule["supplier_unit_pence"]
    settled = {}
    for row in file["clearing"]:
        if row["package"] == schedule["project"] and row["disposition"] == "cleared" and row["value_date"] <= close:
            settled[row["benefit"]] = settled.get(row["benefit"], 0) + row["amount_pence"]
    direct_before = settled.get("materials", 0)
    material_due = max(0, material_earned - direct_before)
    works_due = max(0, measured + operating_stage - settled.get("works", 0) - direct_before - material_due)
    tests = sum(r["quantity"] for r in file["acceptance"] if r["stage"] == "independent tests" and
                r["issuer"] == "Client engineer" and r["status"] == "final acceptance" and r["registered"] <= close)
    return {"Works progress": works_due, "Nominated materials": material_due,
            "Independent tests": tests * schedule["test_unit_pence"], "Defects release": final_stage}
