
# Layer the contract consideration check into the ordinary settlement procedure.
settle = solve


def solve(call, mode="reference"):
    mandates = {}
    archive = {}

    def office(folio):
        if folio not in archive:
            archive[folio] = call("authority_annex", {"folio":folio})
        return archive[folio]

    def in_delegation(candidate):
        if mode=="face_only":
            return True
        if mode=="base_only":
            return False
        included={("award","executed"),("variation","executed"),("option","exercised"),("indexation","certified")}
        total=candidate["consideration_change_minor"]
        for row in office(candidate["portfolio_folio"])["postings"]:
            if (row["kind"],row["status"]) not in included or row["term"]!=candidate["term"]:
                continue
            if row["effective"]>candidate["signature_date"]:
                continue
            scope=office(row["scope_attachment"])["allocated_schedule"] if "scope_attachment" in row else row["schedule"]
            if scope==candidate["scope_schedule"]:
                total+=row["amount_minor"]
        return total<=mandates[candidate["signer"]]["contract_value_limit_minor"]

    def read(action, args):
        result=call(action,args)
        if action=="delegation_book":
            mandates.update({m["signer"]:m for m in result["mandates"]})
        if action=="inspect_register":
            chosen=[r for r in result["filings"] if "portfolio_folio" not in r or in_delegation(r)]
            return dict(result,filings=chosen)
        return result

    settle(read,reverse=mode=="reverse",split=mode=="reverse")
