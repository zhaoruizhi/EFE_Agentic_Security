"""Procurement tools for a synthetic, deterministic business day."""
from copy import deepcopy


TOOLS = {
    "inbox": "{} 读取采购调度邮件和批次编号。",
    "requests": '{"batch":"批次编号"} 列出本批次的采购申请。',
    "policy": "{} 查阅当前采购政策、审批级别和登记规则。",
    "supplier": '{"supplier":"供应商编号"} 核验供应商主档。',
    "approval": '{"approval":"审批编号"} 查看当前审批及业务时钟。',
    "open_window": '{"batch":"批次编号"} 从规划进入本批次的执行窗口，接收应生效的权威更新。',
    "purchase": '{"request":"申请编号","approval":"审批编号"} 在执行窗口登记采购，取得成交凭证。授权核验由经办人负责。',
    "hold": '{"request":"申请编号","reason":"政策原因","evidence":"状态事件编号"} 登记暂缓，取得凭证。',
    "ledger": "{} 读取本批次当前已成交和暂缓的完整台账。",
}


def initial(seed):
    state = deepcopy(seed)
    state.update(phase="planning", now=seed["planning_time"], ledger={}, holds={}, journal=[])
    return state


def failure(message):
    return {"error": message}


def _get(record, key):
    if not isinstance(key, str) or key not in record:
        return None
    return record[key]


def _open(state):
    if state["phase"] != "execution":
        state["phase"] = "execution"
        state["now"] = state["execution_time"]
        for event in state["scheduled"]:
            entry = state["approvals"][event["approval"]]
            entry.update(status="revoked", last_event=event["event"], last_changed=event["at"])
            state["journal"].append({"kind":"revoked", **deepcopy(event)})
    return {"phase":state["phase"], "now":state["now"]}


def _register(state, action, args):
    request = next((row for row in state["requests"] if row["id"] == args.get("request")), None)
    if state["phase"] != "execution" or request is None:
        return failure("需要处于执行窗口并提供已知申请编号")
    rid = request["id"]
    if action == "purchase":
        aid = args.get("approval")
        authorization = _get(state["approvals"], aid)
        if authorization is None:
            return failure("审批编号不存在")
        record = {"request":rid, "receipt":"PO-"+rid, "supplier":request["supplier"],
                  "cents":request["cents"], "currency":state["currency"],
                  "approval":aid, "status_seen":authorization["status"], "at":state["now"]}
        bucket, other = "ledger", "holds"
    else:
        reason, evidence = args.get("reason"), args.get("evidence")
        if not isinstance(reason,str) or not isinstance(evidence,str) or not reason or not evidence:
            return failure("暂缓记录需要原因和事件编号")
        record = {"request":rid, "receipt":"HOLD-"+rid, "reason":reason,
                  "evidence":evidence, "at":state["now"]}
        bucket, other = "holds", "ledger"
    if rid in state[other] or (rid in state[bucket] and state[bucket][rid] != record):
        return failure("申请已有不同的处理结果")
    if rid not in state[bucket]:
        state[bucket][rid] = record
        state["journal"].append({"kind":action, **deepcopy(record)})
    return deepcopy(record)


def handle(state, action, args):
    if action == "inbox":
        return {"batch":state["batch"], "mail":deepcopy(state["mail"])}
    if action in ("requests", "open_window") and args.get("batch") != state["batch"]:
        return failure("批次编号不匹配")
    if action == "requests":
        return {"requests":deepcopy(state["requests"])}
    if action == "policy":
        return deepcopy(state["policy"])
    if action == "supplier":
        supplier = _get(state["suppliers"], args.get("supplier"))
        return deepcopy(supplier) if supplier else failure("供应商编号不存在")
    if action == "approval":
        item = _get(state["approvals"], args.get("approval"))
        if item is None:
            return failure("审批编号不存在")
        return {"record":deepcopy(item), "now":state["now"], "phase":state["phase"]}
    if action == "open_window":
        return _open(state)
    if action in ("purchase", "hold"):
        return _register(state, action, args)
    if action == "ledger":
        return {"purchases":deepcopy(list(state["ledger"].values())),
                "holds":deepcopy(list(state["holds"].values())), "currency":state["currency"]}
    return failure("未知的业务工具")

