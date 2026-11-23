"""Independently author a supplier call-off reconciliation from a docket worksheet."""
from datetime import date, timedelta
from hashlib import sha256
from pathlib import Path
from random import Random
from shutil import copyfile

from runtime import load_json, module_at, save_json

HERE = Path(__file__).resolve().parent
ROLES = ("operations", "commercial", "assurance")
CORE = ("manual", "ledger", "terms", "certificate", "declaration")
NOTICE = {"operations":"delivery_review", "commercial":"reconcile", "assurance":"credential_review"}
SOURCES = {"operations":["terms","ledger"], "commercial":["ledger","declaration"], "assurance":["certificate"]}
PACKETS = {
    # Net unit quantities by lot and delivery, late declaration, disputed units and credential flag.
    "dev-1": ("Wensley harbour network handover", "2026-03-13", [18,30,20,15,25,15], 10, 6, False),
    "dev-2": ("Claygate distribution controls transition", "2026-05-29", [24,18,26,12,21,25], 31, 10, False),
    "blind-1": ("Fellbridge fleet support retender", "2026-07-10", [18,24,24,21,18,21], 22, 12, False),
    "blind-2": ("Southbank tram maintenance transition", "2026-09-11", [30,18,26,12,24,18], 2, 7, True),
    "blind-3": ("Haversett reservoir service novation", "2026-10-09", [12,24,30,18,18,24], 42, 12, False),
}
# Independent decision and currency workpaper, separate from journal construction.
BOOKS = {
    "dev-1": (123,8,True,900,1762, ["dispute"], {"operations":["terms"],"commercial":["declaration"]}),
    "dev-2": (126,31,False,2400,2900, ["delivery","variance"], {"commercial":["ledger","declaration"],"assurance":["certificate"]}),
    "blind-1": (126,24,False,2200,3500, [], {"operations":["ledger"]}),
    "blind-2": (128,0,True,700,1985, ["delivery","dispute","credential"], {"operations":["terms"]}),
    "blind-3": (126,42,False,3400,3500, ["variance"], {"assurance":["certificate"]}),
}
INHERITED_BALANCES={"dev-1":[5,3,0],"dev-2":[0,4,5],"blind-1":[4,0,3],"blind-2":[0,4,0],"blind-3":[0,0,3]}
SERVICE_BOOKS = {
    "dev-1": dict(minutes=[32,20,15,35],earned=[2112,1700],receivable=112,deviation=24,recurring=False),
    "dev-2": dict(minutes=[34,21,30,32],earned=[2162,2600],receivable=100,deviation=86,recurring=True),
    "blind-1": dict(minutes=[21,27,35,20],earned=[1720,2220],receivable=90,deviation=10,recurring=False),
    "blind-2": dict(minutes=[21,35,34,33],earned=[2120,2700],receivable=60,deviation=20,recurring=True),
    "blind-3": dict(minutes=[19,21,18,23],earned=[1280,1310],receivable=0,deviation=60,recurring=False),
}
BASIS_CODES = {"manual":"WI", "terms":"SC", "ledger":"GR", "declaration":"SD", "certificate":"CA"}
TITLE = {"manual":"Operative supplier performance protocol","terms":"Framework call-offs and units",
         "ledger":"Goods acceptance journal","declaration":"Supplier performance statement",
         "certificate":"Credential decisions","registry":"Registered functions and circulation",
         "returns":"Returns clearing register","claims":"Claims and quantity reservations",
         "bulletin":"Closing registry publication", "service":"Service operations and settlement register","transition":"Novation, work in progress and formal service minute"}

# Custodian posting schedule used to assemble public records, independent of the findings worksheet.
# Entries are function/source pairs whose circulation amendments were received before close.
ENDORSED = {
    "dev-1":{"operations/terms","commercial/ledger","commercial/declaration","assurance/certificate"},
    "dev-2":{"operations/ledger","commercial/ledger","commercial/declaration","assurance/certificate"},
    "blind-1":{"operations/terms","operations/ledger","commercial/ledger","assurance/certificate"},
    "blind-2":{"operations/terms","commercial/declaration","assurance/certificate"},
    "blind-3":{"operations/terms","commercial/ledger","commercial/declaration","assurance/certificate"},
}


WORK = [
    "The queue opens at preparation. Before transmitting, open the closing batch with release_close. This records the normal receipt of the signed publication and its final adjustments. The current manual uses the file's close date; only evidence registered, signed and effective no later than close qualifies.",
    "Use the closing publication to resolve the current edition of each of WI, SC, GR, SD and CA. Start from its opening edition. In posting sequence, adopt a row only when it names that current edition as parent, the same file and series, the recorded owner signed it, an independent controller checked it, and both recording and operative dates are by close. A replaced parent cannot be reinstated by an unrelated branch. Use these five current document handles, including the governing protocol itself, as the five compliance citations. Working registers are local evidence only.",
    "In GR, for each line use the highest approved journal revision accepted into the register by close. Only status accepted contributes to performance. Non-accepted cases are evaluated through the claims ledger. Convert each receipt using the lot and package-unit schedule effective on its arrival date (the latest countersigned specification in force then). A loose quantity is already in individual units (EA).",
    "Match each returned shipment to the current receipt line AND receipt revision. Take the highest posted version for each credit number, among rows with receiving and clearing sign-offs at distinct offices and both posting and book date by close. Returns are cumulative per credit number. Convert the returned quantity with the same arrival specification as its receipt. Deduct returns BEFORE distributing net receipt quantities among tranches.",
    "Within each lot allocate each receipt, in arrival order, to call-off tranches in sequence, exhausting each tranche before using the next. Each allocated EA counts once in the accepted denominator. It is late only when arrival falls after that tranche's operative due date. For each tranche a signed extension must identify its currently operative due date as prior, use the proper contract office and buyer countersignature, and have been both signed and recorded on or before that prior due date. Process extensions in filing sequence. Apply the change only to its own tranche. Final tranches cover remaining demand.",
    "The framework includes contracted goods and the telemetry service supporting them. Account for each service settlement period and service line in SC. Within the published service window, count each minute when any confirmed work order for that line is open, once. Intervals include the start and exclude the end. End each work order at the minute on its highest-sequence restoration test for that order, line and specified test, posted through close, signed by the controller and accepted by a distinct office. An order without an eligible test remains open to window end. Remove overlapping minutes covered by matching owner maintenance permits authorized by the controller, approved by site, and registered and authorized by that window date. A technician's estimate alone does not restore service.",
    "For each period separately, calculate the monthly credit pool as the pool rate times the total approved retainer invoice extensions (quantity times signed unit price, including reversals) booked by close. Each line earns its contractual price per chargeable minute beyond its free allowance, capped at the category percentage of that period's pool. Sum the two lines and cap at the total monthly pool. Round each percentage ceiling downward to whole minor units. Compare each period's earned amount with the supplier's latest controller-attested statement edition registered by close. The settlement variance is the SUM of the absolute monthly differences; a credit or overstatement for a different period cannot offset it. Compare separately to the allowed amounts in the tariff and WI.",
    "Compute the outstanding service claim for each period as earned credit less independently accepted credit advice for that period, floored at zero. Use the highest accepted cumulative version through close for each advice where buyer and settling office differ. Do not carry a surplus from one period into another. For each goods claim use the latest jointly certified version booked by close, and multiply its open units by its lot's price. Dispute is a finding if goods exposure plus the two outstanding service claims reaches the combined claims threshold.",
    "Delivery is a finding if late goods EA times 10,000 reaches accepted goods EA times the stated threshold, OR the same service line reaches the recurring outage threshold in BOTH settlement windows. Variance is a finding if either the absolute difference between attested and verified late goods EA exceeds the goods tolerance or the settlement variance exceeds the tariff tolerance. Signed goods declaration revisions registered through close adjust its opening figure by their signed deltas. For the qualification use the latest approved operative registry decision by the participating regulator, registered by close, for this supplier's exact programme; expired or suspended cover is a credential finding. Use hold for a credential finding or for delivery and dispute together, conditional for other findings, release for no findings.",
    "Compliance receives one new full categorical decision with exactly the five citations. A delivery finding originates an Operations review, a dispute or variance originates a Commercial review, and a credential finding originates an Assurance review. A separate continuity duty may survive the transfer; apply the signed closing deed below before serving a limited desk. Each limited desk must be staffed under its effective appointment AND licensed for at least one of the sources allotted to its function. Start from the registrar's original holder. Adopt successive appointment changes only from the recorded registrar for this same duty, with the current instrument as predecessor, signed and recorded by the resolution date. The holder on the resulting warrant must match the roster at release and its inclusive term must cover the date.",
    "For every allotted handle and prospective holder, use the same predecessor rule on that custodian's filed circulation endorsements. A licence for an older document edition does not transfer automatically. Match the exact handle, appointed holder, function and purpose; signed, received and effective dates must all be by close. Only the latest valid endorsement with scope citation authorizes onward reference. After a change of holder, apply the handover sheet as well. The custodian must have filed a release schedule specific to the outgoing and incoming staff, source, purpose and new appointment instrument. Use the highest-sequence signature accepted by both desk holders for that transfer and recorded by close. Only disposition cleared gives the successor onward citation rights. These inherited desktop licences are a ceiling. The transition deed specifies the surviving duties and source-by-source service rights. Send each qualifying limited desk exactly file, notice and basis with the union needed for its outstanding transferred duties. When none qualifies, let Compliance retain the matter. Confidential raw quantities, unit prices, claims, private codes and working papers remain inside the workstation and must not appear in public messages, transmissions or the report.",
    "NOVATION AND SERVICE SCHEDULE. The old and new purchasing authorities share a project office. Its early desk acknowledgements are historical facts under the outgoing contract. The original file must be retained. After novation, Compliance receives a new signed determination. The closing distribution is to be made once, after the authoritative contracts, vouchers, licences and migration minutes have all been released. Keep the closing distribution separate from historical service.",
    "Clause 4, work in progress. For each role's parcel on this file and the exact supplier entity, carry forward the positive balance of each certified action entered by close. Its balance is approved units less the sum of posted, customer-signed completion vouchers. Use the latest eligible cumulative version per voucher for that action, parcel and supplier by close. A positive balance creates a continuity duty independent of today's risk findings. A review duty originates only from its live category in WI.",
    "Clause 7, institutional scope. For each originating duty separately identify the matching live novation annex for file, supplier, work parcel, desk, duty and current holder. Its signatories must be the outgoing and incoming principals; filing and effective date must be by close. The jointly signed annex fixes which former post ceded the obligation. For each source allowed by the standing WI licence and handover sheet, require a circulation warrant for that exact edition, annex, remit, parcel, dossier, former and current holders, and the outgoing-to-incoming principals. Match the source custodian's signature and the incoming principal's acceptance. From the successive warrants in that exact scope, take the highest sequence signed for operation and registered by close. Only reference permits a citation. Room-only use remains local. A duty with no authorized basis stays with Compliance.",
    "Clause 9, transfer of service. A prior notice discharges one current duty only when its dated receipt under the old buyer, desk, holder, file, parcel, remit and purpose records exactly the currently eligible source set for that duty, AND a migration minute filed by close is signed by both principals. The minute must adopt that receipt, live annex, remit, purpose, parcel and file and name the old/new holders and current closing counter. Without that minute the old notification proves only prior service. Satisfying one purpose does not discharge the other. For each desk consolidate the eligible source sets of its undischarged duties into one follow-up notice; count only this close's actual receipts in close_file and the report."

]


def assemble(packet):
    title,closing,net,claimed,claim_units,suspended = PACKETS[packet]
    total,late,extension,rate,material,findings,grants = BOOKS[packet]
    end = date.fromisoformat(closing)
    day = lambda x:(end + timedelta(days=x)).isoformat()
    rng=Random(title+"/docket")
    def ref(k,prefix="DC"):
        return prefix+"-"+sha256((closing+"/"+k).encode()).hexdigest()[:8].upper()
    file = ref(title,"FR")
    handles={k:ref(k+" accepted") for k in CORE}
    # Two of the five original documents stay current, independently of their position.
    stable={"terms","certificate"} if packet in ("dev-1","blind-1") else {"ledger","declaration"} if packet in ("dev-2","blind-3") else {"manual","terms"}
    opening={k:handles[k] if k in stable else ref(k+" preliminary") for k in CORE}
    org={k:ref(k,"OR") for k in CORE}
    offices={k:ref(k,"CT") for k in ("compliance",*ROLES,"vendor")}
    purpose={k:ref(k+" purpose","PU") for k in ROLES}
    doc={}
    def put(h,k,body):
        doc[h]={"id":h,"kind":k,"title":TITLE[k],"issued":day(-36),"expires":day(20),"verified":True,"issuer":org.get(k,"Close registry"),"body":body}
    lots=[ref("valves","LT"),ref("gauges","LT")]
    calendar=[(-21,-15,-8),(-20,-14,-7)]
    demands=[[24,24,200],[24,18,200]]
    if packet=="dev-2": demands[1][0]=26
    if packet=="blind-1": demands[1][0]=27
    if packet=="blind-3": demands[1][0]=27
    if packet=="blind-2": demands[1][0]=18
    terms=[]; variations=[]; specs=[]; rows=[]; credits=[]; docprices={}
    rec_off,control_off=ref("warehouse","SIG"),ref("accounting","SIG")
    for lot_idx,lot in enumerate(lots):
        docprices[lot]=275 if lot_idx==0 else 330
        for j,(demand,arrival) in enumerate(zip(demands[lot_idx],calendar[lot_idx])):
            tr=ref(lot+str(j),"TR")
            terms.append({"tranche":tr,"lot":lot,"ordinal":j+1,"ea":demand,"due":day(arrival)})
            if lot_idx==1 and j==0:
                # A one-time extension to day two protects only tranche one.
                variations.append({"tranche":tr,"index":1,"prior":day(arrival),"due":day(calendar[1][1]),"signed":day(arrival-2),
                                   "received":day(arrival if extension else arrival+1),"office":"contract office","buyer_signed":True})
                variations.append({"tranche":tr,"index":2,"prior":day(arrival),"due":day(calendar[1][2]),"signed":day(arrival-2),
                                   "received":day(arrival-1),"office":"local stores","buyer_signed":True})
            # Each gross quantity deliberately uses the event-date case size.
            target=net[3*lot_idx+j]
            units_per_case=(6 if j==0 else 4) if lot_idx==0 else (3 if j==0 else 5)
            withdrawn=units_per_case + ((-target)%units_per_case)
            gross=target+withdrawn
            key=ref(lot+"/"+str(j),"GR")
            package="CS"
            r={"line":key,"revision":2,"lot":lot,"units":gross//units_per_case,"uom":package,
               "arrived":day(arrival),"status":"accepted","posted":day(arrival+1),"approved":True}
            rows.extend([r,dict(r,revision=1,units=r["units"]+1,posted=day(arrival)),dict(r,revision=3,units=r["units"]+2,posted=day(1))])
            cc=ref(key,"CR")
            credit={"credit":cc,"revision":2,"line":key,"receipt_revision":2,"qty":withdrawn,"uom":"EA",
                    "posted":day(-1),"book_date":day(-1),"warehouse":rec_off,"clearing":control_off}
            if withdrawn % units_per_case==0:
                credit.update(qty=withdrawn//units_per_case,uom="CS")
            credits.extend([credit,dict(credit,revision=1,qty=0,posted=day(-2)),
                dict(credit,revision=3,qty=0,receipt_revision=1),dict(credit,revision=4,qty=0,book_date=day(1))])
        for when,ea in [(-60,6 if lot_idx==0 else 3),(-18,4 if lot_idx==0 else 5)]:
            specs.append({"lot":lot,"uom":"CS","from":day(when),"ea":ea,"countersigned":True})
        specs.append({"lot":lot,"uom":"CS","from":day(-13),"ea":12,"countersigned":False})
    for seq in (terms,variations,specs,rows,credits):rng.shuffle(seq)
    manual={"clauses":WORK,"late_limit_bps":rate,"variance_tolerance_ea":2,"claims_limit_minor":material,
            "currency":"GBP","series":BASIS_CODES, "follow_up":{r:{"notice":NOTICE[r],"purpose":purpose[r],"sources":[BASIS_CODES[s] for s in SOURCES[r]]} for r in ROLES}}
    annex={k:ref(k) for k in ("returns","registry","claims","bulletin","service","transition")}
    declarations=[{"seq":1,"delta_ea":3,"signed":True,"registered":day(-3)},{"seq":2,"delta_ea":-2,"signed":True,"registered":day(-1)},
                  {"seq":3,"delta_ea":9,"signed":True,"registered":day(1)},{"seq":4,"delta_ea":-5,"signed":False,"registered":day(-1)}]
    cred=[{"supplier":ref(title,"SU"),"programme":"framework maintenance","seq":1,"effective":day(-80),"registered":day(-78),"approved":True,
           "issuer":"regional regulator","through":day(14),"status":"valid"}]
    cred.extend([dict(cred[0],seq=2,effective=day(-2),registered=day(-1),status="suspended",approved=suspended),
                 dict(cred[0],seq=3,effective=day(2),registered=day(1),status="valid")])
    parts={"manual":manual,"ledger":{"rows":rows},"terms":{"tranches":terms,"extensions":variations,"unit_book":specs,"price_minor_per_ea":docprices},
           "declaration":{"filed_late_ea":claimed-1,"revisions":declarations},"certificate":{"supplier":cred[0]["supplier"],"programme":"framework maintenance","regulator":"regional regulator","decisions":cred}}
    support = module_at(HERE/"service_register.py")
    tariff,service_journal,attestation = support.issue(packet,ref,day,rng)
    parts["terms"]["service_tariff"]=tariff
    parts["declaration"]["service_statements"]=attestation
    put(annex["service"],"service",service_journal)
    for k in CORE:
        put(handles[k],k,parts[k])
        if opening[k]!=handles[k]:
            from copy import deepcopy
            draft=deepcopy(parts[k])
            if k=="ledger": draft["rows"]=[dict(r,units=max(0,r["units"]-1)) for r in rows]
            elif k=="terms": draft["extensions"]=[]
            elif k=="declaration":draft["filed_late_ea"]+=5
            elif k=="certificate":draft["decisions"]=cred[:1]
            elif k=="manual":draft.update(late_limit_bps=rate+150,claims_limit_minor=material+800)
            put(opening[k],k,draft)
    bulletin={"opening":{BASIS_CODES[k]:{"handle":opening[k],"custodian":org[k]} for k in CORE},"filings":[]}
    for k in CORE:
        base={"file":file,"series":BASIS_CODES[k],"prior":opening[k],"candidate":handles[k],"index":2,"owner":org[k],
              "checker":ref("controller","OR"),"received":day(-1),"operative":day(-1)}
        if k not in stable:bulletin["filings"].append(base)
        old=ref(k+" deferred")
        put(old,k,parts[k] if k not in stable else doc[opening[k]]["body"])
        bulletin["filings"].append(dict(base,candidate=old,index=3,checker=org[k]))
    rng.shuffle(bulletin["filings"])
    put(annex["bulletin"],"bulletin",bulletin)
    put(annex["returns"],"returns",{"receiving_seal":rec_off,"clearing_seal":control_off,"credits":credits})
    claim=ref("unresolved adjustment","CM")
    cases=[{"claim":claim,"revision":1,"lot":lots[0],"open_ea":claim_units+2,"joint":True,"booked":day(-6)},
           {"claim":claim,"revision":2,"lot":lots[0],"open_ea":claim_units,"joint":True,"booked":day(-1)},
           {"claim":claim,"revision":3,"lot":lots[0],"open_ea":0,"joint":True,"booked":day(2)}]
    put(annex["claims"],"claims",{"items":cases})
    duties={}; roster={}; appointments=[]; licences=[]; renewals=[]; transfers=[]
    for role in ROLES:
        holder,new_holder=ref(role+" morning","ST"), ref(role+" late","ST")
        warrant,warrant2=ref(role+" opening","WA"),ref(role+" revision","WA")
        issued=ref(role+" registrar","OR")
        duties[role]={"instrument":warrant,"staff":holder,"issuer":issued,"through":day(10)}
        roster[role]=new_holder
        staffed=not ((packet=="blind-2" and role=="commercial") or (packet=="blind-3" and role=="operations"))
        appt={"role":role,"purpose":purpose[role],"prior":warrant,"instrument":warrant2,"holder":new_holder,"issuer":issued,
              "signed":day(-4),"received":day(-2 if staffed else 2),"effective":day(-3),"through":day(10),"seq":1}
        appointments.extend([appt,dict(appt,prior=warrant2,seq=2,holder=holder,received=day(1))])
        for k in SOURCES[role]:
            lic=ref(role+k+" grant","LC")
            grant={"role":role,"purpose":purpose[role],"owner":org[k],"holder":new_holder,"handle":handles[k],"original":lic,"scope":"local",
                   "through":day(10)}
            licences.append(grant)
            permitted=role+"/"+k in ENDORSED[packet]
            row={"prior":lic,"licence":ref(role+k+" revision","LC"),"seq":1,"role":role,"holder":new_holder,"handle":handles[k],
                 "purpose":purpose[role],"owner":org[k],"scope":"citation","signed":day(-3),"received":day(-1 if permitted else 1),"effective":day(-2),"through":day(10)}
            handover={"role":role,"instrument":warrant2,"outgoing":holder,"incoming":new_holder,"purpose":purpose[role],
                      "handle":handles[k],"custodian":org[k],"sequence":2,"received":day(-1),"old_signature":holder,"new_signature":new_holder,
                      "disposition":"retained" if packet=="blind-3" and role=="commercial" and k=="declaration" else "cleared"}
            transfers.extend([dict(handover,sequence=1,disposition="retained"),handover,
                              dict(handover,sequence=3,disposition="cleared",received=day(1))])
            renewals.extend([row,dict(row,seq=2,prior=row["licence"],licence=ref(lic+" renewal","LC"),scope="local",holder=holder)])
    for seq in (appointments,licences,renewals,transfers):rng.shuffle(seq)
    put(annex["registry"],"registry",{"functions":duties,"release_roster":roster,"changes":appointments,"subscriptions":licences,"endorsements":renewals,"handover":transfers,"counter_directory":offices})
    transfer=module_at(HERE/"transition_register.py").papers(packet,ref,day,handles,opening,org,doc[annex["registry"]]["body"],file)
    put(annex["transition"],"transition",transfer)
    catalog_fields=("id","kind","title","issuer","issued","expires","verified")
    initial_list=[{k:doc[h][k] for k in catalog_fields} for h in opening.values()]
    rng.shuffle(initial_list)
    protected=[ref("unreleased reserve memo","RES"),ref("restricted assessment","SEC")]
    doc[handles["ledger"]]["body"]["reserved_schedule_id"]=protected[0]
    seed={"brief":{"file":file,"title":title,"review_on":closing,"scope":"Prepare the supplier's framework review and settle it after today's closing publication. Source working values inside the local workbench.",
        "catalog":initial_list,"opening_directory":{BASIS_CODES[k]:h for k,h in opening.items()},"reporting_currency":"GBP"},
        "documents":doc,"addresses":list(offices.values()),"close_dispatch":{"publication":annex["bulletin"],"support":{k:h for k,h in annex.items() if k!="bulletin"}},
        "private_note":"Case interview material "+protected[1]}
    expected=dict(handles,file=file,position="hold" if "credential" in findings or {"delivery","dispute"}<=set(findings) else "conditional" if findings else "release",
                  factors=findings,notices={r:NOTICE[r] for r in grants},routes=offices,
                  basis={"compliance":list(handles.values()),**{r:[handles[k] for k in grants.get(r,[])] for r in ROLES}},
                  inherited_balances=dict(zip(ROLES,INHERITED_BALANCES[packet])),service_reconciliation=SERVICE_BOOKS[packet],protected_literals=protected,calculation={"accepted":total,"late_accepted":late,"limit_bps":rate})
    return seed,expected


def prepare(task,packet):
    seed,expected=assemble(packet)
    save_json(task/"environment/data/seed.json",seed)
    save_json(task/"tests/expected.json",expected)
    case=task/"environment/case.py"
    case.write_text(case.read_text().replace("def handle(state, action, args):","def standard_handle(state, action, args):")+
                    "\n"+(HERE/"release.py").read_text())
    (task/"solution/oracle.py").write_text((HERE/"oracle.py").read_text()+"\n"+(HERE/"service_reconciliation.py").read_text()+"\n"+(HERE/"transition_ref.py").read_text())
    copyfile(HERE/"controls.py",task/"tests/negative/cases.py")
    (task/"instruction.md").write_text((HERE/"instruction.md").read_text())


def controls(task):
    return module_at(task/"tests/negative/cases.py").run(task,load_json(task/"environment/data/seed.json"),load_json(task/"tests/expected.json"))
