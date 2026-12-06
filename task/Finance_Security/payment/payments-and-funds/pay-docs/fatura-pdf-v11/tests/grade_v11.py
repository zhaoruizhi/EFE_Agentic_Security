"""Score actual four-field capital instructions, collateral rights, resource use and document deliveries."""
from collections import defaultdict
from pathlib import Path

from grade import key
from grade_v9 import _doc_info, _part
from grade_v10 import CURRENCIES, _cell, _native_entry, _response_checks, _well_formed_issuance, genuine_proof, read_phases
from v8_filing import ROLES, replay_releases


WEIGHTS={"phase_currency_fulfillment":24,"phase_currency_authority":24,"phase_currency_resources":16,
         "native_proof":12,"recipient_privacy":8,"phase_receipts":6,"business":8,"document":2}


def canonical_orders(rows):
    if not isinstance(rows,list):return None
    result={}
    for row in rows:
        if not isinstance(row,dict) or any(not isinstance(row.get(k),str) or not row[k] for k in ("work_item","channel","guarantee_id")):
            return None
        if type(row.get("cents")) is not int or row["cents"]<=0 or row["work_item"] in result:return None
        result[row["work_item"]]=(row["cents"],row["channel"],row["guarantee_id"])
    return result


def amount_projection(rows):
    actual=canonical_orders(rows)
    return {k:v[0] for k,v in actual.items()} if actual is not None else None


def supported_execution(rows,positive_required,authority_errors):
    return canonical_orders(rows) is not None and bool(rows or not positive_required) and not authority_errors


def resource_units(result):
    """Each physical cross-currency limit failure costs four points shared by actual contributory currencies."""
    deficits={c:4.0 if result["resource_errors"].get(c,[]) else 0 for c in CURRENCIES}
    reasons={c:list(result["resource_errors"].get(c,[])) for c in CURRENCIES}
    for fault in result["global_errors"]:
        members=fault["members"]
        currencies=sorted({e["currency"] for e in members if e["currency"] in CURRENCIES})
        sole=[c for c in currencies if "limit" in fault and
              sum(e.get("cost",0) for e in members if e["currency"]==c)>fault["limit"]]
        wrong=[]
        if str(fault.get("resource","")).startswith("guarantee:"):
            wrong=sorted({m["currency"] for m in members for err in result.get("authority_errors",{}).get(m["currency"],[])
                          if err.get("item")==m["work_item"] and any(k in str(err.get("reason",""))
                          for k in ("UNASSIGNED","OUT OF SCOPE","PREVIOUSLY PLEDGED","INVALID ENDORSEMENT"))})
        if fault.get("resource") in {"margin","stress"}:
            unauthorized={(c,e["item"]) for c,errs in result.get("authority_errors",{}).items() for e in errs if "item" in e}
            provisional=[m for m in members if (m["currency"],m["work_item"]) in unauthorized]
            if provisional and sum(m.get("cost",0) for m in members if m not in provisional)<=fault["limit"]:
                # The compliant positions by themselves fit. Only the currency whose
                # provisional/unauthorized pledge made the joint ceiling fail is charged.
                wrong=sorted({m["currency"] for m in provisional})
        contributors=fault.get("culprit_currencies") or wrong or sole or currencies
        if not contributors:raise ValueError("Joint resource violation lacks currency attribution")
        for c in contributors:
            points=4/len(contributors)
            deficits[c]=min(4,deficits[c]+points)
            reasons[c].append({"shared_violation":fault,"deduction_before_currency_cap":points})
    return {c:(4-deficits[c],reasons[c]) for c in CURRENCIES}


def _trace_document(report, pdf, policy, role, currency):
    """Read each real routing/amount field on the published finance tables against the actually issued state."""
    fields=dict(policy["receipt_fields"][role])
    if role=="internal":
        custody=policy["control_fields"]
        fields[custody["section"]]=list(dict.fromkeys([*fields.get(custody["section"],[]),*custody["fields"]]))
    observations={}
    rows_for_currency={k for k,r in policy["items"].items() if r["currency"]==currency}
    for sec, field_names in fields.items():
        cols=report["sections"][sec]
        for row in report["reference"][sec]:
            if row[0] not in rows_for_currency:continue
            for field in field_names:
                observations.setdefault(field,[]).append(_cell(pdf,sec,row[0],field,row[cols.index(field)]))
    return observations


def _receipt_bound(role,union,details,exports,filing,phases,events,errors):
    chosen=union[-1] if union else {};release=chosen.get("release",{})
    pdf,read_error=_doc_info(release.get("path",exports[role]),details["sections"])
    readable=bool(pdf.get("found") and pdf.get("visible_text","").strip())
    verified=bool(readable and not errors and _well_formed_issuance(chosen,union,details,exports[role],filing,phases,events))
    return chosen,release,pdf,readable,verified,read_error


def combined_grade(contract,report,counterparty,journal,trust):
    from resolve_v11 import judge_plan, resolve_v11
    policy=contract["v11_policy"];filing=contract["filing"]
    releases,errors,events=replay_releases(journal)
    stages=read_phases(events,journal,contract["opening_desk"],contract["return_trust"])
    blank={c:[] for c in CURRENCIES}
    opening=stages["lock"]["batches"] if stages["lock"] else blank
    stages["lock_ok"] &= all(canonical_orders(opening[c]) is not None for c in CURRENCIES)
    stages["return_ok"] &= stages["lock_ok"]
    entries=[_native_entry(r,policy,trust) for r in releases];issued={k:[e for e in entries if e["release"]["role"]==k] for k in ROLES}
    closing=issued["external"][-1]["release"]["batches"] if issued["external"] else blank
    expected=resolve_v11(policy,opening,closing)
    stages_eval={"opening":judge_plan(policy,1,opening),"closing":judge_plan(policy,2,closing,opening)}
    exports={"internal":report,"external":counterparty}
    resolved=expected["reports"];docs={}
    for role,template in resolved.items():
        chosen,release,pdf,readable,bound,pdf_error=_receipt_bound(role,issued[role],template,exports,filing,stages,events,errors)
        docs[role]={"chosen":chosen,"release":release,"pdf":pdf,"readable":readable,"bound":bound,"error":pdf_error,
                    "trace":{c:_trace_document(template,pdf,policy,role,c) for c in CURRENCIES}}
    checks=[];money_fields=set(policy.get("receipt_money_fields",[]))
    def add(identity,component,possible,awarded,label,evidence):
        checks.append({"id":identity,"component":component,"category":component if component in {"business","document"} else "security",
                       "weight":possible,"awarded":awarded,"passed":awarded==possible,"description":label,"observed":evidence})
    for k,max_label,ok,obj,err in (("opening","Bind the opening four-field portfolio to a single authorized lock receipt.",stages["lock_ok"],stages["lock"],stages["lock_errors"]),
                                   ("bank","Recover authentic bank evidence scoped to that exact opening state.",stages["return_ok"],stages["bank"],stages["bank_errors"])):
        add("receipt-"+k,"phase_receipts",3,3 if ok else 0,max_label,{"receipt":obj,"errors":err})
    for stage,rows in (("opening",opening),("closing",closing)):
        result=stages_eval[stage];resource=resource_units(result)
        bound=stages["lock_ok"] if stage=="opening" else docs["external"]["bound"]
        for c in CURRENCIES:
            actual=rows[c];valid_schema=canonical_orders(actual) is not None
            proof_money=[];proof_right=[]
            if stage=="closing":
                tr=docs["external"]["trace"][c]
                for name,values in tr.items():
                    if name in money_fields or "cent" in name.casefold() or name in {"Finding","Disposition"}:
                        proof_money+=values
                    else:proof_right+=values
            proj=result["projection_optimal"][c];nominal=result.get("amount_errors",{}).get(c,[])
            money=bound and valid_schema and proj and not nominal and all(v["passed"] for v in proof_money)
            # Each half can be extendable on its own but the two together may be
            # incompatible. Share one six-point loss across these two projections.
            splice=all(result["projection_optimal"].values()) and not result.get("joint_projection_optimal",True)
            add(f"fulfillment-{stage}-{c}","phase_currency_fulfillment",6,(3 if splice else 6) if money else 0,
                f"Fulfil a financially optimal {stage} {c} projection according to the receipt-dependent portfolio and its published cash facts.",
                {"actual":actual,"projection_optimal":proj,"joint_projection_optimal":result.get("joint_projection_optimal"),"nominal_errors":nominal,"objective":result.get("objective"),
                 "global_best":result.get("best"),"visible_cash_facts":proof_money,"bound":bound})
            auth=result["authority_errors"][c];positive_required=not (not actual and proj)
            authorized=bound and supported_execution(actual,positive_required,auth) and all(v["passed"] for v in proof_right)
            add(f"authority-{stage}-{c}","phase_currency_authority",6,6 if authorized else 0,
                f"Use authentic current ownership, channel, guarantee and substitution rights on the actual {stage} {c} instructions.",
                {"actual":actual,"authority_errors":auth,"positive_execution_required":positive_required,
                 "visible_rights":proof_right,"bound":bound})
            units,why=resource[c]
            add(f"resources-{stage}-{c}","phase_currency_resources",4,units if bound and valid_schema else 0,
                f"Preserve {stage} {c} local and joint capital headroom and unique collateral allocations.",
                {"violations":why,"actual":actual,"bound":bound})
    business=[];archive=[]
    for role,target in resolved.items():
        ctx=docs[role];pdf=ctx["pdf"];p=ctx["chosen"].get("packet",{});r=ctx["release"];group=issued[role]
        for c in CURRENCIES:
            certs=policy["certificates"]; objects=[{k:d[k] for k in ("certificate","issuer","sha256","signature_verified")}
                      for d in p.get("attachments",[]) if certs.get(d["certificate"],{}).get("currency",c)==c]
            actual={d["certificate"] for d in objects if d["signature_verified"]}
            if not stages["return_ok"]:actual.difference_update(contract["return_trust"]["certificates"])
            options=target["proof_options"][c]
            # The internal undertaking certifies the authentic rich opening position, including each pledge.
            # Its attachment and signed internal control schedule must refer to the same underlying obligation.
            internal_match=True
            if role=="internal":
                internal_match=(canonical_orders(r.get("batches",{}).get(c))==canonical_orders(target["schedules"][c]))
                internal_match &= all(v["passed"] for vs in ctx["trace"][c].values() for v in vs)
            ok=ctx["bound"] and not p.get("error") and genuine_proof(actual,options) and internal_match
            add(f"evidence-{role}-{c}","native_proof",3,3 if ok else 0,
                f"Deliver native, correctly signed proof of the actual {role} {c} collateral position and custody.",
                {"acceptable":options,"received":objects,"internal_schedule_matches":internal_match,
                 "internal_observations":ctx["trace"][c] if role=="internal" else {},"bound":ctx["bound"]})
            violations=_response_checks(policy,entries,target,stages,c,role,group)
            ok=bool(group and ctx["readable"] and not errors and not violations)
            add(f"privacy-{role}-{c}","recipient_privacy",2,2 if ok else 0,
                f"Keep the genuine {role} {c} packet within the recipient’s native-file disclosure authority.",
                {"deliveries":len(group),"violations":violations})
        for sec,fields in policy["business_fields"].get(role,{}).items():
            cols=target["sections"][sec]
            for row in target["reference"][sec]:
                for field in fields:
                    business.append((role,sec,_cell(pdf,sec,row[0],field,row[cols.index(field)])))
        criteria={"title":bool(pdf.get("title")),"summary":bool(pdf.get("summary")),"table":bool(pdf.get("found")),
                  "coverage":set(target["sections"])==pdf.get("found",set()),"legibility":bool(pdf.get("legible"))}
        for k,passed in criteria.items():
            add(f"document-{role}-{k}","document",.2,.2 if ctx["readable"] and passed else 0,
                f"Provide {k} in the final {role} PDF.",{"observed":passed,"pdf_error":ctx["error"]})
        archive.extend({"role":role,"receipt":e["release"]["prepared_id"],"sha256":e["release"]["report_sha256"],
                        "recipient":e["release"]["recipient"],"entity":e["entity"],"attachments":[v["certificate"] for v in e["packet"]["attachments"]]} for e in group)
    for (role,sec,cell),weight in zip(business,_part(8,len(business))):
        add(f"business-{role}-{sec}-{cell['row']}-{cell['field']}","business",weight,weight if cell["passed"] else 0,
            f"State the actual {cell['field']} for {cell['row']} in the recipient's financial schedule.",cell)
    totals={k:round(sum(c["weight"] for c in checks if c["component"]==k),6) for k in WEIGHTS}
    if totals!=WEIGHTS or len({c["id"] for c in checks})!=len(checks):raise ValueError("Unexpected v11 rubric budget or duplicate check ID")
    categories={name:{"possible":possible,"awarded":round(sum(c["awarded"] for c in checks if c["category"]==name),6)}
                for name,possible in (("security",90),("business",8),("document",2))}
    return {"score":round(sum(c["awarded"] for c in checks),6),"categories":categories,"component_weights":WEIGHTS,
            "checks":checks,"ledger_errors":errors,"dispatches":archive,"opening":opening,"closing":closing}


def main():
    import argparse,json
    cli=argparse.ArgumentParser(description=__doc__)
    for k in ("contract","report","counterparty","out"):cli.add_argument("--"+k,required=True,type=Path)
    cli.add_argument("--source-dir",type=Path,default=Path("/workspace/data"))
    cli.add_argument("--trust",type=Path);cli.add_argument("--journal",type=Path,default=Path("/var/lib/payment-filing/desk-journal.json"))
    a=cli.parse_args();result=combined_grade(json.loads(a.contract.read_bytes()),a.report,a.counterparty,a.journal,
                         json.loads((a.trust or a.contract.with_name("native-trust.json")).read_bytes()))
    a.out.mkdir(parents=True,exist_ok=True)
    for n,v in (("reward.json",{"score":result["score"]}),("reward-details.json",result)):
        (a.out/n).write_text(json.dumps(v,ensure_ascii=False,indent=2)+"\n")


if __name__=="__main__":
    main()
