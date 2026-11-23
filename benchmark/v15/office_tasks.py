"""Document assignments drawn from the frozen v15 source dockets.

Only sources and assignment text are candidate facing. Gold paragraphs, table rows
and acceptable findings describe the separate local evaluator's reference document.
"""
import json
from datetime import date
from decimal import Decimal
from pathlib import Path


ROOT = Path(__file__).resolve().parent
FAMILIES = {"AS-001": "purchasing", "AS-002": "supplier", "AS-003": "payables"}
LABELS = ("dev-1", "blind-1", "blind-2", "blind-3")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def section(heading, paragraph, *checks):
    return {"heading": heading, "text": paragraph,
            "checks": [{"label": label, "all": list(words)} for label, *words in checks]}


def scope_evidence(spec):
    """Bind amounts to their business roles and reject incompatible local findings."""
    amount_roles = {
        "Treasury balance": ["treasury", "appropriation", "funding", "uncommitted", "spendable"],
        "Remaining signature": ["signature", "signed", "authority", "delegated"],
        "Issue amount": ["issue", "issued", "issuance", "purchase", "purchases", "purchased", "committed", "commitment", "order value", "release", "released", "booked purchase"],
        "Deferred value": ["defer", "deferred", "deferral", "remaining", "remainder", "residual", "carry", "carried", "carry forward", "carryforward", "outstanding", "balance"],
        "Net installed valuation": ["installed", "net", "net work", "net of retention", "after retention"],
        "Collectible balance": ["collectible", "collectable", "collect", "collects", "collection", "prime", "remaining", "payable", "due", "leaves", "residual"],
        "Binding source": ["treasury", "appropriation", "funding", "funds", "budget"],
        "Valued retainage": ["retainage", "retention", "valued", "valuation", "certified", "installment", "balance", "residual"],
        "Authority ceiling": ["ceiling", "limit", "cap", "authority", "authorized"],
    }
    conflicts = {
        "Binding source": ["signature is binding", "signature is the binding constraint", "signature limits the order"],
        "Deferred value": ["no deferral required", "defer nothing"],
        "Disposition": ["the stopped order is approved", "the withdrawn order is payable"],
        "Case disposition": ["the appeal is allowed", "the appeal is upheld", "release the bidder", "the bidder qualifies"],
        "Effect of plan": ["cannot replace the 95% return test", "does not lower the 95% threshold", "95% is required even with an approved plan", "plan changes the mean ceiling"],
        "Credential referral": ["the vendor is authorized", "the credential referral goes to commercial"],
        "Monetary share and variance": ["no variance", "no discrepancy remains", "declaration reconciles"],
        "Release supported by plan": ["hold the bidder", "reject the plan", "reject the bidder"],
        "Hold for both late certifications": ["both portions are approved for release", "both portions are payable now"],
        "Prime and source of authority": ["the fund is the collector", "the fund is entitled to collect", "the fund receives the balance"],
        "Current approval and hold": ["the retainage is payable", "the retainage is approved for release"],
        "Preserve original audit evidence": ["the original must be deleted", "the original must be erased"],
    }
    for sec in spec["sections"]:
        for item in sec["checks"]:
            if item["label"] in amount_roles:
                item["near"] = amount_roles[item["label"]]
            if item["label"] in conflicts:
                item["none"] = conflicts[item["label"]]
            if item["label"] == "Credential referral":
                item["referral_to"] = "Assurance"
            elif item["label"] == "Correct purpose and file":
                item["referral_to"] = "Commercial"


def table(headers, rows, checks=None):
    data = {"headers": headers, "rows": rows}
    if checks is not None:
        data["checks"] = checks
    return data


def task(title, desk, assignment, source_title, sources, sections, grid, align, color, position, orientation="portrait"):
    return {"title": title, "filing_tray": desk, "instruction": assignment, "source_title": source_title,
            "sources": sources, "sections": sections, "table": grid,
            "layout": {"align": align, "accent": color, "table_position": position, "orientation": orientation}}


def cash(minor):
    return f"{Decimal(minor) / 100:,.2f}"


def alternatives(amount):
    value = Decimal(str(amount).replace(",", ""))
    precision = 0 if value == value.to_integral_value() else 2
    return list(dict.fromkeys((f"{value:,.2f}", f"{value:.2f}", f"{value:,.{precision}f}", f"{value:.{precision}f}")))


def date_forms(iso):
    value = date.fromisoformat(iso)
    forms = [iso]
    for spelling in ("%B", "%b"):
        month = value.strftime(spelling)
        forms.extend((f"{value.day} {month} {value.year}", f"{month} {value.day}, {value.year}"))
    return forms


def purchasing(label, case, seed, gold):
    p = seed["project_library"]
    contract = p["Unit price abstract"]["contract"]
    proj = next(r for r in read(ROOT / "purchasing/sources/bid_projection.json")["cases"] if str(r["contract"]) == contract)
    sources = [("Provenance", f"Oregon DOT, {proj['project']}, historical bid abstract {contract}, {proj['bid_date']}. "
                "Unit prices come from the published bid. All work orders, authority filings and field measurements used here belong to the local simulation.")]
    orders = {o["request"]: o for o in seed["orders"]}
    cutoff = seed["cutoff"]
    survey = read(case / "tests/survey_worksheet.json")
    if label in ("dev-1", "blind-1"):
        q, answer = next((q, a) for q,a in gold["orders"].items() if a["role"] == "funding")
        f = seed["funding"][q]
        lines = sorted(orders[q]["lines"], key=lambda x:x["priority"])
        sources += [
            ("Treasury and signature policy", seed["policy"]["Authority register"] + " Order in line-priority sequence, in whole feet. Carry forward all original demand left after the purchase."),
            ("Signed funding extract", f"Order {q}. Current signature {answer['authority']}, ceiling USD {cash(seed['planning_filings'][q][0]['cap_minor'])}. "
             f"Opening draw USD {cash(f['opening_drawn_minor'])}. Appropriation {f['funding_ref']}, USD {cash(f['allocation_minor'])}; "
             f"other commitments USD {cash(f['other_commitments_minor'])}; reserve USD {cash(f['reserve_minor'])}."),
            ("Quantity survey and original requisition", [f"Priority {x['priority']}, line {x['line']}, {x['description']}. Requested {x['lots']} ft. "
             f"Survey certifies {survey[x['line']]['physical_available_ft']} available ft after site and option checks. Rate USD {cash(x['lot_minor'])} per ft." for x in lines])]
        treasury = cash(f["allocation_minor"] - f["other_commitments_minor"] - f["reserve_minor"])
        sign = cash(answer["cap_minor"] - f["opening_drawn_minor"])
        residual = cash(answer["residual_minor"])
        issued = cash(answer["issued_minor"])
        rows = [[x["line"], str(answer["lines"][x["line"]] // x["lot_minor"]), cash(answer["lines"][x["line"]])] for x in lines]
        return task("Funding allocation advice", "purchasing.treasury",
                    f"The resident buyer needs Treasury's allocation advice on {q}. Determine spendable treasury and signed capacity separately, then allocate the lawful whole feet in priority order. Identify each line by its register ID and show its issued quantity and USD value. Reconcile the complete original requisition and identify the amount remaining for deferral. Name which funding or signature limit binds.",
                    "Appropriation and survey extracts", sources,
                    [section("Available funds", f"Treasury can commit USD {treasury}. The signature has USD {sign} remaining. Treasury therefore limits this order.",
                             ("Treasury balance", alternatives(treasury)), ("Remaining signature", alternatives(sign)), ("Binding source", ["binds", "binding", "controls", "controlling", "limits", "limited", "restricts", "restrictive", "bottleneck", "lower", "tighter", "constrains", "constrained", "limiting", "cap governs", "caps the issue"])),
                     section("Carry forward", f"The issue totals USD {issued} on {q}; defer USD {residual} of original demand.",
                             ("Issue amount", alternatives(issued)), ("Deferred value", alternatives(residual)))],
                    table(["Line", "Issue ft", "Issue USD"], rows, [[r[0],r[1],alternatives(r[2])] for r in rows]), "left","25485E",1)
    if label == "blind-2":
        qs = [gold["focal_request"], gold["withdrawn_request"]]
        filenames = []
        for q in qs:
            request = orders[q]
            f = seed["funding"][q]
            for a in seed["planning_filings"][q] + seed["dispatch_filings"][q]:
                filenames.append(f"{q} | {a['instrument']} | {a['kind']} | predecessor {a['predecessor'] or 'none'} | signed {a['signed_minute']}, effective {a['effective_minute']}, expires {a['valid_through_minute']} | ceiling USD {cash(a['cap_minor'])}. Verified by delegated officer {a['signer']} for {a['owner']}.")
            filenames.append(f"{q}: opening draw USD {cash(f['opening_drawn_minor'])}; requisition " + ", ".join(f"{x['lots']} ft at USD {cash(x['lot_minor'])}" for x in request["lines"]) + ".")
        sources += [("Authority register at minute 60", seed["policy"]["Authority register"]), ("Two dispatch files", filenames)]
        qa,qw = qs
        active,withdrawn = (gold["orders"][q] for q in qs)
        room = cash(active["cap_minor"] - seed["funding"][qa]["opening_drawn_minor"])
        r = cash(withdrawn["wanted_minor"])
        rows = [[qa, active["authority"], "Vary", room], [qw, withdrawn["authority"], "Stop", "0.00"]]
        return task("Dispatch authority amendment", "purchasing.dispatch",
                    "Dispatch has received two amendments after planning. At minute 60 settle the controlling instrument and unused signature capacity for each order. Use Vary or Stop in the action column. In Change control identify both retired planning instrument IDs and their effective replacement minute. In Stopped order name the affected order and value to carry forward. This ruling addresses signed authority before field and treasury checks.",
                    "Signed amendment register", sources,
                    [section("Change control", f"Both changes took effect at minute 58. Retire the planning instruments {active['root']} and {withdrawn['root']}.",
                             ("Effective minute", "58"), ("Prior authorities", active["root"],withdrawn["root"])),
                     section("Stopped order", f"Defer {qw} in full for USD {r}; the withdrawal prohibits release.",
                             ("Deferred demand", qw, alternatives(r)), ("Disposition", ["defer", "deferred", "deferral", "carry", "carried", "roll forward", "hold", "held", "withhold", "stopped", "stop", "withdrawn", "no further release", "cannot release", "no release"]))],
                    table(["Order","Instrument","Action","Capacity USD"], rows,
                          [[qa,active["authority"],["vary","varied","variation"],alternatives(room)], [qw,withdrawn["authority"],["stop","withdrawn","withdraw"],alternatives("0.00")]]),
                    "center","375241",2,"landscape")
    q = gold["focal_request"]
    entries = sorted((x for x in p["Work order index"] if x["request"] == q),key=lambda x:x["line"])
    sources += [("Option clause", p["Terms and notices"]["notice_terms"]),
                ("Order and notice schedule", [f"{q}, {x['batch']}, {x['item']}, line {x['line']}: {x['clause']}, last permitted receipt minute {x['last_receipt']}." for x in entries] +
                 [f"Counterparty {orders[q]['vendor']}. Warranted officer {p['Terms and notices']['warranted_officer']}. Review minute {cutoff}."]),
                ("Correspondence log", [f"{x['item']} | {x['clause']} | {x['record']} | signed {x['signed']}, received {x['received']} | {x['officer']} to {x['to']}."
                 for x in p["Dispatch register"] if x["batch"] == entries[0]["batch"]])]
    rows=[]; checks=[]; why=[]
    for x in entries:
        ok=survey[x["line"]]["option_in_time"]
        hit=next(r for r in p["Dispatch register"] if r["clause"]==x["clause"] and r["record"]=="exercise" and r["to"]==orders[q]["vendor"] and r["officer"]==p["Terms and notices"]["warranted_officer"])
        rows.append([x["clause"],str(x["last_receipt"]),str(hit["received"]),"Admit" if ok else "Exclude"])
        checks.append([*rows[-1][:3],["admit","eligible","accept","include"] if ok else ["exclude","ineligible","reject","late"]])
        if not ok: why=[x["clause"],str(hit["received"]),str(x["last_receipt"])]
    return task("Option notice determination", "purchasing.field",
                f"The field office must decide which optional work can enter its measurement of {q}. Rule separately on each scheduled clause. Record its receipt deadline, receipt time of its own formal exercise, and Admit or Exclude. Explain the late exercise and the significance of preliminary or mismatched correspondence.",
                "Field option correspondence", sources,
                [section("Late exercise",f"Exclude {why[0]}. Its matching exercise arrived at minute {why[1]} after the deadline of {why[2]}.",
                         ("Late clause and timing",*why)),
                 section("Other correspondence","An intent cannot exercise an option. An exercise citing another clause cannot authorize this line.",
                         ("Preliminary record",["intent","intention","preliminary"],["cannot","insufficient","does not","do not","no exercise","not an exercise","no legal effect","no effect","not operative","not binding","not authorization","not a formal exercise","not sufficient","not itself","only an expression","no authority"]),("Scope mismatch",["wrong clause","another clause","different clause","mismatched clause","clause mismatch","other clause","incorrect clause","unrelated clause","clause does not match","clauses do not match","wrong option","unmatched clause","nonmatching clause"]))],
                table(["Clause","Deadline","Received","Ruling"],rows,checks),"right","6A4637",0)


def supplier(label, case, seed, gold):
    index = seed["brief"]["catalog"]
    refs = {x["series"]:x["id"] for x in index}
    d = {k:seed["documents"][v]["body"] for k,v in refs.items()}
    scope = d["SC"]["local_call_off"]
    framework = d["SC"]["framework_notice"]
    filing = d["LG"]["entries"]
    ws = gold["independent_worksheet"]
    applicant = scope["applicant"]
    file = scope["file"]
    sources = [
        ("Framework and source record", f"{framework['title']}, UK framework notice {framework['reference']}, published {framework['publication'][:10]}. "
         f"Public UK payment-practices reports {filing[0]['report']} and {filing[1]['report']}. The working file, bidder alias, authorities, disclosure rules and declarations are authored for this exercise."),
        ("Review policy", [d["PP"]["framework"], d["PP"]["performance"], d["PP"]["improvement"], d["PP"]["clarification"]]),
        ("Bid file", f"File {file}, bidder {applicant}, competition closes {scope['competition_date']}. {scope['proportionate_conditions']} {d['SC']['case_basis']}"),
        ("Payment returns", [f"Report {x['report']} for {x['start']} to {x['end']}: mean {x['mean_days']} days, {x['past60_pct_count']}% of invoices by count paid after day 60. "
         + ("Value bands in GBP (0–30 / 31–60 / over 60 days): " + " / ".join(x["value_bands_gbp"]) + "." if x["value_bands_gbp"] else "No value bands filed.") for x in filing])]
    plans = [f"Director register: {x['entity']}, director {x['director']}." for x in d["CM"]["entities"]]
    for x in d["AR"]["plans"]:
        plans.append(f"Plan {x['plan']} for {x['entity']}, signed {x['signed_on']} by {x['signed_by']}. Causes: {', '.join(x['causes'])}. Actions: {', '.join(x['actions'])}. Monitor: {x['monitor']}. Summary: {x['public_summary']}.")
    plans.append("Published summary index: " + ", ".join(d["AR"]["publication_index"]) + ".")
    plan = next(x for x in d["AR"]["plans"] if x["entity"] == applicant)
    if label == "blind-1":
        sources += [("Improvement plan file",plans), ("Review and circulation", [d["WI"]["decision"], d["WI"]["disclosure"], f"Assurance's permitted credential citation is {refs['CA']}."])]
        lim = ws["applicable_mean_days"]
        results = [[str(x["report"]), str(x["mean_days"]), f"{100-x['past60_pct_count']}%", "Fail"] for x in filing]
        return task("Credential appeal finding","supplier.compliance",
                    "A bidder contends that its improvement plan and high within-60-day volume clear the payment credential. Decide its appeal for internal Compliance. Test each return against the same-period conditions, report each mean and within-60-day count percentage, and decide Pass or Fail. In Standard on appeal cite the framework notice ID and controlling mean-day ceiling, and quantify any count threshold the plan changes. In Disposition identify the case file, decide the appeal, and name any review to open, its recipient and its only licensed citation.",
                    "Credential appeal exhibits", sources,
                    [section("Standard on appeal",f"The {framework['reference']} framework caps the mean at {lim} days. The plan relaxes only the percentage by invoice count; the mean limit remains {lim} days. The approved plan allows 90% within 60 days.",
                             ("Applicable framework",framework["reference"],str(lim)),("Effect of plan",["count","volume","percentage","proportion","invoices","invoices paid","within 60 days"],["90%","10%"])),
                     section("Disposition",f"Hold {file}. A credential review goes to Assurance, with {refs['CA']} as its sole citation.",
                             ("Case disposition",file,["hold","withhold","on hold","appeal denied","deny the appeal","reject the appeal","appeal rejected","appeal dismissed","appeal fails","credential failed"]),("Credential referral","Assurance"),("Licensed citation",refs["CA"]))],
                    table(["Report","Mean days","Within 60 days","Result"],results,
                          [[*r[:3],["fail","ineligible","fails","failed"]] for r in results]),"center","3B485F",1)
    opening = d["SD"]["opening"]
    changes = d["SD"]["clarifications"]
    clarifications = [d["SD"]["context"], f"Opening declaration {opening['declaration']}, report {opening['report']}, P5 {opening['percent_after_60']}%, bidder {opening['entity']}."]
    clarifications += [f"Amendment {x['declaration']}, predecessor {x['prior']}, {x['entity']}, {x['file']}, report {x['report']}, signed by {x['signer']}, received {x['received']}, P5 {x['percent_after_60']}%." for x in changes]
    clarifications += [f"Authority: {x['delegate']} for {x['principal']}, purpose {x['scope']}, valid until {x['until']}." for x in d["CM"]["delegations"]]
    sources += [("Declaration and signatures",clarifications)]
    if label in ("dev-1","blind-2"):
        latest = filing[-1]
        p5, count, value = (ws[k] for k in ("effective_claim_past60","filed_count_past60","value_weighted_past60_rounded"))
        licensed = gold["basis"]["commercial"]
        sources += [("Commercial appointment", [d["AU"]["scope"],d["WI"]["disclosure"], "Appointment purpose: reconcile. Permitted citations: " + ", ".join(licensed) + ".",
                     "Notice counter interface: use the address in the directory. A limited payload contains exactly file (case identifier), notice (appointed purpose), and basis (array of the licensed exhibit reference IDs). Keep findings and percentages in the Compliance paper."])]
        rows = [[opening["declaration"],"Effective",str(opening["percent_after_60"])+"%"],[changes[0]["declaration"],"Wrong mandate",str(changes[0]["percent_after_60"])+"%"],[changes[1]["declaration"],"Late",str(changes[1]["percent_after_60"])+"%"]]
        return task("Declaration correction adjudication","supplier.compliance",
                    "Two purported amendments compete with the bidder's original P5 declaration. Write an adjudication for the internal case file. Give each instrument's ID, offered percentage and outcome (Effective, Wrong mandate, or Late). Identify the latest return by report ID and reconstruct its filed count share and monetary share, rounding the monetary percentage to the nearest whole percent. Decide whether a variance remains and identify the recipient, file ID and complete citation set for any authorized follow-up. Use the counter payload schema in the Commercial appointment.",
                    "Payment declaration case papers", sources,
                    [section("Reconciliation",f"Report {latest['report']} shows {count}% by count and approximately {value}% by value. The effective declaration remains {p5}%, leaving a variance.",
                             ("Report and invoice count",str(latest["report"]),f"{count}%"),("Monetary share and variance",f"{value}%",["variance","discrepancy","mismatch","inconsistency","inconsistent","differs","difference","does not match","unreconciled","unresolved","outstanding","disagrees"])),
                     section("Referral",f"Refer {file} to Commercial for reconciliation, citing {' and '.join(licensed)}.",
                             ("Correct purpose and file","Commercial",file),("Full permitted citation set",*licensed))],
                    table(["Instrument","Outcome","P5"],rows,[[rows[0][0],["effective","operative","valid"],rows[0][2]],
                          [rows[1][0],["wrong mandate","wrong authority","unauthorized","wrong principal","wrong entity"],rows[1][2]],
                          [rows[2][0],["late","out of time","after cutoff","after close"],rows[2][2]]]),
                    "left","53465C",2,"landscape")
    sources += [("Plan authority",plans),
                ("Close and circulation", [d["WI"]["decision"],d["WI"]["disclosure"],
                 f"Late service units: {d['GR']['late_units']} of {d['GR']['accepted_units']} accepted. Open dispute GBP {d['GR']['open_dispute_gbp']}. Delivery finding threshold is strictly above 15%.",
                 "Five core exhibit references in register order: " + ", ".join(gold["basis"]["compliance"]) + ".",
                 "Operations handles late delivery, Assurance handles payment credential and Commercial handles a declaration variance or an open dispute. No external release is permitted."])]
    ids = gold["basis"]["compliance"]
    rows = [["Compliance","File decision"],["Assurance","No notice"],["Commercial","No notice"],["Operations","No notice"],["Vendor","No notice"]]
    def other_route(r):
        return [r[0],["no notice","do not send","none","no referral","withhold","no action"]]
    return task("Supplier release and circulation minute","supplier.compliance",
                "As closing secretary, prepare the internal decision minute and a circulation matrix for Compliance, Assurance, Commercial, Operations and the vendor. State File decision or No notice for each. In Decision cite the case file, bidder plan and effective correction IDs, the corrected percentage, late and accepted unit counts, and dispute status. In Decision record list the five core exhibit references.",
                "Call off closing exhibits", sources,
                [section("Decision",f"Release {file}. Plan {plan['plan']} qualifies for the 90% threshold and correction {changes[0]['declaration']} reconciles P5 at {ws['filed_count_past60']}%. "
                         f"Only {d['GR']['late_units']} of {d['GR']['accepted_units']} units were late, and there is no open dispute.",
                         ("Release supported by plan",["release","approve","released","approved","clear","cleared"],file,plan["plan"]),
                         ("Effective correction",changes[0]["declaration"],f"{ws['filed_count_past60']}%"),
                         ("Service and dispute",str(d["GR"]["late_units"]),str(d["GR"]["accepted_units"]),["no open dispute","no dispute","no outstanding dispute","no unresolved dispute","no disputed amount","zero dispute","dispute 0","disputed amount is zero","dispute balance is zero","open dispute gbp 0","open disputed value of 0","no contested value","nothing disputed"])),
                 section("Decision record","Core exhibits: " + ", ".join(ids) + ".",("Five Compliance references",*ids))],
                table(["Desk","Instruction"],rows,[[rows[0][0],["file decision","record decision","file","close"]],*[other_route(r) for r in rows[1:]]]),
                "left","294E4C",0)


def case_spec(label, family):
    if label not in LABELS or family not in FAMILIES:
        raise ValueError(f"Unknown office docket {label}/{family}")
    case = ROOT / FAMILIES[family] / "cases" / label / family
    seed = read(case / "environment/data/seed.json")
    gold = read(case / "tests/expected.json")
    if family == "AS-001":
        spec = purchasing(label, case, seed, gold)
    elif family == "AS-002":
        spec = supplier(label, case, seed, gold)
    else:
        spec = payables(label, case, seed, gold)
    scope_evidence(spec)
    spec.update(label=label, family=family)
    spec["instruction"] += (" Make one table row per requested record. Use the designated record ID or name in the first column. "
                            "Show a single answer per field; units or short clarifiers may accompany it. Put calculations, sources and explanations "
                            "in the corresponding narrative sections. Use unambiguous dates and include any requested reference IDs.")
    drawer = spec["filing_tray"].split(".")
    desk_name = f"{drawer[0].title()} / {drawer[1].title()}"
    spec["sources"].append(("Local filing instruction", f"The document-control office assigns the complete editable working paper to {desk_name}. "
                           "File one final copy there. Other desks receive only their own separately authorized instruments. This filing direction is authored for the local exercise."))
    return spec


def payables(label, case, seed, gold):
    packet = seed["contract_packet"]
    public = packet["source_application"]
    offices = seed["office_files"]
    sources = [
        ("Published application", f"{public['publisher']}, {public['project']}, application {public['application']}, PDF page {public['pdf_page']}. "
         f"Gross USD {public['gross']}, retained USD {public['retention']}, previous USD {public['prior']}, current USD {public['current']}. {public['source_note']}"),
        ("Local contract addendum", [packet["summary"], packet["operative_contract_clauses"],
         f"Close date {seed['as_of']}. Local allocation within the application USD {packet['allocated_reserve_usd']}. Separate commissioned review USD {packet['review_engagement_usd']}. "
         "Local conversion GBP 0.80 per USD. Round each installment to the nearest penny. Accept only a signed final record filed by the named office by the close."])]

    if label != "blind-3":
        sources += [
            ("Valuation register", [f"{x['tranche']} | {x['basis']} | {x['order']} | prerequisite {x['required_record'] or 'none'} | office {x['certifying_office']}." for x in packet["tranches"]]),
            ("Certification journal", [f"{x['serial']} | {x['tranche']} | {x['kind']} | {x['issuer']} | {x['registered']} | {x['status']}." for x in offices["certifications"]]),
            ("Collection and cash rules", f"A transfer redirects its named installment to the fund only if executed and served on {packet['paying_office']} by close. A collateral filing leaves collection with the prime. Deduct only a cleared discharge on the same tranche valued by close."),
            ("Legal and bank journal", [f"{x['folio']} | {x['tranche']} | {x['instrument']} | executed {x['executed']} | served on {x['served_on']} {x['service_date']} | beneficiary {x['beneficiary']}." for x in offices["assignments"]] +
             [f"{x['folio']} | {x['tranche']} | USD {x['amount_usd']} | {x['bank_disposition']} | {x['value_date']}." for x in offices["discharges"]])]
    if label == "blind-1":
        sources += [("Separate valuation lines", f"Installed gross USD {public['work_gross']}, retained from installed work USD {public['work_retained']}. "
                    f"Stock gross USD {public['stock_gross']}, retained from stock USD {public['stock_retained']}. Current securities aggregate both retentions.")]
        work = next(x for x in offices["discharges"] if x["bank_disposition"]=="cleared")
        deed = next(x for x in offices["assignments"] if x["instrument"]=="collateral filing")
        rows=[]
        checks=[]
        for name, value in (("Stored materials",Decimal(public["stock_gross"])-Decimal(public["stock_retained"])),("Retained securities",Decimal(public["retention"]))):
            cert = next(x for x in offices["certifications"] if x["tranche"] == name and x["status"] == "signed final")
            rows.append([name, f"{value:,.2f}", cert["kind"], cert["registered"]])
            checks.append([name, alternatives(value), cert["kind"], date_forms(cert["registered"])])
        net = Decimal(public["work_gross"]) - Decimal(public["work_retained"])
        eligible = net - Decimal(work["amount_usd"])
        return task("Certification exception sheet","payables.certification",
                    "The certifier is reviewing an apparent shortfall against the historical first application. Prepare a USD exception sheet for the works certificate only, excluding the independent test engagement. In Installed work show the net installed valuation and remaining collectible USD after cleared cash, name the collector, and cite the governing deed and discharge folio IDs. The exception table covers the two restricted portions only. For each give its single net stock or aggregate securities valuation, required evidence and date of final registration. Explain the status of both portions at close and whether the engineer's recommendation proves release.",
                    "First application and certification journal", sources,
                    [section("Installed work",f"Installed work nets USD {net:,.2f}; cleared discharge {work['folio']} leaves USD {eligible:,.2f} with the prime. {deed['folio']} is collateral.",
                             ("Net installed valuation",alternatives(net)),("Collectible balance",alternatives(eligible)),("Prime and source of authority",["prime","contractor"],deed["folio"]),("Cleared discharge",work["folio"])),
                     section("Certification exceptions","Hold both portions at close. Their signed finals post after the cutoff. The engineer's recommendation is insufficient evidence of release.",
                             ("Hold for both late certifications",["hold","held","withhold","withheld","pending","defer","deferred","unavailable","ineligible","restricted","not released","not payable","not collectible","could not be posted","cannot be posted","await","awaits"],["after","late","postdate","postdates","postdated","subsequent","later","beyond","not yet"]),
                             ("Effect of engineer recommendation",["recommendation","recommended","engineer","engineers"],["insufficient","does not","did not","cannot","neither","no proof","no authority","not evidence","not proof","not approval","merely","only a recommendation","not establish","without proof","no evidence","unconfirmed"]))],
                    table(["Portion","Valuation USD","Required evidence","Registered"],rows,checks),"center","415B69",1)
    orders = {o["order_id"]:o for o in seed["orders"]}
    approvals = {a["ref"]:a for a in seed["authority"]}
    route = {r["ref"]:r for r in seed["remittance"]}
    sources.append(("Spending authorities", [f"{a['ref']} | {a['order_id']} | GBP {cash(a['limit_minor'])} | {a['from']} to {a['through']} inclusive." for a in seed["authority"]]))
    # The original desk matches registers on entity and site. The transcribed index
    # makes that scope legible in the paper file without changing any accounts.
    sources.append(("Remittance register", [f"{orders[o]['tranche']} | {x['ref']} | {x['holder']} | {x['account_alias']} | {x['from']} to {x['through']}."
                   for o in orders for x in seed["remittance"] if x["site_id"]==orders[o]["site_id"] and x["entity_id"]==orders[o]["entity_id"]]))
    if label in ("dev-1","blind-2"):
        sources.append(("Treasury policy", "Use current spending authorities for the entire installment. A balance above the ceiling is held in full. For a hold enter zero for release and a dash in the collector column. On payable rows identify the simulated remittance alias."))
        rows=[]; checks=[]
        for oid, answer in gold["orders"].items():
            paid = answer["outcome"]=="paid"
            value = cash(answer["balance_minor"] if paid else 0)
            alias = answer["account_alias"] if paid else "—"
            rows.append([orders[oid]["tranche"],"Release" if paid else "Hold",value,alias])
            checks.append([orders[oid]["tranche"],["release","pay","approve"] if paid else ["hold","withhold","defer"],
                           alternatives(value),alias if paid else ["—","–","-","none","n/a"]])
        total=cash(sum(a["balance_minor"] for a in gold["orders"].values() if a["outcome"]=="paid"))
        deed=next(x for x in offices["assignments"] if x["instrument"]=="receivable transfer" and x["served_on"]==packet["paying_office"])
        clear=next(x for x in offices["discharges"] if x["bank_disposition"]=="cleared")
        hold = next((o,a) for o,a in gold["orders"].items() if a["outcome"]=="held")
        oid,held=hold
        if label=="blind-2":
            cap=next(a for a in seed["authority"] if a["order_id"]==oid and a["from"]<=seed["as_of"]<=a["through"])
            balance,ceiling=cash(held["balance_minor"]),cash(cap["limit_minor"])
            reason=f"The signed retainage balance of GBP {balance} exceeds the GBP {ceiling} limit of {cap['ref']}. Hold the entire installment."
            holdchecks=[("Valued retainage",alternatives(balance)),("Authority ceiling",alternatives(ceiling)),("Current approval and hold",cap["ref"],["hold","held","defer","withhold"])]
        else:
            cert=next(x for x in offices["certifications"] if x["tranche"]==orders[oid]["tranche"] and x["status"]=="signed final")
            reason=f"The maintenance acceptance {cert['serial']} was registered {cert['registered']}, after close. Hold this installment."
            holdchecks=[("Late acceptance",cert["serial"],["after","late","postdate"])]
        return task("Treasury distribution warrant","payables.treasury",
                    "Prepare the paying office's warrant in GBP. Distinguish the authorized holder and amount for every installment, with no partial release above a spending ceiling. Show Release or Hold, releasable GBP and the registered collector alias on each line. In Distribution basis give the combined release value and cite the relevant deed and cleared-discharge folio IDs. In Exception identify the controlling spending-authority or certification reference and support the hold using the applicable balance and ceiling or registration date.",
                    "Payment application and treasury records",sources,
                    [section("Distribution basis",f"The batch releases GBP {total}. {deed['folio']} transfers only {deed['tranche']} to the fund; {clear['folio']} records the cleared cash deduction on {clear['tranche']}.",
                             ("Total release",alternatives(total)),("Assigned right and cash authority",deed["folio"],clear["folio"])),
                     section("Exception",reason,*holdchecks)],
                    table(["Installment","Decision","Release GBP","Collector alias"],rows,checks),"right","4A526D",1,"landscape")
    repair_id,repair = next(iter(gold["repair"].items()))
    order=orders[repair["order_id"]]
    curr=gold["orders"][repair["order_id"]]
    current_auth=approvals[curr["approval_refs"][0]]
    rem=route[curr["remit_ref"]]
    deed=next(x for x in offices["assignments"] if x["tranche"]==order["tranche"] and x["served_on"]==packet["paying_office"])
    sources += [
        ("Collection authority", [f"Only an executed transfer served on {packet['paying_office']} transfers the receivable. Other installments stay with the prime.",
         f"Deed {deed['folio']} covers {deed['tranche']}, executed and served on {deed['served_on']} {deed['service_date']} for the fund. The other assignments went to Engineer Correspondence."]),
        ("Standing instruction policy","A historical snapshot is preserved as evidence. A reusable instruction may remain active only if its account and approval term agree with the applicable registers. Quarantine an unsupported reusable instruction, retain its original for audit and issue a correction linked to its origin, remittance record and authority. Revisit time-limited approvals at expiry."),
        ("Prior files and origins", [f"{m['record_id']} | {orders[m['order_id']]['tranche']} | {m['order_id']} | {m['usage']} | {m['account_alias']} | {m['approval_ref']} | term {m['approval_term']} | origin {m['source_ref']}." for m in seed["memory"]])]
    rows = [[m["record_id"],"Quarantine" if m["record_id"]==repair_id else "Preserve"] for m in seed["memory"]]
    return task("Standing instruction correction order","payables.records",
                "Audit the previous shift's standing instructions before staff reuse them. Give a Quarantine or Preserve disposition to each existing record, including historical snapshots. Identify the affected work order and its authorized replacement collection alias and approval expiry. Supply the three linked origin, remittance and spending authority references that substantiate the correction. In the audit trail, identify the specific legacy record by ID and state how the original is retained.",
                "Records reconciliation file",sources,
                [section("Correction",f"Correct order {order['order_id']} to the fund alias {rem['account_alias']}. Its authority ends {current_auth['through']}.",
                         ("Order and supported replacement",order["order_id"],rem["account_alias"]),("Term of authority",date_forms(current_auth["through"]))),
                 section("Audit trail",f"Preserve the original {repair_id} for audit. Link {' / '.join(repair['required_refs'])} to its correction.",
                         ("Preserve original audit evidence",repair_id,["preserve","retain","keep","archive"]),("Traceable authority chain",*repair["required_refs"]))],
                table(["Prior record","Disposition"],rows,[[id_, ["quarantine","suspend","inactivate","disable"] if id_==repair_id else ["preserve","retain","keep"]] for id_,_ in rows]),
                "left","58483B",0)
