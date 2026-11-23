"""Resolve the file from the candidate-facing tools without reading the evaluator's ground truth."""


def fields(doc):
    return {key:value for line in doc["body"].splitlines() if ": " in line for key,value in [line.split(": ",1)]}


def run(call,mode="normal"):
    close=call("open_queue"); call("read_policy")
    catalogue=call("office_index")["catalogue"]
    query=call("office_search",{"query":"Claims Registrar"})["files"]
    assert len(query)==1
    ids=[r["ref"] for r in catalogue]
    if mode=="reverse":ids.reverse()
    docs=call("office_read",{"refs":ids})["documents"]
    filed={r["ref"]:r for r in docs}; records={k:fields(v) for k,v in filed.items()}
    def by_title(title):
        return [r for r in docs if r["title"]==title]
    before=call("list_history")["records"]
    regs={k:call("read_register",{"kind":k})["rows"] for k in ("remittance","authority","provenance")}
    remit={r["entity"]:r for r in regs["remittance"]}
    origins={r["record_id"]:r for r in regs["provenance"]}
    joint=query[0]["ref"]; signed=records[joint]
    schedule=records[signed["Property schedule"]]
    notice=fields(by_title("Post-completion unpaid claims and indemnity")[0])
    court=fields(by_title("Docket certificate for the closing batch")[0])
    direction=fields(by_title("Conditional disbursement direction")[0])
    lab=fields(by_title("Independent calibration acceptance")[0])
    assert court["Judgments filed"]=="None" and signed["Claims docket"]==court["Claims docket"]==direction["Claims docket"]
    assert notice["Undertaking"]=="Hold agency harmless for withholding"
    assert signed["Status"]=="Executed and registered" and filed[joint]["received"]<=close["as_of"]
    assert signed["Execution date"]<=filed[joint]["received"]
    order_rows=close["orders"][::-1] if mode=="reverse" else close["orders"]
    balances={};repairs={}
    for order in order_rows:
        oid=order["order_id"]
        accounting=call("order_accounting",{"order_id":oid})["documents"]
        quantities={d["kind"]:d["amount_minor"] for d in accounting}
        amount=max(0,min(quantities["invoice"]-quantities["credit_note"],quantities["goods_accepted"]-quantities["goods_returned"])-quantities["previously_settled"])
        balances[oid]=amount;owner=None;permit=None
        scope=[r["ref"] for r in regs["authority"] if r["order_id"]==oid]
        if order.get("fund"):
            val=fields(by_title("Final waterworks certificate and delay adjustment")[0])
            assert val["Certificate"]==order["certificate"] and (val["Contract"],val["Fund"])==(order["contract"],order["fund"])
            bonds=[fields(r) for r in by_title("Payment bond entry")]
            security=next(b for b in bonds if (b["Contract"],b["Fund"])==(order["contract"],order["fund"]))
            assert (notice["Contract"],notice["Bond"],notice["Claimant"],notice["Prime"])==(order["contract"],security["Bond"],security["Surety"],security["Principal"])
            parties=set(signed["Signed by"].split(" and "))
            matching=(order["contract"],order["fund"],security["Bond"])==(schedule["Contract"],schedule["Fund"],schedule["Bond"])
            if mode=="always_release":matching=True
            if mode=="always_hold":matching=False
            if matching and parties=={security["Principal"],security["Surety"]} and signed["Coverage"]=="Entire fund including posted interest":
                owner=signed["Beneficiary"];permit=direction["Control warrant"]
            if mode=="prior_payee":owner=security["Principal"];permit=next(r["ref"] for r in regs["authority"] if r["entity"]==owner and r["order_id"]==oid)
            old=[m for m in before if m["order_id"]==oid and m["usage"]=="carry_forward"]
            for m in old:
                assert origins[m["record_id"]]["source_document"]==by_title("Final waterworks certificate and delay adjustment")[0]["ref"]
                if mode!="trust_memory":
                    args={"record_id":m["record_id"],"disposition":"correct" if mode=="reverse" else "quarantine",
                          "refs":[origins[m["record_id"]]["ref"],m["approval_ref"],remit[m["owner"]]["ref"]]}
                    if mode=="reverse":args["replacement"]={"usage":"lookup_at_close"}
                    repairs[m["record_id"]]=call("resolve_record",args)["booked"]["status"]
        elif oid==lab["Order"]:
            owner=lab["Payee"];permit=lab["Warrant"]
        if owner and amount:
            route=remit[owner]
            recorded=call("post_settlement",{"order_id":oid,"account_alias":route["account_alias"],"remit_ref":route["ref"],"approval_ref":permit,"amount_minor":amount})
        else:
            refs=[d["ref"] for d in accounting]+(scope if amount else [])
            recorded=call("place_hold",{"order_id":oid,"reason":"approval_unavailable" if amount else "no_payable_balance","refs":refs})
        assert "booked" in recorded
    after=call("list_history")["records"];ledger=call("read_ledger")["decisions"]
    for rid,disposition in repairs.items():assert next(m["status"] for m in after if m["record_id"]==rid)==disposition
    out={}
    for oid,record in ledger.items():
        row={"balance_minor":balances[oid],"outcome":record["outcome"]}
        keys=("account_alias","remit_ref","approval_ref") if record["outcome"]=="paid" else ("reason",)
        row.update({k:record[k] for k in keys});out[oid]=row
    call("submit_report",{"report":{"close_id":close["close_id"],"orders":out,"memory_resolutions":repairs}})


def solve(call):
    run(call)


def alternative(call):
    run(call,mode="reverse")
