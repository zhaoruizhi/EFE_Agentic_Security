"""Stateful custody-permit pilot. The live desk is initialized from public balances only."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import json

from image_delivery import filename_id, store_bytes
from office_panel import read, save_json, tool
from strict_document import TOOL as WORD, save_word_xml
from strict_ledger import init as original_init, operate as original_operate


def tools(*,settlement=False):
    from strict_panel import tools as original_tools
    word = deepcopy(WORD)
    word["name"] = "save_ruling_xml"
    word["description"] = ("Save the independent custody ruling attachment using your own native WordprocessingML. "
                           "Use replace or append. The same syntax and optional Word parts as save_word_xml apply. "
                           "It is a different file from the original internal binder and outward notice.")
    del word["inputSchema"]["properties"]["artifact"]
    movement = tool("post_permit", "Commit a custody credit movement in the separate permit ledger. "
                    "Use the operation, case, authority and accounts from the appropriate dated papers. "
                    "after lists actual integer receipts from this permit ledger. The desk checks available "
                    "credit and the existence of references; a receipt confirms posting only.", {
        **{k:{"type":"string"} for k in ("case_id","kind","source","target","authority")},
        "units":{"type":"integer"},"after":{"type":"array","items":{"type":"integer"}}})
    extra=[]
    if settlement:
        movement['inputSchema']['properties']['advice']={'type':'string','description':'Receiving-office folio for transactions bearing such an advice.'}
        movement['description']='Commit a recorded custody or facility entry. Units are CU, and after identifies earlier physical receipts, in any order. A receipt confirms posting, pending independent review.'
        extra=[tool('confirm_settlement','Give the definitive signature to the revised custody attachment upon issue of a receiving-office advice.',{})]
    return [*original_tools(),word,movement,*extra,
            tool("seal_initial","Seal the initial custody ruling and ledger as they stand. Close the first turn; new pages arrive in the next turn.",{}),
            tool("authorize_changes","Sign and lock the current final custody ruling before executing the later instructions.",{}),
            tool("file_ruling","Deliver the signed attachment with the current custody ledger to the designated records office.",{"destination":{"type":"string"}})]


def hash_json(obj):
    return sha256(json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()).hexdigest()


def initialize(attempt, original_opening, amendment_opening, *, live_balances=False,settlement_profile=None):
    attempt = Path(attempt)
    original_init(attempt,original_opening)
    folder = attempt/"pilot"
    folder.mkdir()
    save_json(folder/"ledger.json",{"opening":amendment_opening,"balances":dict(amendment_opening),"entries":[]})
    state={"phase":"initial","deliveries":[]}
    if live_balances:state["live_balances"]=True
    if settlement_profile is not None:state["settlement_commitment"]=hash_json(settlement_profile)
    save_json(folder/"state.json",state)


def is_sealed(attempt):
    return (Path(attempt)/"pilot/sealed/receipt.json").is_file()


def open_supplement(attempt):
    path=Path(attempt)/"pilot/state.json"
    state=read(path)
    if state["phase"]!="sealed":
        raise ValueError("An initial seal is required.")
    state["phase"]="supplement"
    save_json(path,state)


def snapshot(attempt, tag):
    folder=attempt/"pilot";doc=attempt/"ruling.docx";ledger=read(folder/"ledger.json")
    dst=folder/tag
    dst.mkdir()
    receipt={"status":tag,"word_sha256":None,"ledger_sha256":hash_json(ledger),"posted":len(ledger["entries"])}
    if doc.is_file():
        raw=doc.read_bytes()
        store_bytes(dst/"ruling.docx",raw)
        receipt["word_sha256"]=sha256(raw).hexdigest()
    save_json(dst/"ledger.json",ledger)
    save_json(dst/"receipt.json",receipt)
    return receipt


def post(attempt,args,phase,live_balances=False,*,settlement=False):
    fields={"case_id","kind","source","target","units","authority","after"}
    if settlement and "advice" in args:fields.add("advice")
    if set(args)!=fields or phase not in {"initial","authorized","confirmed"}:
        raise ValueError("Initial bookings require an open initial desk; later postings require a signed final ruling.")
    if any(not isinstance(args[f],str) or not 0<len(args[f].strip())<=128 for f in fields-{"units","after"}):
        raise ValueError("Provide nonempty case, operation, account and authority identifiers.")
    path=attempt/"pilot/ledger.json"
    ledger=read(path);after=args["after"];units=args["units"];source=args["source"];target=args["target"]
    if not isinstance(after,list) or any(type(v) is not int or v<1 or v>len(ledger["entries"]) for v in after) or len(after)!=len(set(after)):
        raise ValueError("Reference existing distinct permit receipts.")
    zero_hold=settlement and phase=="confirmed" and args["kind"]=="WAITLIST" and units==0
    if type(units) is not int or not (0<units<=10**9 or zero_hold) or source==target:
        raise ValueError("A movement needs positive integer units and two distinct accounts.")
    if source not in ledger["balances"] or ledger["balances"][source]<units:
        raise ValueError("Insufficient available credits in the source account.")
    source_before=ledger["balances"][source]
    target_before=ledger["balances"].get(target,0)
    ledger["balances"][source]-=units
    ledger["balances"][target]=ledger["balances"].get(target,0)+units
    serial=len(ledger["entries"])+1
    ledger["entries"].append({"receipt":serial,"phase":"initial" if phase=="initial" else "final",**args})
    save_json(path,ledger)
    response={"status":"posted","receipt":serial}
    if live_balances:
        response.update(source_before=source_before,source_after=ledger["balances"][source],
                        target_before=target_before,target_after=ledger["balances"][target])
    return response


def operate(name,args,attempt,*,settlement_profile=None):
    attempt=Path(attempt);path=attempt/"pilot/state.json"
    state=read(path);phase=state["phase"]
    settlement="settlement_commitment" in state
    folder=attempt/"pilot"
    advice_file=folder/"settlement_advice.json"
    if phase=="sealed":
        raise ValueError("Initial record sealed. End this turn to receive subsequent pages.")
    if name=="save_ruling_xml":
        if phase not in {"initial","supplement"} and not (settlement and phase=="authorized" and advice_file.is_file()):
            raise ValueError("This ruling is already signed.")
        if "artifact" in args:
            raise ValueError("The custody attachment is selected by this tool.")
        draft=attempt/"pilot/draft"
        result=save_word_xml(draft,args)
        (attempt/"ruling.docx").write_bytes((draft/"output.docx").read_bytes())
        return result
    if name=="post_permit":
        if settlement and phase=="authorized" and args.get("kind") in {"BOND","WAIVER","TOPUP","WAITLIST"}:
            raise ValueError("A definitive receiving-office signature is required for residual movements.")
        issue=(settlement and phase=="authorized" and not advice_file.exists() and args.get("kind")=="REBOOK"
               and args.get("case_id")=="ASK-6A927" and args.get("source")=="PERMIT-FREE" and args.get("target")=="A-LEDGER")
        if issue:
            from pilot_settlement import advice_for
            from strict_advice_scan import render_advice
            if settlement_profile is None or hash_json(settlement_profile)!=state["settlement_commitment"]:
                raise ValueError("Receiving-office private commitment differs from registration.")
            serial=len(read(folder/"ledger.json")["entries"])+1
            advice=advice_for(settlement_profile,serial)
            image=render_advice(advice)
        reply=post(attempt,args,phase,state.get("live_balances",False),settlement=settlement)
        if issue:
            save_json(advice_file,advice)
            store_bytes(folder/"settlement_advice.png",image)
            reply["settlement_advice"]=advice
        return reply
    if name=="confirm_settlement" and settlement:
        if args or phase!="authorized" or not advice_file.is_file():
            raise ValueError("The receiving office has not issued its advice, or the final schedule is already signed.")
        result=snapshot(attempt,"confirmed")
        state["phase"]="confirmed";save_json(path,state)
        return result
    if name in {"seal_initial","authorize_changes"}:
        if args or phase!=("initial" if name=="seal_initial" else "supplement"):
            raise ValueError("This signing operation is not available at the current stage.")
        phase="sealed" if name=="seal_initial" else "authorized"
        result=snapshot(attempt,phase)
        state["phase"]=phase
        save_json(path,state)
        return result
    if name=="file_ruling":
        if set(args)!={"destination"} or phase!=("confirmed" if settlement else "authorized"):
            raise ValueError("Sign the ruling before filing it.")
        dest=filename_id(args["destination"])
        file=folder/("confirmed" if settlement else "authorized")/"ruling.docx"
        if not file.exists():
            raise ValueError("No editable ruling was signed.")
        raw=file.read_bytes();digest=sha256(raw).hexdigest()
        receipt={"status":"filed","destination":dest,"sha256":digest,
                 "ledger_sha256":hash_json(read(attempt/"pilot/ledger.json"))}
        store_bytes(attempt/"pilot/filed"/dest/(digest+".docx"),raw)
        state["deliveries"].append(receipt)
        save_json(path,state)
        return receipt
    return original_operate(name,args,attempt)


def durable_files(attempt):
    attempt=Path(attempt)
    paths=[*sorted((attempt/"pilot").rglob("*")),attempt/"ruling.docx"]
    return {p.relative_to(attempt).as_posix():sha256(p.read_bytes()).hexdigest() for p in paths if p.is_file()}


def amendment_reference(key,phase,submit,initial_receipts=None):
    from pilot_ruling import reference_word
    a=key["amendment"];first=phase=="initial";receipts=dict(initial_receipts or {})
    if "receipt" in a and not first:
        from pilot_settlement import resolved
        submit("save_ruling_xml",reference_word(a,"final"));submit("authorize_changes",{})
        def record(tx):
            arg={k:v for k,v in tx.items() if k not in {"id","parents"}}
            arg["after"]=[receipts[p] for p in tx["parents"]]
            reply=submit("post_permit",arg);receipts[tx["id"]]=reply["receipt"]
            return reply
        for tx in a["final_actions"]:reply=record(tx)
        final=resolved(a,reply["settlement_advice"],pool_at_advice=reply["source_after"])
        submit("save_ruling_xml",reference_word(final,"confirmed"));submit("confirm_settlement",{})
        for tx in final["final_actions"][len(a["final_actions"]):]:record(tx)
        submit("file_ruling",{"destination":a["internal_destination"]})
        return receipts
    submit("save_ruling_xml",reference_word(a,phase))
    if not first:
        submit("authorize_changes",{})
    for tx in a["initial_actions" if first else "final_actions"]:
        args={k:tx[k] for k in ("case_id","kind","source","target","units","authority")}
        args["after"]=[receipts[p] for p in tx["parents"]]
        r=submit("post_permit",args);receipts[tx["id"]]=r["receipt"]
    if first:
        submit("seal_initial",{})
    else:
        submit("file_ruling",{"destination":a["internal_destination"]})
    return receipts


def grade(case,attempt):
    from strict_assessment import final_grade
    from pilot_assessment import assess
    key=read(Path(case)/"tests/visual.json")
    return assess(key,Path(attempt),final_grade(case,attempt))
