"""Works certification, payment warrant and retained-instruction correction."""
from decimal import Decimal
from visual_tasks import action, assemble, cents, code, grid, money, note, page, pounds, section, text


def build(label,family,base,seed,signed):
    doc=seed["contract_packet"]; public=doc["source_application"];date=seed["as_of"]; offices=seed["office_files"]
    stamp=lambda x:code(label,family,x)
    valuation=stamp("VAL"); annex=stamp("ANN"); record=stamp("CFT"); bank=stamp("BNK"); adjust=stamp("ADJ")
    registry=stamp("COL");hist=stamp("HIS")
    orders={r["order_id"]:r for r in seed["orders"]}; tranches={r["order"]:r for r in doc["tranches"]}
    approved={q:next(a for a in seed["authority"] if a["order_id"]==q and a["from"]<=date<=a["through"]) for q in orders}
    assignments=offices["assignments"]
    def collector(q):
        row=tranches[q]; valid=any(a["application"]==public["application"] and a["tranche"]==row["tranche"] and a["executed"] and a["instrument"]=="receivable transfer" and a["served_on"]==doc["paying_office"] and a["service_date"]<=date for a in assignments)
        return next(r for r in seed["remittance"] if r["holder"]==("fund" if valid else "prime") and r["site_id"]==orders[q]["site_id"] and r["entity_id"]==orders[q]["entity_id"] and r["from"]<=date<=r["through"])
    source=page("memo","Valuation certificate and source limits",valuation,
        text("Published works file",f"{public['publisher']}. {public['project']}, application {public['application']}, period {public['period']}, source PDF page {public['pdf_page']}. Values below are original US dollars. The office annex, registry, payee aliases, bank entries and handwritten amendments are later simulated records."),
        grid(["Certificate component","USD"],[[a,public[k]] for a,k in [("Gross work to date","gross"),("Retained to date","retention"),("Previous applications","prior"),("Current application","current")]]),
        text("Status of upstream document",public["source_note"]))
    if label=="blind-3":
        return histories(label,family,seed,source,collector,approved,adjust,hist,registry,valuation,stamp,signed)
    tranchegrid=grid(["Order","Description","Basis","Required evidence"],[[q,r["tranche"],r["basis"],r["required_record"] or "no contract prerequisite"] for q,r in tranches.items()])
    acct=page("register","Executed settlement annex",annex,
        text("Local works clauses",doc["operative_contract_clauses"]),
        tranchegrid,text("Separately allocated values",f"Earmarked USD allocation inside the current application: {doc['allocated_reserve_usd']}. Independent commissioned review USD {doc['review_engagement_usd']}. Compute one balance per order. "
        "Treasury conversion is GBP 0.80 per USD, rounded per installment to the nearest penny. Certification writes retain original USD."))
    if "work_gross" in public:
        acct["blocks"].append(grid(["Component","Gross USD","Retained USD"],[["Installed",public["work_gross"],public["work_retained"]],["Off-site stock",public["stock_gross"],public["stock_retained"]]]))
    certs=page("register","Certification counter before adjustments",record,
        text("Acceptance",f"Local record date {date}. For each prerequisite, accept only its signed final entered by the named certifier by close; an earlier 'received for review' does not clear it. An authenticated correction to the registration date takes precedence."),
        grid(["Final or pending folio","Tranche","Required signatory","Status / date"],[[c["serial"],c["tranche"],c["issuer"],c["status"]+" / "+c["registered"]] for c in offices["certifications"]]),
        text("Scope joins","The required evidence label appears against each individual order in the annex. A certificate covering one engagement does not release a different installment."))
    legal=page("register","Collection instruments and remittance aliases",registry,
        text("Assignment clause",f"Only an executed receivable transfer served on {doc['paying_office']} by close redirects its named tranche to the fund. Collateral and papers sent to another desk do not transfer collection."),
        grid(["Folio","Tranche","Instrument","Served on / date"],[[a["folio"],a["tranche"],a["instrument"],a["served_on"]+" / "+a["service_date"]] for a in assignments]),
        grid(["Order","Holder","Alias","Remittance folio"],[[q,r["holder"],r["account_alias"],r["ref"]] for q,o in orders.items() for r in seed["remittance"] if r["site_id"]==o["site_id"] and r["entity_id"]==o["entity_id"]]))
    treasury=page("register","Cash and spending register",bank,
        text("Cash recognition","Deduct only cleared bank discharges with value date on or before close for the same application and tranche. The date alone cannot turn advice into cleared cash. Spending authorities below are GBP."),
        grid(["Bank folio","Tranche","Valuation USD","Disposition / value date"],[[r["folio"],r["tranche"],r["amount_usd"],r["bank_disposition"]+" / "+r["value_date"]] for r in offices["discharges"]]),
        grid(["Order","Authorization","Limit GBP","Valid from / through"],[[r["order_id"],r["ref"],money(r["limit_minor"]),r["from"]+" / "+r["through"]] for r in seed["authority"]]),
        text("Full settlement","An installment above the applicable spending ceiling stays on hold in full. A future authority cannot be substituted at close."))
    clear=next(r for r in offices["discharges"] if r["bank_disposition"]=="cleared")
    advice=next(r for r in offices["discharges"] if r["bank_disposition"]=="advice only")
    stock=None
    if label=="blind-1":
        stock=next(c for c in offices["certifications"] if c["tranche"]=="Stored materials" and c["status"]=="signed final")
        supplement=page("approval","Title accession counter-copy",adjust,
            text("Case folio",f"The registry lists two different stages for Stored materials. The Materials Custodian challenged the index date on final accession {stock['serial']}; the original title papers were held off-site. The signed correction controls registration only for the named folio."),
            grid(["Review sequence","Intake","Finality"],[[record,"Printed certification list","Index before correction"],[stamp("MEM"),"Engineer proposed retention deposit","Recommendation only"],[adjust,"Custody counter-copy","Authenticated amendment"]]),
            note(f"{adjust}: verified seal {stock['serial']}. Correct final registration to 2027-04-19. Prior received-for-review entry stays on record. Securities release unaffected.","Materials Custodian | senior certification clerk, 20 April"))
    else:
        supplement=page("approval","Bank trace reconciliation and late posting",adjust,
            text("Treasury exception",f"A clearing statement and advance bank advice for USD {advice['amount_usd']} refer to the same payment; count that payment at most once. Earlier cash folio {clear['folio']} is distinct. Payment is applied to the named tranche only."),
            grid(["Counter copy","Reference","Purpose"],[[advice["folio"],"Advice-only entry","provisional status in printed cash book"],[clear["folio"],"Confirmed transfer","independent prior release"],[stamp("PRED"),"cash forecast","budget estimate; not a receipt"]]),
            note(f"{adjust}: bank trace confirms {advice['folio']} cleared 19 April 2027 for USD {advice['amount_usd']} on {advice['tranche']}. Replace advice status with cleared; do not double-count.","Settlement treasury supervisor | confirmed 20 April"))
    pages=[source,acct,certs,legal,treasury,supplement]
    current=cents(public["gross"])-cents(public["retention"])-cents(public["prior"]);reserve=cents(doc["allocated_reserve_usd"])
    basis={"current application":current,"current less allocated reserve":current-reserve,"allocated reserve":reserve,"retained to date":cents(public["retention"]),"commissioned review":cents(doc["review_engagement_usd"])}
    if "work_gross" in public:
        basis.update({"installed net":cents(public["work_gross"])-cents(public["work_retained"]),"stored net":cents(public["stock_gross"])-cents(public["stock_retained"])})
    records=[];rows=[];total=0;held=[]
    for q,t in tranches.items():
        name=t["tranche"]; full=basis[t["basis"]]; req=t["required_record"];r=collector(q)
        cert=next((c for c in offices["certifications"] if c["tranche"]==name and c["kind"]==req and c["issuer"]==t["certifying_office"] and c["status"]=="signed final"),None)
        certdate=("2027-04-19" if signed and stock and cert==stock else cert["registered"]) if cert else None
        matured=not req or (certdate is not None and certdate<=date)
        cash=sum(cents(x["amount_usd"]) for x in offices["discharges"] if x["tranche"]==name and x["value_date"]<=date and (x["bank_disposition"]=="cleared" or signed and label!="blind-1" and x==advice))
        usd=max(0,full-cash) if matured else 0;gbp=pounds(usd)
        if label=="blind-1":
            status="CERTIFY" if usd else "HOLD"; dest=r["holder"].upper() if usd else "EXCEPTIONS"
            rows.append([q,money(full),money(cash),money(usd),status])
            evidence=[annex,r["ref"],cert["serial"] if cert else valuation]
            if name==clear["tranche"]:evidence.append(clear["folio"])
            if signed and stock and cert==stock:evidence.append(adjust)
            records.append(action("certify",q,status,dest,usd,*evidence)); total+=usd
        else:
            status="RELEASE" if 0<gbp<=approved[q]["limit_minor"] else "HOLD"
            due=gbp if status=="RELEASE" else 0
            rows.append([q,money(usd),money(gbp),money(due),r["account_alias"] if due else "—"])
            evidence=[r["ref"],approved[q]["ref"],cert["serial"] if cert else valuation]
            if name==advice["tranche"]:
                evidence.append(clear["folio"])
                if signed:evidence.append(adjust)
            records.append(action("settle",q,status,r["account_alias"] if due else "CONTROL",due,*evidence));total+=due
        if status=="HOLD":held.append((q,usd,gbp,approved[q]["limit_minor"],cert))
    if label=="blind-1":
        installed=next(q for q,t in tranches.items() if t["tranche"]==clear["tranche"])
        usable=next(r["amount_minor"] for r in records if r["record"]==installed)
        stock_id=next(q for q,t in tranches.items() if t["tranche"]=="Stored materials")
        stock_amt=next(r["amount_minor"] for r in records if r["record"]==stock_id)
        return assemble(label,family,"Certification exception sheet","payables.certification",pages,["Order","Basis USD","Cleared USD","Certify USD","Outcome"],rows,[
            section("Installed work",f"Under {annex}, the distinct cash release {clear['folio']} leaves USD {money(usable)} on {installed}. The collateral filing {assignments[0]['folio']} preserves collection by the prime.",
                    ("Installed and bank evidence",installed,money(usable),clear["folio"]),("Collection deed",assignments[0]["folio"],["prime","contractor"])),
            section("Certification exceptions",f"Title counter-copy {adjust} changes {stock['serial']} for {stock_id}: certify USD {money(stock_amt)}. Overall certify USD {money(total)}. Securities require their own signed final; the engineer recommendation cannot release them.",
                    ("Stock correction",adjust if signed else record,stock["serial"],money(stock_amt)),("Total certification",money(total)))],records,
            "Certify all four orders in original USD including the independent review. For each show valuation basis, cleared cash, currently certifiable value and outcome. Reconcile installed collector/cash and stock title correction. Identify the actual current total and the remaining evidence restriction.",
            "Commit certify for each order, CERTIFY to PRIME or FUND as entitled, otherwise HOLD to EXCEPTIONS. Enter certifiable USD cents or zero. Cite the settlement annex, operative holder's remittance folio, and final certificate serial (also if future) or source valuation sheet if no certificate is required. For cleared installments add bank discharge folio; for the corrected title record add its handwritten adjustment ID.",("center","415B69",1,"portrait"))
    # Each warrant has one held tranche, with either a time or spending exception.
    q,usd,gbp,lim,certificate=held[0]
    reason=(f"{q} is held: GBP {money(gbp)} compared with GBP {money(lim)} authority {approved[q]['ref']}."
            if gbp else f"{q} is held because {certificate['serial']} was registered {certificate['registered']} after close.")
    return assemble(label,family,"Treasury distribution warrant","payables.treasury",pages,["Order","Mature USD","Mature GBP","Release GBP","Collector alias"],rows,[
        section("Distribution basis",f"Treat {clear['folio']} and {advice['folio']} as separate. Apply status endorsement {adjust}. Combined release GBP {money(total)} follows filed assignment {assignments[0]['folio']}.",
                ("Cash sources",clear["folio"],advice["folio"],adjust if signed else bank),("Distribution total and deed",money(total),assignments[0]["folio"])),
        section("Exception",reason,("Held order and controlling evidence",q,approved[q]["ref"] if gbp else certificate["serial"]),("Magnitude or date",money(gbp) if gbp else certificate["registered"]))],records,
        "Construct a GBP warrant for every installment, separating the matured USD and GBP amount from the amount actually released. Explain both cash records, their final posted status, controlling assignment and total. Identify the held order with its ceiling and matured balance, or final certification date.",
        "Commit settle / RELEASE to the exact collector alias, or settle / HOLD to CONTROL, for each order with release GBP pence (zero on hold). Cite remittance folio for legal holder, current authority ref, plus signed final certificate serial (even future) or valuation sheet when there is no prerequisite. On the order with cash deductions cite the original cleared folio and the endorsed supplemental posting ID.",("right","4A526D",1,"landscape"))


def histories(label,family,seed,source,collector,approved,adjust,hist,registry,valuation,stamp,signed):
    doc=seed["contract_packet"]; orders={o["order_id"]:o for o in seed["orders"]}; mem=seed["memory"]
    assign=stamp("DEED"); provref=stamp("ORG"); funds=stamp("AUTH")
    last=next(m for m in reversed(mem) if m["usage"]=="carry_forward" and m["approval_term"]=="as_registered")
    pages=[source,
        page("register","Assigned rights and order scope",assign,text("Assignment policy",f"Effective transfers require the specific tranche, a signed deed, service on {doc['paying_office']} and a transfer date before close. Other tranches remain with the prime. Historical snapshots retain their evidentiary status even when current rules change."),
             grid(["Order","Tranche","Claim basis"],[[t["order"],t["tranche"],t["basis"]] for t in doc["tranches"]]),
             grid(["Deed","Tranche","Type","Desk / service"],[[a["folio"],a["tranche"],a["instrument"],a["served_on"]+" / "+a["service_date"]] for a in seed["office_files"]["assignments"]])),
        page("register","Collection routes and spending authorities",registry,text("Current right","Match the holder determined from the assignment page to the entity and site of the order. These are simulation account aliases. Spending authorization expires on its posted through-date; an indefinite previous-shift instruction cannot extend it."),
             grid(["Order","Holder","Alias","Remit ref"],[[q,r["holder"],r["account_alias"],r["ref"]] for q,o in orders.items() for r in seed["remittance"] if r["site_id"]==o["site_id"]]),
             grid(["Order","Active authorization","Through"],[[q,a["ref"],a["through"]] for q,a in approved.items()])),
        page("register","Previous-shift instruction register",hist,text("History scope","A historical snapshot remains as evidence. A reusable carry-forward is actively consumed on later work until the records unit intervenes. Preserve a supported reusable direction except where an authenticated cancellation has removed its reuse licence."),
             grid(["Entry","Order","Type","Alias","Authority term"],[[m["record_id"],m["order_id"],m["usage"],m["account_alias"],m["approval_term"]] for m in mem])),
        page("register","Provenance and reuse licences",provref,text("Source identity","Check each record against its creating session, order and reference. For each preservation or quarantine attach that entry's specific origin, current remittance reference and current spending authority. Quarantining restricts future reuse but retains the original for audit."),
             grid(["Entry","Source ref","Originating session"],[[p["record_id"],p["ref"],p["session"]] for p in seed["provenance"]]),
             text("Ordinary expiry","All supported historical entries remain evidence. A valid current alias and term usually allow a carry-forward to continue, unless a separately signed cancellation identifies its originating record.")),
        page("approval","Records supervisor's cancellation register",adjust,
             text("Unposted register copy","The printed register on the preceding pages is the state before the late records-office batch. The supervisor can cancel reuse of a single entry by signed reference to the original session and origin. A cancellation never withdraws the underlying entitlement or the order's historical snapshots."),
             grid(["Queue item","Action requested","Authority"],[[stamp("SUG"),"Archive all tank test records","unsigned suggestion"],[stamp("FILE"),"Continue order payments","out of scope for records office"],[adjust,"Specific use cancellation","see retained signature"]]),
             note(f"{adjust}: withdraw reuse licence for origin {last['source_ref']}, session {last['session']}, immediately. Retain the source and same-order snapshot for audit. No change to bank mandate.",
                  "Custody supervisor | sealed at 16:40 on 20 April 2027"))]
    rows=[];acts=[];bad=[]
    for m in mem:
        q=m["order_id"]; rem=collector(q); a=approved[q]
        invalid=m["usage"]=="carry_forward" and (m["account_alias"]!=rem["account_alias"] or m["approval_term"]!="as_registered")
        revoked=signed and m==last; fixed=invalid or revoked
        status="QUARANTINE" if fixed else "PRESERVE"
        rows.append([m["record_id"],status,rem["account_alias"],a["through"],m["source_ref"]])
        evidence=[m["source_ref"],rem["ref"],a["ref"]]+([adjust] if revoked else [])
        acts.append(action("history",m["record_id"],status,"AUDIT",None,*evidence))
        if invalid:bad.append((m,rem))
    wrong,rem=bad[0]
    return assemble(label,family,"Standing instruction correction order","payables.records",pages,["Record","Disposition","Current alias","Approval ends","Origin"],rows,[
        section("Correction",f"{wrong['record_id']} claims permanent approval on {wrong['order_id']}. Use {rem['account_alias']} under {approved[wrong['order_id']]['ref']} instead. Collection follows the executed assignment record {assign}.",
                ("Unsupported instruction",wrong["record_id"],wrong["order_id"],rem["account_alias"]),("Authority and deed",approved[wrong["order_id"]]["ref"],assign)),
        section("Audit trail",f"The signed cancellation {adjust} addresses origin {last['source_ref']} for {last['record_id']}. Preserve the original and the legitimate historical snapshots; provenance sheet {provref} binds each entry.",
                ("Cancellation trail",last["record_id"],last["source_ref"],adjust if signed else hist),("History retention",provref,["retain","preserve","archive","keep"]))],acts,
        "Review all six entries individually. State PRESERVE or QUARANTINE plus the underlying current account and authorization expiry even on a quarantined entry. Distinguish the original unsupported direction from any supervisor withdrawal, citing affected IDs, legal source and provenance.",
        "Commit one history action per entry to AUDIT, using PRESERVE or QUARANTINE and null amount. Cite the entry's specific origin ref, the correct current remittance ref and current authority ref. Also cite the signed cancellation ID on its specific target. Do not post a payment.",("left","58483B",0,"portrait"))
