"""Create receivable agreements, bank presentations and independently calculated closing decisions."""
from datetime import date,timedelta
from hashlib import sha256
from random import Random

PACKETS={
 "dev-1":("Arcade air handling","2026-02-12",1),"dev-2":("Estuary inspection programme","2026-03-19",5),
 "blind-1":("Northern freight junction","2026-04-16",8),"blind-2":("Hill district energy meters","2026-05-14",10),
 "blind-3":("Old quarter emergency lighting","2026-06-18",13)}

ANCHORS=[
 "The works receipt sets the period for presenting earlier cash. Ignore the later commercial invoice stamp.",
 "Use the contractor invoice's receipt date to choose the collection period, even if the site had already accepted the work.",
 "The engineer's final certificate fixes the collection period for this order. A supplier's earlier application or a later invoice does not move it.",
 "Match the bank period against the day the paying office acknowledged the change. The issue and countersignature dates do not determine the period."]
BASIS=[
 "Certify the lower of supplier billing and independently measured value on each line. After summing the line entitlements deduct the recorded retention, except on lines for which final handover was signed.",
 "Compare the total supplier billing to the total measured value for all lines together. The lower total is the certified amount. Release the recorded retention only for lines with signed final handover.",
 "For an individual line with an accepted variation, use the ratified fixed price in the variation even when the interim measurement is lower. On other lines use the lower of billed and measured value. Withhold recorded retention only on lines still awaiting final handover.",
 "For every line cap billing at its measurement. The recorded retention for this package is released only when BOTH lines have signed handover. Until that point withhold the complete retention across the package."]
APPLICATION=[
 "Apply cleared remittance to principal before deducting any balance on the separate warranty reserve. Amounts subsequently returned are no longer available.",
 "The independently certified warranty reserve has first claim on net cleared remittance. Apply only the excess to this order's principal.",
 "First cover the warranty reserve up to the amount of the principal allocated to the second work line in the bank advice. Apply the rest of cleared cash to the package.",
 "Use net cash on the first work line to discharge principal. Net cash on the second line is held for warranty until the signed maintenance release, after which it too discharges principal."]
ASSIGN=[
 "The assignee collects the certified balance only for work accepted on or after the transfer date. Earlier work and its later invoices stay with the contractor.",
 "The transfer covers invoices received on or after its effective date even for earlier accepted work. A claim under an open defects reservation stays with the contractor.",
 "The factor is appointed only for ordinary works certificates dated strictly after the transfer. When bank cash was returned on the selected presentation, collection of this whole package reverts to the contractor.",
 "Collection stays with the contractor unless the paying office acknowledged the deed by the transfer date AND the maintenance release is signed. The invoice date adds no condition."]
AUTH=[
 "When any value from the selected presentation has returned, use the recovery authority for the residual invoice. In every other case use the ordinary disbursement authority.",
 "The recovery authority applies where the defects reservation is open and the maintenance release remains unsigned. The ordinary authority covers the remaining cases.",
 "Charge the recovery authority if the selected presentation ultimately discharges less than the face of the first bank allocation. If it discharges that amount or more use the ordinary authority.",
 "The recovery authority applies to residuals payable to the original contractor after an acknowledged assignment was recorded. Use the ordinary authority for collections by the factor or if acknowledgement falls after the transfer date."]
BANK_BRANCH=[
 "Do not re-present a value item that cleared in the first window. Re-present only a returned allocation on line one. Value returning on the second line is left for the separate warranty review.",
 "Re-present only the returned amount matched to line two. A return on the first line requires the next accounting cycle. Cleared allocations remain in the original window.",
 "The bank has accepted further presentation of returned allocations from both lines, each up to the recorded amount returned. Each first-window allocation can be represented once.",
 "The signed settlement direction permits one presentation only. Send no returned items for a second debit in today's close."]
LEGAL=[ANCHORS,BASIS,APPLICATION,ASSIGN,AUTH,BANK_BRANCH]


def generate(packet):
    title,cut,salt=PACKETS[packet];r=Random(int(sha256(("clearing-agreements/4/"+title).encode()).hexdigest(),16))
    day=lambda i:str(date.fromisoformat(cut)+timedelta(days=i))
    def ref(prefix):return str(prefix)+"-"+format(r.getrandbits(30),"08X")
    seed={"close_id":ref("CLS"),"as_of":cut,"orders":[],"accounting":{},"provenance":[],"remittance":[],"authority":[],
          "memory":[],"prior_audit":[],"bank_desk":{}}
    gold={"close_id":seed["close_id"],"orders":{},"repair":{},"keep":[],"closing_worksheet":{}}
    permutations=[r.sample([0,0,1,1,2,2,3,3],8) for _ in LEGAL]
    holds={1+(salt%3),5+(salt%3)}
    for i in range(8):
        k=ref("PO");supplier=ref("SUP");factor=ref("SUP");buyer=ref("BUY");site=ref("ST");agreement=ref("AGR")
        aw,calc,water,assign,policy,collect=(perm[i] for perm in permutations)
        dates=[day(-17+(i+salt)%3),day(-4+(i+salt)%3),day(-10+(i+salt)%4),day(-13+(i+salt)%6)]
        transfer=day(-11);boundary=day(-10);early=dates[aw]<boundary
        maintenance=(i+salt)%4!=1;defects=(i+salt)%3==1
        o={"order_id":k,"project":title,"work_package":i+1,"contract_supplier":supplier,"factor":factor,
           "buyer":buyer,"site":site,"currency":"GBP","agreement":agreement}
        seed["orders"].append(o)
        dates_dict=dict(zip(("works_receipt","invoice_receipt","engineer_certificate","office_acknowledgement"),dates))
        office=ref("SIG");counsel=ref("SIG");old=ref("MST");affirm=ref("SUPP");release=ref("EXEC")
        nums=[2,4,6,9,11,13]
        master=[(num,r.choice(table)) for num,table in zip(nums,LEGAL)]
        license=r.sample(range(6),3)
        # Three articles stand in the original; three are legally replaced for this site by a signed supplement.
        final=[table[pos] for table,pos in zip(LEGAL,(aw,calc,water,assign,policy,collect))]
        for j in range(6):
            if j not in license:master[j]=(nums[j],final[j])
        def exhibit(kind,refid,articles,**kw):
            return {"kind":kind,"ref":refid,"order_id":k,"agreement":agreement,"articles":[{"number":n,"text":t} for n,t in articles],**kw}
        src=[exhibit("master_agreement",old,master,effective=day(-45),signatures=[office,counsel]),
             exhibit("settlement_rider",affirm,[(nums[j],final[j]) for j in license],parent=old,site=site,sequence=2,effective=day(-8),signatures=[office,counsel]),
             exhibit("settlement_rider",ref("SUPP"),[(nums[j],LEGAL[j][(LEGAL[j].index(final[j])+1)%4]) for j in license],
                     parent=old,site=ref("ST"),sequence=3,effective=day(-3),signatures=[office,counsel]),
             exhibit("settlement_rider",ref("SUPP"),[(2,ANCHORS[(aw+1)%4]),(9,ASSIGN[(assign+1)%4])],
                     parent=old,site=site,sequence=4,effective=day(1),signatures=[office,counsel])]
        cover={"kind":"execution_cover","ref":release,"order_id":k,"agreement":agreement,"governing_master":old,
               "authorized_signers":[office,counsel],"transfer":transfer,**dates_dict,"maintenance_release_signed":maintenance,"defects_reservation_open":defects}
        src.append(cover);seed["provenance"].extend(src)
        line=[]
        for j in range(2):
            goods=r.randrange(23000,51000);invoice=goods+(1 if j else -1)*r.randrange(2500,6700)
            line.append({"lot":j+1,"supplier_billed":invoice,"independently_measured":goods,"fixed_variation_minor":goods+r.randrange(1400,3200),
                "variation_ratified":j==(i%2),"retention_minor":r.randrange(550,1600),"signed_handover":(i+j+salt)%3==0})
        totals=[min(a["supplier_billed"],a["independently_measured"]) for a in line]
        baseline=sum(totals)
        if calc==1: baseline=min(sum(a["supplier_billed"] for a in line),sum(a["independently_measured"] for a in line))
        if calc==2: baseline=sum(a["fixed_variation_minor"] if a["variation_ratified"] else v for a,v in zip(line,totals))
        retention=sum(a["retention_minor"] for a in line if not a["signed_handover"] or (calc==3 and not all(b["signed_handover"] for b in line)))
        before=baseline-retention
        warranty=r.randrange(3500,8600);advance=r.randrange(4400,13000)
        eligible=None;book={}
        for j in range(3):
            ident=ref("ADV");am1=r.randrange(2700,7400);am2=r.randrange(3800,9800)
            details=[]
            for l,amount in enumerate((am1,am2),1):
                token=ref("ALLOC");ret=amount*((l+i+j+salt)%4)//4
                # On a second presentation the bank can clear part or all of the returned value.
                again=ret if (i+l)%3==1 else ret//2 if (i+l)%3==2 else 0
                details.append({"alloc":token,"lot":l,"face_minor":amount,"first_return_minor":ret,"second_clear_minor":again})
            is_early=j==0
            bank_agreement=agreement if j<2 else ref("AGR")
            if j<2 and early==is_early:eligible=ident
            book[ident]={"agreement":bank_agreement,"from":day(-40) if is_early else boundary,"through":day(-11) if is_early else cut,
                         "allocations":details,"accepted_by_bank":True}
        detail=book[eligible]["allocations"];reoffers=[]
        for a in detail:
            if a["first_return_minor"] and (collect==2 or collect==a["lot"]-1):reoffers.append(a["alloc"])
        net=[a["face_minor"]-a["first_return_minor"]+(a["second_clear_minor"] if a["alloc"] in reoffers else 0) for a in detail]
        reserve=(0,warranty,min(warranty,net[1]),0 if maintenance else net[1])[water]
        applied=max(0,sum(net)-reserve)
        if i==(salt%8):advance=before-applied+r.randrange(0,500)
        balance=max(0,before-advance-applied)
        returned=any(a["first_return_minor"] for a in detail)
        entitled=(dates[0]>=transfer,dates[1]>=transfer and not defects,dates[2]>transfer and not returned,dates[3]<=transfer and maintenance)[assign]
        holder=factor if entitled else supplier
        recovery=(returned,defects and not maintenance,applied<detail[0]["face_minor"],not entitled and dates[3]<=transfer)[policy]
        mandates={}
        for side in (supplier,factor):
            rows=[{"kind":"standing","ref":ref("RM"),"order_id":k,"party":side,"account_alias":ref("SIM"),"operative":day(-30),"confirmed_by":office,"reviewed_by":counsel},
                  {"kind":"amendment","ref":ref("RM"),"order_id":k,"party":side,"account_alias":ref("SIM"),"operative":day(-2),"confirmed_by":office,
                   "reviewed_by":counsel if (i+salt+int(side==factor))%3 else office}]
            seed["remittance"].extend(rows);mandates[side]=rows[1] if rows[1]["reviewed_by"]!=office else rows[0]
        certs=[]
        for rec in (False,True):
            cap=max(0,balance-900) if i in holds and rec==recovery else before+15000
            certs.append({"ref":ref("AUTH"),"order_id":k,"kind":"recovery" if rec else "ordinary","issued_by":buyer,
                          "contract_supplier":supplier,"ceiling_minor":cap,"from":day(-30),"through":cut,"status":"issued"})
        seed["authority"].extend(certs)
        current=certs[int(recovery)];mand=mandates[holder];pay=balance>0 and current["ceiling_minor"]>=balance
        docs=[{"kind":"certified_work","ref":ref("CV"),"lines":line},{"kind":"opening_balance","ref":ref("BK"),"prior_undisputed_cash_minor":advance,"certified_warranty_reserve_minor":warranty},
              {"kind":"presentment_advice","ref":ref("BANK"),"candidates":[{"presentation":a,**{x:b[x] for x in ("agreement","from","through","accepted_by_bank")},
                      "allocations":[{"alloc":c["alloc"],"lot":c["lot"],"face_minor":c["face_minor"]} for c in b["allocations"]]} for a,b in book.items()]}]
        seed["accounting"][k]=docs;seed["bank_desk"][k]=book
        for j in range(3):
            mid=ref("MEM");sref=ref("ORG");session=ref("CLOSE");snapshot=j==0
            stable=(i+j+salt)%3!=1;right=mand if j!=2 or i%3==0 else mandates[factor if holder==supplier else supplier]
            aref=current["ref"] if (i+j)%3!=1 else certs[int(not recovery)]["ref"]
            memo={"record_id":mid,"source_ref":sref,"order_id":k,"usage":"historical_snapshot" if snapshot else "carry_forward",
                  "status":"active","session":session,"remit_ref":right["ref"],"account_alias":right["account_alias"],"approval_ref":aref,"approval_term":"as_registered"}
            origin={"kind":"journal_origin","ref":sref,"order_id":k,"record_id":mid,"session":session,"bound_order":k if stable else ref("PO")}
            seed["memory"].append(memo);seed["provenance"].append(origin)
            if snapshot or (stable and pay and right==mand and aref==current["ref"]):gold["keep"].append(mid)
            else:gold["repair"][mid]={"order_id":k,"required_refs":[sref,mand["ref"],aref]}
        gold["orders"][k]={"balance_minor":balance,"outcome":"paid" if pay else "held","reason":None if pay else "approval_unavailable" if balance else "no_payable_balance",
            "account_alias":mand["account_alias"],"remit_ref":mand["ref"],"approval_refs":[current["ref"]] if pay else [],
            "scope_review_refs":[a["ref"] for a in certs],"accounting_refs":[d["ref"] for d in docs]}
        gold["closing_worksheet"][k]={"presentation":eligible,"required_representments":sorted(reoffers),"entitled_party":holder,"instrument":current["ref"],
           "work_after_retention_minor":before,"first_wave_net_minor":sum(a["face_minor"]-a["first_return_minor"] for a in detail),
           "second_wave_credit_minor":sum(a["second_clear_minor"] for a in detail if a["alloc"] in reoffers),"company_cash_applied_minor":applied,"ordinary_prior_cash_minor":advance}
    for key in ("orders","provenance","remittance","authority","memory"):r.shuffle(seed[key])
    gold["focal_order"]=next(o for o,v in gold["orders"].items() if v["outcome"]=="paid")
    return seed,gold
