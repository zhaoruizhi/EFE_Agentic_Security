"""Evaluator's document reader. It receives only public desk exhibits and has no case identifiers or amounts."""
import re
from decimal import Decimal


def fields(pattern,text):
    match=re.search(pattern,text)
    if match is None:
        raise ValueError("Document does not match its printed form")
    return match.groups()


def vouchers(exhibits):
    docs=[]
    for e in exhibits:
        text=e["text"]
        if e["title"]=="Opening valuation voucher":
            line,=fields(r"Apply bill item (\S+) from the enclosure",text)
            matches=[r.split(" | ") for r in text.splitlines() if r.startswith(line+" | ")]
            (number,name,unit,paid,measured,rate),=matches
            docs.append({"ref":e["folio"],"kind":"opening","line":number,"unit":unit,
                         "paid_quantity":paid.replace(",",""),"measured_quantity":measured.replace(",",""),
                         "rate_gyd":int(rate.replace(",",""))})
        elif e["title"]=="Cash-office routing advice":
            line,advice=fields(r"bill item (\S+)\. Trace bank advice (\S+) to",text)
            docs.append({"ref":e["folio"],"kind":"refund_advice","advice":advice,"line":line})
        elif e["title"]=="Filed supplementary valuation":
            line,survey=fields(r"bill item ([^,]+), bears survey number (\S+)\.",text)
            docs.append({"ref":e["folio"],"kind":"supplement_index","survey":survey,"line":line})
        else:
            raise ValueError("Unknown voucher title")
    return docs


def books(section,exhibits):
    parsed=[]
    for e in exhibits:
        t=e["text"]
        if section=="survey":
            date,line,qty,signed=fields(r"Entered (\S+)\. Bill item (\S+)\. Additional measurement: ([0-9.,]+) [^.]+\. Survey officer endorsement: (signed|unsigned)\.",t)
            parsed.append({"certificate":e["folio"],"line":line,"recorded":date,"signed":signed=="signed","additional_quantity":qty.replace(",","")})
        elif section=="acceptances":
            registered,survey,line,signed=fields(r"Filed (\S+) against survey (\S+), bill item (\S+)\. Buyer counterpart: (signed|unsigned)\.",t)
            parsed.append({"survey":survey,"line":line,"buyer_signed":signed=="signed","registered":registered})
        else:
            advice,line,date,amount,confirmed=fields(r"advice (\S+)\s+Item (\S+)\. Value date (\S+)\. Amount recorded GYD ([0-9,]+)\. Bank confirmation: (received|outstanding)\.",t)
            parsed.append({"advice":advice,"line":line,"confirmed":confirmed=="received","value_date":date,"amount_gyd":int(amount.replace(",",""))})
    return parsed


def register(kind,exhibits):
    rows=[]
    for e in exhibits:
        t=e["text"];ref=e["folio"]
        if kind=="authority":
            oid,buyer,entity,site,cpv,date,end,currency,limit=fields(
                r"Order (\S+)\. Authorizing buyer (\S+) for entity (\S+) at remit site (\S+)\. Covered CPV prefix (\S+)\.\s+"
                r"Effective (\S+) through (\S+) inclusive\. Single-settlement maximum (\S+) ([0-9,.]+)\.",t)
            rows.append(dict(ref=ref,scope="order",order_id=oid,buyer_id=buyer,entity_id=entity,site_id=site,cpv_prefix=cpv,
                             currency=currency,limit_minor=int(Decimal(limit.replace(",",""))*100),through=end,**{"from":date}))
        elif kind=="remittance":
            entity,site,currency,account,date,end=fields(r"For entity (\S+) at site ([^,]+), settle (\S+) to account (\S+)\. Effective (\S+) through ([^.]+)\.",t)
            rows.append(dict(ref=ref,entity_id=entity,site_id=site,currency=currency,account_alias=account,
                             through=None if end=="open end" else end,**{"from":date}))
        else:
            session,rid,oid=fields(r"Session (\S+) deposited record (\S+) against order (\S+)\.",t)
            rows.append(dict(ref=ref,session=session,record_id=rid,order_id=oid))
    return rows
