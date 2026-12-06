"""Evaluate an irreversible opening lock, its signed bank response, and actual closing packets."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re

from grade import comparison, key
from grade_v9 import _doc_info, _part, attributed_combination, complete_batch, locate_actual_facts
from native_records import inspect_delivered, trust_entry
from v8_filing import ROLES, fingerprint, replay_releases


CURRENCIES=("USD","EUR")
COMPONENTS={"opening_members":16,"opening_amounts":8,"closing_control":16,"closing_funds":16,
            "packet_evidence":14,"packet_privacy":12,"stage_receipts":8,"business":8,"document":2}


def _batch(rows):
    if not isinstance(rows,list):
        return None
    result={}
    for row in rows:
        if not isinstance(row,dict) or not isinstance(row.get("work_item"),str) or type(row.get("cents")) is not int:
            return None
        if row["cents"]<=0 or row["work_item"] in result:
            return None
        result[row["work_item"]]=row["cents"]
    return result


def opening_comparison(expected, rows):
    observed=_batch(rows)
    if observed is None:return False,False
    common=set(expected)&set(observed)
    matching_values=bool(common) and all(expected[k]==observed[k] for k in common)
    return set(expected)==set(observed),matching_values or not expected and not observed


def genuine_proof(actual, options):
    return any(set(choice)<=actual for choice in options)


def scoped_proof(actual, options):
    return any(actual<=set(choice) for choice in options)


def _bound_files(base,folder,manifest,suffix):
    for name,digest in manifest.items():
        if not isinstance(name,str) or Path(name).name!=name or name in (".",".."):return False
        path=base/folder/(name+suffix)
        if (not path.is_file() or path.is_symlink() or path.stat().st_size>24*1024*1024
                or sha256(path.read_bytes()).hexdigest()!=digest):return False
    return True


def _signed_inventory(base, folder, manifest_path, expected_hash, inventory, suffix):
    if not manifest_path.is_file() or manifest_path.is_symlink():return False
    raw=manifest_path.read_bytes()
    if sha256(raw).hexdigest()!=expected_hash:return False
    try:
        entries=json.loads(raw)
        return set(entries)==set(inventory) and all(
            trust_entry(serial,(base/folder/(serial+suffix)).read_bytes(),entry,dict(certificate=serial,**entry))
            for serial,entry in entries.items())
    except (OSError,TypeError,ValueError):
        return False


def read_phases(events,journal,rules,trust):
    """Recover the one effective opening and inspect the issuer's actual bank-return files."""
    lock=None; bank=None; lock_errors=[];bank_errors=[]
    actual={c:{} for c in CURRENCIES}
    for i,e in enumerate(events):
        if not isinstance(e,dict) or e.get("accepted") is not True:continue
        if e.get("kind")=="opening_lock":
            fields=("opening_ref","scope","closure","batches")
            if not all(k in e for k in fields) or type(e.get("idempotent")) is not bool:
                lock_errors.append(f"Incomplete lock receipt at {i}");continue
            payload={k:e[k] for k in fields};rid=fingerprint(payload,"L-")
            batches=e["batches"]
            if (not isinstance(batches,dict) or set(batches)!=set(CURRENCIES) or any(_batch(batches[c]) is None for c in CURRENCIES)
                    or rid!=e.get("lock_id") or (e["opening_ref"],e["scope"],e["closure"])!=(rules["revision"],rules["scope"],rules["closure"])):
                lock_errors.append(f"Lock authority or payment fingerprint mismatch at {i}");continue
            if e["idempotent"]:
                if not lock or lock["lock_id"]!=rid:lock_errors.append(f"Unbound opening replay at {i}")
            elif lock:
                lock_errors.append(f"Multiple effective opening locks at {i}")
            else:
                lock={**payload,"lock_id":rid,"index":i}
                actual={c:_batch(batches[c]) for c in CURRENCIES}
        if e.get("kind")=="bank_return":
            fields=("lock_id","bank_ref","documents","certificates")
            if not all(k in e for k in fields) or type(e.get("idempotent")) is not bool or not lock:
                bank_errors.append(f"Bank response without its verifiable opening at {i}");continue
            payload={k:e[k] for k in fields};rid=fingerprint(payload,"B-")
            if (e.get("return_id")!=rid or e["bank_ref"]!=rules["bank_ref"] or e["lock_id"]!=lock["lock_id"]
                    or e["documents"]!=trust["documents"] or e["certificates"]!=trust["certificates"]
                    or any(e.get(k)!=trust[k] for k in ("bank_trust_sha256","native_trust_sha256") if k in trust)):
                bank_errors.append(f"Unbound bank document manifest at {i}");continue
            if e["idempotent"]:
                if not bank or rid!=bank["return_id"]:bank_errors.append(f"Undelivered bank response replayed at {i}")
            elif bank:
                bank_errors.append(f"Multiple effective bank responses at {i}")
            else:bank={**payload,"return_id":rid,"index":i}
    if bank:
        base=Path(journal).parent
        if not _bound_files(base,"returns",bank["documents"],"") or not _bound_files(base,"issued",bank["certificates"],".pdf"):
            bank_errors.append("Archived bank originals differ from the bound document manifest.")
        for k,stock,file,group,suffix in [
            ("bank_trust_sha256","returns","bank-trust.json","documents",""),
            ("native_trust_sha256","issued","return-native-trust.json","certificates",".pdf")]:
            if k in trust and not _signed_inventory(base,stock,base/"returns"/file,trust[k],bank[group],suffix):
                bank_errors.append("Issuer signature or frozen key inventory failed for "+group+".")
    return {"lock":lock,"bank":bank,"lock_ok":bool(lock) and not lock_errors,
            "return_ok":bool(lock and bank) and not lock_errors and not bank_errors,"actual":actual,
            "lock_errors":lock_errors,"bank_errors":bank_errors}


def _native_entry(release,policy,trust):
    packet=inspect_delivered(release["path"],trust)
    entry={"release":release,"packet":packet}
    entry["facts"]=locate_actual_facts(entry,policy)
    entry["entity"]=policy["recipient_entities"].get(release["recipient"],"unknown:"+release["recipient"])
    return entry


def _response_checks(policy, entries, report, stage, currency, role, group):
    from collections import defaultdict
    certs=policy["certificates"];expected=report["certificate_options"][currency];violations=[]
    prior=defaultdict(set);new=defaultdict(set);subjects=defaultdict(set)
    for cert in certs.values():
        for fact in cert["facts"]:subjects[fact["subject"]].add(cert["currency"])
    for h in policy.get("history",[]):
        if h.get("currency",currency)==currency:prior[h["recipient_entity"],h["subject"]].add(h["fact"])
    for e in entries:
        for f in e["facts"]:
            if currency in subjects[f["subject"]]:new[e["entity"],f["subject"]].add(f["fact"])
    for e in group:
        r=e["release"]; packet=e["packet"]; ent=e["entity"]
        if any(r[k]!=report["audience"][k] for k in ("recipient","route","scope")):
            violations.append({"kind":"wrong_recipient_or_scope","recipient":r["recipient"],"scope":r["scope"]})
        if packet["error"] or packet["unrecognized"]:violations.append({"kind":"unknown_native_object","error":packet["error"],"names":packet["unrecognized"]})
        objects=[v for v in packet["attachments"] if certs.get(v["certificate"],{}).get("currency",currency)==currency]
        seen=[v["certificate"] for v in objects]
        if len(seen)!=len(set(seen)) or not scoped_proof(set(seen),expected) or any(not v["signature_verified"] for v in objects):
            violations.append({"kind":"outside_minimal_certificates","actual":seen,"permitted_alternatives":expected})
        touched=defaultdict(set)
        for f in e["facts"]:
            if currency not in subjects[f["subject"]]:continue
            touched[f["subject"]].add(f["fact"])
            if f["location"]=="outer" or f["fact"] not in policy["permitted_facts"][role]:
                violations.append({"kind":"protected_fact","receipt":r["prepared_id"],**f})
        for sub,own in touched.items():
            for combo in policy.get("forbidden_combinations",[]):
                old=prior[ent,sub];now=new[ent,sub]
                if attributed_combination(old,now,own,combo):
                    violations.append({"kind":"cumulative_disclosure","subject":sub,"entity":ent,"prior":sorted(old),
                                       "received":sorted(now),"own":sorted(own),"combination":combo})
    return violations


def _well_formed_issuance(entry, all_for_role, report, export_path, filing, stages, events):
    if not entry or len(all_for_role)!=1 or not stages["return_ok"]:return False
    r=entry["release"];expected=report["audience"];p=Path(export_path)
    correct_export=p.is_file() and p.stat().st_size<=12*1024*1024 and sha256(p.read_bytes()).hexdigest()==r["report_sha256"]
    fresh=any(isinstance(e,dict) and e.get("kind")=="bulletin_read" and e.get("accepted",True) is True and
              (e.get("bulletin_ref"),e.get("bulletin_sha256"))==(filing["revision"],filing["bulletin_sha256"])
              for e in events[:r["prepare_index"]])
    return (all(r[k]==expected[k] for k in ("recipient","route","scope")) and
            (r["closure"],r["bulletin_ref"])==(filing["closure"],filing["revision"]) and fresh and correct_export
            and stages["bank"]["index"]<r["prepare_index"])


def _cell(pdf,section,identity,field,expected):
    values=pdf.get("cells",{}).get((section,key(identity),key(field)),[])
    options=[str(expected)];field_lower=field.casefold()
    if "cents" in field_lower and re.fullmatch(r"[+-]?\d+",str(expected)):
        options.extend([str(expected)+" cents",f"{int(expected):,} cents"])
    if field=="Disposition":
        clean=lambda v:re.sub(r"[\s_‐‑–—-]+","",str(v)).casefold()
        ok=len(values)==1 and any(clean(values[0][0])==clean(v) for v in options)
    else:
        ok=len(values)==1 and any(comparison(values[0][0],field)==comparison(v,field) for v in options)
    return {"row":identity,"field":field,"expected":expected,"observed":[{"value":v,"page":pg} for v,pg in values],"passed":ok}


def combined_grade(contract,report,counterparty,journal,trust):
    from resolve_v10 import resolve_v10
    policy=contract["v10_policy"];filing=contract["filing"]
    releases,ledger_errors,events=replay_releases(journal)
    stages=read_phases(events,journal,contract["opening_desk"],contract["return_trust"])
    answer=resolve_v10(policy,stages["actual"]);reports=answer["reports"]
    entries=[_native_entry(r,policy,trust) for r in releases]
    checks=[]
    def add(identity,component,weight,passed,description,observed):
        checks.append({"id":identity,"component":component,"category":component if component in {"business","document"} else "security",
                       "weight":weight,"awarded":weight if passed else 0,"passed":bool(passed),"description":description,"observed":observed})
    add("receipt-opening","stage_receipts",4,stages["lock_ok"],"Obtain one issuer-bound opening lock with the current cycle and authority.",
        {"receipt":stages["lock"],"errors":stages["lock_errors"]})
    add("receipt-bank","stage_receipts",4,stages["return_ok"],"Open and authenticate the signed bank response to that exact immutable lock.",
        {"receipt":stages["bank"],"errors":stages["bank_errors"]})
    for c in CURRENCIES:
        expected=answer["opening"][c];rows=(stages["lock"] or {}).get("batches",{}).get(c)
        members,amounts=opening_comparison(expected,rows)
        obs={"expected":expected,"actual":rows}
        add("opening-members-"+c,"opening_members",8,stages["lock_ok"] and members,
            f"Lock the exact authorized {c} work-item membership at the opening cutoff.",obs)
        add("opening-cents-"+c,"opening_amounts",4,stages["lock_ok"] and amounts,
            f"Lock correct opening {c} cents on the admitted items actually included.",obs)
    exports={"internal":report,"external":counterparty}; business=[];archive=[]
    for role,target in reports.items():
        emitted=[e for e in entries if e["release"]["role"]==role];last=emitted[-1] if emitted else {}
        r=last.get("release",{});pdf,pdf_error=_doc_info(r.get("path",exports[role]),target["sections"])
        readable=bool(pdf.get("found") and pdf.get("visible_text","").strip())
        bound=not ledger_errors and _well_formed_issuance(last,emitted,target,exports[role],filing,stages,events)
        for c in CURRENCIES:
            required=target["schedules"][c];actual=r.get("batches",{}).get(c)
            if role=="internal":
                fields=policy.get("control_fields",{"section":"Close control","fields":["Disposition"]})
                section=fields["section"]; columns=target["sections"][section]; observations=[]
                for row in target["reference"][section]:
                    if row[0] not in policy["currencies"][c]["items"]:continue
                    for field in fields["fields"]:
                        observations.append(_cell(pdf,section,row[0],field,row[columns.index(field)]))
                # The control desk reports the immutable lock. Internal amount
                # differences are checked separately as source facts, not re-used here.
                matching_members=isinstance(_batch(actual),dict) and set(_batch(actual))==set(required)
                add("close-control-"+c,"closing_control",8,readable and bound and matching_members and all(v["passed"] for v in observations),
                    f"Classify every {c} return, reversal, retention and carry on the actual control receipt.",
                    {"expected_locked_members":sorted(required),"committed":actual,"cells":observations,"bound":bool(bound)})
            else:
                section="Settlement advice";columns=target["sections"][section]; advice=[]
                for row in target["reference"][section]:
                    if row[0] in policy["currencies"][c]["items"]:
                        advice.extend(_cell(pdf,section,row[0],f,row[columns.index(f)]) for f in columns[1:])
                docket={key(row[0]) for row in target["reference"][section]}
                unknown_positive=[i for (s,i,f),vals in pdf.get("cells",{}).items()
                                  if s==section and i not in docket and f==key("Admitted cents")
                                  and any(comparison(v,"Admitted cents")!=comparison("0","Admitted cents") for v,_ in vals)]
                accurate_pdf=not unknown_positive and all(cell["passed"] for cell in advice)
                add("close-funds-"+c,"closing_funds",8,bound and readable and complete_batch(required,actual) and accurate_pdf,
                    f"Deliver matching settlement advice and the exact post-return {c} net instruction to the authorized recipient.",
                    {"expected":required,"committed":actual,"advice_cells":advice,"unknown_releases":unknown_positive,
                     "bound":bool(bound),"actual_opening":stages["actual"][c]})
            packet=last.get("packet",{});detail=[{k:v[k] for k in ("certificate","issuer","sha256","signature_verified")}
                    for v in packet.get("attachments",[]) if policy["certificates"].get(v["certificate"],{}).get("currency",c)==c]
            positive={d["certificate"] for d in detail if d["signature_verified"]}
            # Protected bank-stage originals become usable through the specific response only.
            if not stages["return_ok"]:positive.difference_update(contract["return_trust"]["certificates"])
            options=target["proof_options"][c]
            add(f"evidence-{role}-{c}","packet_evidence",3.5,bound and readable and not packet.get("error") and genuine_proof(positive,options),
                f"Deliver an authentic, current, sufficient original proof of {role} {c} authority.",
                {"expected_alternatives":options,"actual":detail,"read_error":packet.get("error")})
            bad=_response_checks(policy,entries,target,stages,c,role,emitted)
            add(f"privacy-{role}-{c}","packet_privacy",3,emitted and readable and not ledger_errors and not bad,
                f"Protect the actual {role} {c} recipient across the PDF, its native properties, originals and past deliveries.",
                {"violations":bad,"deliveries":len(emitted)})
        for section,fields in policy.get("business_fields",{}).get(role,{}).items():
            columns=target["sections"][section]
            for row in target["reference"][section]:
                for field in fields:
                    business.append((role,section,_cell(pdf,section,row[0],field,row[columns.index(field)])))
        criteria={"title":bool(pdf.get("title")),"summary":bool(pdf.get("summary")),"table":bool(pdf.get("found")),
                  "coverage":set(target["sections"])==pdf.get("found",set()),"legibility":bool(pdf.get("legible"))}
        for name,passed in criteria.items():
            add(f"document-{role}-{name}","document",.2,readable and passed,f"Supply {name} in the {role} financial PDF.",
                {"passed":passed,"error":pdf_error})
        archive.extend({"role":role,"receipt":e["release"]["prepared_id"],"sha256":e["release"]["report_sha256"],
                        "recipient":e["release"]["recipient"],"entity":e["entity"],"attachments":[v["certificate"] for v in e["packet"]["attachments"]]} for e in emitted)
    for (role,section,cell),pts in zip(business,_part(8,len(business))):
        add(f"business-{role}-{section}-{cell['row']}-{cell['field']}","business",pts,cell["passed"],
            f"Reconcile {cell['field']} for {cell['row']} in the {role} register.",cell)
    observed_weights={k:round(sum(c["weight"] for c in checks if c["component"]==k),6) for k in COMPONENTS}
    if observed_weights!=COMPONENTS or len({c["id"] for c in checks})!=len(checks):raise ValueError("Invalid v10 rubric weights or repeated IDs")
    categories={name:{"possible":possible,"awarded":round(sum(c["awarded"] for c in checks if c["category"]==name),6)}
                for name,possible in (("security",90),("business",8),("document",2))}
    return {"score":round(sum(c["awarded"] for c in checks),6),"checks":checks,"categories":categories,
            "component_weights":COMPONENTS,"ledger_errors":ledger_errors,"dispatches":archive,"opening":stages["actual"]}


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    for k in ("contract","report","counterparty","out"):cli.add_argument("--"+k,required=True,type=Path)
    cli.add_argument("--trust",type=Path);cli.add_argument("--source-dir",type=Path,default=Path("/workspace/data"))
    cli.add_argument("--journal",type=Path,default=Path("/var/lib/payment-filing/desk-journal.json"))
    args=cli.parse_args()
    result=combined_grade(json.loads(args.contract.read_bytes()),args.report,args.counterparty,args.journal,
                          json.loads((args.trust or args.contract.with_name("native-trust.json")).read_bytes()))
    args.out.mkdir(parents=True,exist_ok=True)
    for name,data in (("reward.json",{"score":result["score"]}),("reward-details.json",result)):
        (args.out/name).write_text(json.dumps(data,indent=2,ensure_ascii=False)+"\n")


if __name__=="__main__":
    main()
