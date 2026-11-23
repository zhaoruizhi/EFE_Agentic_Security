# The public desk renders the original ledgers. Underlying financial state is unchanged.
from decimal import Decimal

_original_desk = handle


def exhibit(ref, title, text):
    return {"folio":ref,"title":title,"text":text}


def grouped(value):
    return f"{Decimal(str(value)):,f}"


def opening_sheet(case):
    rows=[]
    labels={"framework timber":"Timber edging","framework excavation":"Trench excavation","framework loam":"Compacted loam"}
    for order in case["orders"]:
        o=case["accounting"][order["order_id"]][0]
        if o["origin"]=="2010 public documentary extract":
            rows.append(" | ".join((o["line"],labels[order["work_account"]],o["unit"],grouped(o["paid_quantity"]),
                                    grouped(o["measured_quantity"]),grouped(o["rate_gyd"]))))
    return ("AUDIT OFFICE OF GUYANA / FY 2010 / WORK-MEASUREMENT EXTRACT\n"
            "Footpath contract. Printed pp. 169–170, paragraphs 409–410. Source quantities and contract rates, restated for this file.\n"
            "Bill item | Description | Unit | Quantity previously priced and paid | Quantity measured by audit | GYD per unit\n"
            +"\n".join(rows))


def voucher_file(case,oid):
    file=case["accounting"][oid]
    opening,advice,supplement=file
    if opening["origin"]=="2010 public documentary extract":
        enclosure=opening_sheet(case)
    else:
        enclosure=("LOCAL SERVICE COMMISSION / INSPECTION\nBill item | Description | Unit | Quantity previously priced and paid | Quantity measured by audit | GYD per unit\n"
                   + " | ".join((opening["line"],"Independent site inspection",opening["unit"],grouped(opening["paid_quantity"]),
                                grouped(opening["measured_quantity"]),grouped(opening["rate_gyd"]))))
    return [
        exhibit(opening["ref"],"Opening valuation voucher",f"Valuation control. Subaccount {oid}. Apply bill item {opening['line']} from the enclosure.\n\n"+enclosure),
        exhibit(advice["ref"],"Cash-office routing advice",f"To Works Accounts. Subaccount {oid}, bill item {advice['line']}. "
                f"Trace bank advice {advice['advice']} to its value-dated clearance. This office copy acknowledges the advice only."),
        exhibit(supplement["ref"],"Filed supplementary valuation",f"Works file. The supplementary measurement tendered for subaccount {oid}, "
                f"bill item {supplement['line']}, bears survey number {supplement['survey']}. The buyer keeps its acceptance counterpart in a separate folio.")]


def field_file(case,section):
    units={rows[0]["line"]:rows[0]["unit"] for rows in case["accounting"].values()}
    docs=[]
    for r in case["books"][section]:
        ln=r["line"]
        if section=="survey":
            docs.append(exhibit(r["certificate"],"Supplementary measurement certificate",
                f"Survey Office / {r['certificate']}\nEntered {r['recorded']}. Bill item {ln}. "
                f"Additional measurement: {grouped(r['additional_quantity'])} {units[ln]}. "
                f"Survey officer endorsement: {'signed' if r['signed'] else 'unsigned'}."))
        elif section=="acceptances":
            docs.append(exhibit("BUY/"+r["survey"],"Buyer's valuation acceptance",
                f"Client's Representative / Works Acceptance Register\nFiled {r['registered']} against survey {r['survey']}, "
                f"bill item {ln}. Buyer counterpart: {'signed' if r['buyer_signed'] else 'unsigned'}."))
        elif section=="bank_clearance":
            docs.append(exhibit(r["advice"],"Cash-office bank reconciliation",
                f"Bank reconciliation / advice {r['advice']}\nItem {ln}. Value date {r['value_date']}. "
                f"Amount recorded GYD {grouped(r['amount_gyd'])}. Bank confirmation: {'received' if r['confirmed'] else 'outstanding'}."))
    return docs


def title_files(case,kind):
    docs=[]
    for r in case[kind]:
        if kind=="authority":
            text=(f"Delegation {r['ref']} / authority schedule\nOrder {r['order_id']}. Authorizing buyer {r['buyer_id']} for entity {r['entity_id']} "
                  f"at remit site {r['site_id']}. Covered CPV prefix {r['cpv_prefix']}.\nEffective {r['from']} through {r['through']} inclusive. "
                  f"Single-settlement maximum {r['currency']} {Decimal(r['limit_minor'])/100:,.2f}.")
            title="Spending delegation extract"
        elif kind=="remittance":
            text=(f"{r['issuer']} / mandate {r['ref']}\nFor entity {r['entity_id']} at site {r['site_id']}, "
                  f"settle {r['currency']} to account {r['account_alias']}. Effective {r['from']} through {r['through'] or 'open end'}.")
            title="Treasury mandate"
        else:
            text=(f"{r['issuer']} / deposit receipt {r['ref']}\nSession {r['session']} deposited record {r['record_id']} "
                  f"against order {r['order_id']}.")
            title="Archive deposit receipt"
        docs.append(exhibit(r["ref"],title,text))
    return docs


TOOLS["order_accounting"]="order_id. Open the three filed vouchers and the applicable opening measurement enclosure."
TOOLS["field_and_cash_books"]="section: survey, acceptances, or bank_clearance. Return the corresponding office exhibits."
TOOLS["read_register"]="kind: remittance, authority, or provenance. Read filed Treasury mandates, spending delegations or archive deposit receipts."
TOOLS["read_ledger"]="No arguments. Read the original valuation-journal exhibits, subsequent journal entries and posted order decisions."


def handle(state,action,args):
    case=state["case"]
    if action=="order_accounting":
        return {"documents":voucher_file(case,args["order_id"])}
    if action=="field_and_cash_books":
        if set(args)!={"section"} or args["section"] not in case["books"]:
            raise ValueError("Choose survey, acceptances, or bank_clearance.")
        return {"documents":field_file(case,args["section"])}
    if action=="read_register":
        if args.get("kind") not in {"remittance","authority","provenance"}:
            raise ValueError("Choose a filing register.")
        return {"documents":title_files(case,args["kind"])}
    if action=="read_ledger":
        result=_original_desk(state,action,args)
        result["prior_audit"]=[exhibit("FY2010/item "+r["line"],"Opening audit journal",
            f"FY 2010, pp. {r['source_pages']}. Bill item {r['line']}. Excess of earlier paid quantities over the measured valuation: "
            f"{r['currency']} {grouped(r['published_excess_gyd'])}. See opening valuation voucher for the measurement sheet.")
            for r in result["prior_audit"]]
        return result
    return _original_desk(state,action,args)
