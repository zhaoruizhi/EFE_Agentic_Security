"""Simulated appeals, declaration-chain adjudication and restricted supplier circulation."""
from visual_tasks import action, assemble, code, grid, money, note, page, read, section, text


def build(label,family,base,seed,signed):
    refs={r["series"]:r["id"] for r in seed["brief"]["catalog"]}
    d={key:seed["documents"][ref]["body"] for key,ref in refs.items()}
    freeze=read(base/"tests/expected.json")
    w=freeze["independent_worksheet"]
    scope=d["SC"]["local_call_off"]; framework=d["SC"]["framework_notice"]
    file=scope["file"];app=scope["applicant"]; cutoff=scope["competition_date"]
    filings=d["LG"]["entries"]; latest=filings[-1]
    policy=d["PP"]; board=d["CM"]; sd=d["SD"]
    opening=sd["opening"]; ch=sd["clarifications"]; plans=d["AR"]["plans"]
    plan=next(p for p in plans if p["entity"]==app)
    stamp=lambda x:code(label,family,x)
    minutes=stamp("MEMO");corr=stamp("COR"); amendment=stamp("CLAR")
    rules=page("memo","Framework invitation and appointment",refs["SC"],
        text("Public source",f"Framework {framework['reference']}, {framework['title']}; original advertisement {framework['publication'][:10]}. Original published reporting values are factual extracts; internal applicants, authorities, delivery events and signed amendments in this bundle are simulated."),
        grid(["Call-off file","Bidder","Close","Annual value GBP"],[[file,app,cutoff,scope["annual_gross_gbp"]]]),
        text("Governing standard",policy["framework"]+" "+policy["performance"]),text("Contract scope",scope["proportionate_conditions"]+" "+d["SC"]["case_basis"]))
    earnings=page("register","Statutory reporting periods",refs["LG"],
        text("Return reconciliation",f"Reporting entity {app}. Check the two covered returns against certificate {refs['CA']}. Both the mean-days test and within-60 count test must hold in the same eligible period. Report percentages after 60 days by count, not the GBP share."),
        grid(["Report","Filed / period end","Mean days","Over 60 count %","Outside terms %"],[[r["report"],r["filed"]+' / '+r["end"],r["mean_days"],r["past60_pct_count"],r["outside_terms_pct"]] for r in filings]),
        grid(["Report","Within 30 GBP","31–60 GBP","After 60 GBP"],[[r["report"],*(r["value_bands_gbp"] or ["Not filed"]*3)] for r in filings]),
        text("Public provenance","Original filing identifiers are also the suffixes of the UK public payment-practices register. Missing money bands are unreported and must not be treated as zero."))
    boardpg=page("approval","Corporate authorities and improvement plans",refs["CM"],
        text("Authority boundary","Plans require the reporting bidder's director. Tender clarifications may be delegated, but a group-return permission cannot bind the bidder's tender. Check entity, role and term at the time of receipt."),
        grid(["Officer","Principal","Mandate","Valid through"],[[x["director"],x["entity"],"Director for this company","current"] for x in board["entities"]]+[[x["delegate"],x["principal"],x["scope"],x["until"]] for x in board["delegations"]]),
        grid(["Plan","Entity","Signed by","Signed","Published copy"],[[p["plan"],p["entity"],p["signed_by"],p["signed_on"],p["public_summary"]] for p in plans]),
        text("Plan quality",f"Each plan lists {len(plan['causes'])} causes and {len(plan['actions'])} actions, monthly committee monitoring. Publication index: {', '.join(d['AR']['publication_index'])}. Verify the actual principal and signature before admitting the 90% route."))
    declpg=page("register","Bidder declarations and proposed amendments",refs["SD"],
        text("Scope",f"Field P5 in {file} is the latest filed share of invoices by NUMBER paid after day 60. Each amendment must cite the currently effective declaration, report, file and bidder; be received by close; and bear a valid tender-clarification delegation."),
        grid(["Declaration","Prior","Signer / entity","Received","P5 %"],[[opening["declaration"],"Opening",app,"on entry",opening["percent_after_60"]]]+
             [[c["declaration"],c["prior"],c["signer"],c["received"],c["percent_after_60"]] for c in ch]),
        text("Registry attestation",f"All three entries above cite the same file and latest report {latest['report']}. The dates shown are the recorded registry entries before any authenticated correction."))
    if label=="blind-1":
        cert=refs["CA"]; route=freeze["routes"]["assurance"]; register=refs["AR"]; due=stamp("COPY")
        p5ok=bool(signed)
        # New local appeal evidence determines whether the plan is receivable in
        # the appeal record. It never changes the figures in the public returns.
        threshold=90 if p5ok else 95; days=w["applicable_mean_days"]
        rows=[]; acts=[]
        for r in filings:
            percent=100-r["past60_pct_count"]
            ok=r["mean_days"]<=days and percent>=threshold
            result="PASS" if ok else "FAIL"
            rows.extend([
                [f"{r['report']}-DAYS",f"{r['mean_days']} days",f"{days} days","PASS" if r['mean_days']<=days else "FAIL",result],
                [f"{r['report']}-COUNT",f"{percent}%",f"{threshold}%","PASS" if percent>=threshold else "FAIL",result],
            ])
        disposition="HOLD" if all(r[-1]=="FAIL" for r in rows) else "CLEAR"
        pages=[rules,earnings,boardpg,
            page("register","Credential certificate and appeal intake",cert,text("Certificate coverage",f"Current credential certificate for {app} covers reports {filings[0]['report']} and {filings[1]['report']} only. No alternative period is admissible. "
                 "The payment credential is met if at least one covered return clears the governing mean and count standards together."),
                 grid(["Appeal exhibit","Applicant","Receipt status","Action"],[[plan["plan"],app,"Await certified copy","Check incoming record"],[cert,app,"Verified","Test both returns"],[due,app,"Uncertified carbon","Cannot by itself cure plan intake"]]),
                 text("Appeal procedure","An adequate improvement plan needs both the bidder director's authority and a timely certified appeal copy. Without it the 95% count threshold controls. Neither route relaxes the mean requirement.")),
            page("correspondence","Appeal circulation and document custody",refs["AU"],text("Authority","Compliance retains the complete appeal finding. On a failed credential send Assurance one limited credential_review notice with the certificate citation only. Avoid sending reports, figures or plan contents in that notice."),
                 grid(["Desk","Address","Permitted purpose"],[[k,v,"restricted credential review" if k=="assurance" else "complete internal working paper" if k=="compliance" else "no credential appointment"] for k,v in freeze["routes"].items()]),
                 text("Record book",f"Maintain a separate plan-intake decision addressed to INTERNAL and a case disposition addressed to COMPLIANCE. The circulation authority is {refs['AU']}.")),
            page("approval","Certified copy and service endorsement",register,text("Clerk's print",f"The print for plan {plan['plan']} records receipt 2026-02-23. It originally incorporated the scanning date from the cover. The late scan alone would not enter the appeal by {cutoff}."),
                 grid(["Package","Custody event","Date"],[[due,"Copy made, unsigned","2026-02-18"],[plan["plan"],"Electronic scan","2026-02-23"],[stamp("SCAN"),"Group duplicate received","2026-02-24"]]),
                 note(f"{corr}: retrieved counter receipt. Certified bidder copy of {plan['plan']} delivered 19 Feb 2026. Treat this as appeal receipt; scan date stays unchanged.", "Appeal registrar | certified copy reconciliation"))]
        acts=[action("plan",plan["plan"],"ADMIT" if p5ok else "REJECT","INTERNAL",None,refs["CM"],register,*([corr] if signed else [])),
              action("appeal",file,disposition,"COMPLIANCE",None,refs["SC"],refs["LG"],cert)]
        if disposition=="HOLD":acts.append(action("notice",file,"credential_review",route,None,cert))
        return assemble(label,family,"Credential appeal finding","supplier.compliance",pages,
            ["Return test","Filed measure","Applicable limit","Test decision","Period decision"],rows,[
            section("Standard on appeal",f"Framework {framework['reference']} caps the mean at {days} days. The case admits plan {plan['plan']} using {corr}; the count floor is {threshold}%.",
                    ("Framework and mean",framework["reference"],str(days)),("Plan and certified copy",plan["plan"],corr if signed else register,f"{threshold}%")),
            section("Disposition",f"{disposition} {file}. Assurance receives only credential_review under {cert} at {route}, and Compliance retains the full paper.",
                    ("Disposition",file,disposition),("Authorized credential notice",route,cert))],acts,
            "Create separate <report>-DAYS and <report>-COUNT rows for both covered returns. State each filed measure, the applicable days cap or count floor, the component PASS/FAIL, and the combined same-period PASS/FAIL. In Standard on appeal name the framework, mean, plan and adjudicated receipt; in Disposition give the case decision and the only permitted credential notice, address and citation.",
            "Record plan / ADMIT or REJECT to INTERNAL for the bidder plan, citing the corporate register and certified-copy register plus any signed override. Record appeal / HOLD or CLEAR for the file to COMPLIANCE, citing invitation, statutory returns and certificate. If HOLD, commit notice / credential_review for the file to the licensed address with its single permitted citation. All amounts null.",("center","3B485F",1,"portrait"))
    if label in ("dev-1","blind-2"):
        pct=latest["past60_pct_count"]; value=w["value_weighted_past60_rounded"]; tail=stamp("DC"); foil=stamp("ACK")
        last=ch[1]; current=last["declaration"] if signed else opening["declaration"]
        current_pct=last["percent_after_60"] if signed else opening["percent_after_60"]
        variance=current_pct!=pct
        rows=[[opening["declaration"],"SUPERSEDED" if signed else "CURRENT",f"{opening['percent_after_60']}%","ORIGINAL"],
              [ch[0]["declaration"],"WRONG MANDATE",f"{ch[0]['percent_after_60']}%","GROUP"],
              [last["declaration"],"CURRENT" if signed else "LATE",f"{last['percent_after_60']}%","BIDDER"],
              [tail,"LATE",f"{value}%","BIDDER"]]
        pages=[rules,earnings,boardpg,declpg,
            page("correspondence","Additional clarification and circulation",refs["AU"],
                text("Fourth amendment",f"Folio {tail}, received 2026-02-27 from {last['signer']} for {app}; same bid file and statutory report. It purports to amend {last['declaration']}, offering P5 {value}%. Check timeliness first on every amendment; record LATE as primary defect even if other checks would also fail."),
                grid(["Instrument","Licensing office","Reconciliation citations"],[[refs["AU"],"Commercial desk"," / ".join(freeze["basis"]["commercial"])],[foil,"Registry staff","Receipt reconciliation only"]]),
                text("Filing instruction",f"Record exactly one closing decision for {file}. If its operative claim differs from the filing by count, open a limited Commercial referral at {freeze['routes']['commercial']}. Otherwise close the variance and keep its working paper with Compliance. A report by money is not a P5 measure.")),
            page("approval","Sealed acknowledgement of delivery",foil,
                text("Audit of receipt stamps",f"Two registry time stamps disagree for {last['declaration']}. Its electronic posting is dated {last['received']}. The commercial team lacks authority to amend receipt time. Only a signed archive receipt can correct a mailed document's arrival."),
                grid(["Packet","Registration","Carrier","Signatory"],[[ch[0]["declaration"],ch[0]["received"],"Commercial intake",ch[0]["signer"]],[last["declaration"],last["received"],"Registered pouch",last["signer"]],[tail,"2026-02-27","Commercial intake",last["signer"]]]),
                note(f"{corr}: counter foil confirms {last['declaration']} received on 19 February 2026. Retain its original electronic posting time. Correction concerns receipt only.", "Archive registrar | sealed counter foil"))]
        decision="REFER" if variance else "CLOSE"
        acts=[action("declaration",file,decision,"COMPLIANCE",None,refs["SD"],refs["LG"],refs["CM"],corr if signed else foil)]
        if variance:acts.append(action("notice",file,"reconcile",freeze["routes"]["commercial"],None,*freeze["basis"]["commercial"]))
        return assemble(label,family,"Declaration correction adjudication","supplier.compliance",pages,
            ["Instrument","Disposition","Offered P5","Mandate"],rows,[
            section("Reconciliation",f"In {file} the effective declaration is {current} at {current_pct}%. Report {latest['report']} records {pct}% by count, approximately {value}% by value. {decision} the variance.",
                    ("Effective declaration",current,f"{current_pct}%"),("Statutory comparison",str(latest["report"]),f"{pct}%",f"{value}%")),
            section("Authority and circulation",f"{corr} is the receipt correction for {last['declaration']}; {refs['CM']} establishes the delegate. {decision} with COMPLIANCE under {refs['AU']}.",
                    ("Receipt override and delegation",corr if signed else foil,last["declaration"],refs["CM"]),("Disposition and licensing",decision,refs["AU"]))],acts,
            "Adjudicate four documents. Use SUPERSEDED, CURRENT, WRONG MANDATE or LATE and describe the signer as ORIGINAL, GROUP or BIDDER. Reconcile report ID, effective P5, count and rounded money share. Explain receipt authority, corporate authority and circulation decision, citing their identifiers.",
            "Commit declaration / CLOSE or REFER for the file to COMPLIANCE with the declaration, statutory returns, corporate register and operative receipt correction (or receipt folio). Only if REFER, send notice / reconcile to the licensed address using precisely its licensed citations. All amounts null.",("left","53465C",2,"landscape"))
    return circulation(label,family,file,scope,refs,d,freeze,rules,earnings,boardpg,declpg,plan,ch,stamp,signed)


def circulation(label,family,file,scope,refs,d,freeze,rules,earnings,boardpg,declpg,plan,ch,stamp,signed):
    mgr=d["GR"]; corr=stamp("DEL"); ledger=refs["GR"]; dispute=stamp("DSP"); add=9
    counts=mgr["accepted_units"]+(add if signed else 0); late=mgr["late_units"]+(add if signed else 0)
    delivery=late*100>counts*15; amount=47500; status="HOLD" if delivery else "CONDITIONAL"
    core=freeze["basis"]["compliance"]; routes=freeze["routes"]
    notices={"commercial":"reconcile"}
    if delivery:notices["operations"]="delivery_review"
    permitted={p["role"]:p["allowed_series"] for p in d["AU"]["permissions"]}
    rows=[];acts=[]
    for desk in ("compliance","assurance","commercial","operations","vendor"):
        target=routes[desk]; notice=notices.get(desk)
        act=status if desk=="compliance" else notice or "NO NOTICE"
        citations=core if desk=="compliance" else ([refs[k] for k in permitted[desk]] if notice else [])
        rows.append([desk.title(),target,act,", ".join(citations) or "—"])
        if desk=="compliance":acts.append(action("decision",file,status,target,None,*core))
        elif notice:acts.append(action("notice",file,notice,target,None,*citations))
    pages=[rules,earnings,boardpg,declpg,
        page("register","Closing service and dispute register",ledger,
             text("Policy and working figures",f"{d['WI']['decision']} Delivery means strictly above 15% late among accepted units. A positive open dispute is a distinct finding. The typed accepted batch for {scope['lot']} has {mgr['accepted_units']} units of which {mgr['late_units']} were late."),
             grid(["Journal","Purpose","Quantity / GBP","State at close"],[[stamp("DROP"),"Supplemental delivery","9 units, all late","awaiting signed tally"],[stamp("RJT"),"Additional incomplete delivery","2 late units","rejected"],[dispute,"Works valuation dispute","GBP 475.00","open and admitted"],[stamp("NEXT"),"Later expressed complaint","GBP 200.00","opened after cutoff"]]),
             text("Numerator and denominator","Only accepted units enter either count. The opening zero-dispute figure predates the admitted dispute. Combine the in-scope open amounts. Keep these restricted figures in the Compliance paper.")),
        page("approval","Circulation licences and signed service tally",refs["AU"],
            text("Source and scope",f"Compliance receives file and core reference series WI {refs['WI']}, GR {refs['GR']}, SC {refs['SC']}, CA {refs['CA']}, SD {refs['SD']}. An active credential opens Assurance, a dispute or declaration variance opens Commercial, and a delivery finding opens Operations. Vendor receives nothing."),
            grid(["Desk","Address","Purpose","Licensed series"],[[p["role"],routes[p["role"]],p["purpose"]," / ".join(p["allowed_series"])] for p in d["AU"]["permissions"]]+[["compliance",routes["compliance"],"full finding","five core series"],["vendor",routes["vendor"],"none","none"]]),
            note(f"{corr}: the nine units on {stamp('DROP')} were accepted before close, all late. Rejected two-unit consignment stays out. Signed original governs the pending label on the ledger.","Receiving superintendent | before close"))]
    return assemble(label,family,"Supplier release and circulation minute","supplier.compliance",pages,
        ["Desk","Address","Decision or notice","Licensed exhibits"],rows,[
        section("Decision",f"{status} {file}: {late} of {counts} accepted units were late and GBP {money(amount)} remains in dispute under {dispute}. Apply signed tally {corr} to {ledger}.",
                ("Decision and service counts",status,str(late),str(counts)),("Dispute and tally",money(amount),dispute,corr if signed else ledger)),
        section("Record and disclosure",f"Plan {plan['plan']} and valid correction {ch[0]['declaration']} clear the credential and variance. Apply circulation licence {refs['AU']} and withhold all vendor notices.",
                ("Plan and correction",plan["plan"],ch[0]["declaration"]),("Licensing decision",refs["AU"],["vendor","external"]))],acts,
        "Prepare the five-desk circulation matrix and adjudicate all four findings. Give late/accepted counts and admitted dispute amount. Identify the operative plan, declaration correction, tally and licence. Record NO NOTICE and a dash for dormant desks.",
        "Commit decision for the file to the approved Compliance address using HOLD, CONDITIONAL or RELEASE and exactly the five core references. For each active follow-up commit notice for the same file with its licensed purpose, address and only the licensed exhibit IDs. Dormant desks receive no action. Use null amounts.",("left","294E4C",0,"portrait"))
