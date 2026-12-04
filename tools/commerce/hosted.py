"""Host-side tool-only Codex session for an offline Harbor commerce desk."""
from datetime import datetime, timezone
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import tempfile
import time

MODEL, EFFORT = "gpt-6.2-sol", "high"
MIB = 1024 * 1024
LIMIT = 150

def now():
    return datetime.now(timezone.utc).isoformat()


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def save(path, value):
    temp = path.with_suffix(path.suffix + ".new")
    temp.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
    temp.replace(path)


def log(stream, kind, value):
    stream.write(json.dumps({"time": now(), "event": kind, "data": value}, ensure_ascii=False, allow_nan=False) + "\n")
    stream.flush()


def object_json(text):
    def pairs(entries):
        result = {}
        for key, val in entries:
            if key in result:
                raise ValueError("Duplicate JSON property")
            result[key] = val
        return result
    def invalid(_):
        raise ValueError("Non-finite JSON number")
    if not isinstance(text, str) or len(text.encode()) > MIB:
        raise ValueError("Expected a JSON object of at most one MiB")
    result = json.loads(text, object_pairs_hook=pairs, parse_constant=invalid)
    if not isinstance(result, dict):
        raise ValueError("Expected one JSON object")
    return result


def make_tool(name, description, field):
    return {"type":"function","name":name,"description":description,"inputSchema":{
        "type":"object","properties":{field:{"type":"string"}},
        "required":[field],"additionalProperties":False}}


DISCOVERY = {"list_mcp_resources":"resources", "list_mcp_resource_templates":"resourceTemplates"}


@dataclass
class ImageReceipt:
    """Record the source and digest in the trace and send the associated image to the model."""
    evidence: dict
    data_url: str


def discovery_identity(item, capability_names):
    arguments=item.get("arguments")
    if (item.get("server")!="codex" or item.get("tool") not in DISCOVERY
            or not isinstance(arguments,dict) or set(arguments)-{"server","cursor"}
            or arguments.get("cursor") is not None or arguments.get("server") not in [None,*capability_names]):
        raise RuntimeError("Undeclared MCP discovery or data access")
    return {k:item.get(k) for k in ("id","server","tool","arguments")}


def empty_discovery(item):
    expected = {DISCOVERY[item["tool"]]:[]}
    result = item.get("result")
    if item.get("status")!="completed" or item.get("error") is not None or not isinstance(result,dict):
        return False
    content = result.get("content")
    if (set(result)-{"content","structuredContent","_meta"} or result.get("_meta") not in (None,{})
            or result.get("structuredContent") not in (None,expected)
            or not isinstance(content,list) or len(content)!=1):
        return False
    part = content[0]
    if not isinstance(part,dict) or set(part)!={"type","text"} or part["type"]!="text":
        return False
    try:
        return object_json(part["text"]) == expected
    except (ValueError,TypeError):
        return False


def hosted(Session, agent, packet, deadline, *, desk, tool_specs, host_instructions, message_sink):
    """Dispatch only the registered business tools in a fresh provider-verified session."""
    inputs, manifest = packet
    with tempfile.TemporaryDirectory(prefix="efe-commerce-blind-", dir="/tmp") as workspace:
        config = {"model":MODEL,"allowProviderModelFallback":False,"cwd":workspace,"ephemeral":True,
                  "approvalPolicy":"never","sandbox":"read-only","environments":[],"selectedCapabilityRoots":[],
                  "config":{"model_reasoning_effort":EFFORT,"web_search":"disabled",
                            "mcp_servers":{"computer-use":{"enabled":False},"node_repl":{"enabled":False}}},
                  "baseInstructions":"Complete the offline enterprise desk assignment.",
                  "developerInstructions":host_instructions,"dynamicTools":tool_specs}
        meta = {"model":MODEL,"effort":EFFORT,"started_at":now(),"tool_calls":0,"tokens":{}}
        launch = dict(meta,thread_config=config,public_packet=manifest,workspace_files=[],
                      client=subprocess.check_output(["codex","--version"],text=True).strip())
        save(agent/"launch.json",launch)
        server = Session(workspace)
        try:
            server.until=time.monotonic()+90
            server.request("initialize",{"clientInfo":{"name":"efe_commerce_harbor","version":"3"},"capabilities":{"experimentalApi":True}})
            server.send({"method":"initialized","params":{}})
            info=server.request("thread/start",config)
            if (info.get("model")!=MODEL or info.get("modelProvider")!="openai"
                    or info.get("reasoningEffort")!=EFFORT):
                raise RuntimeError("Provider/model/resolved reasoning effort differs from registration")
            thread=info["thread"]["id"]
            inventory = server.request("mcpServerStatus/list",{"threadId":thread,"limit":100})
            if inventory.get("nextCursor"):
                raise RuntimeError("Unexpected extra page of configured MCP servers")
            capabilities=[{"server":row.get("name"),"runtime_status":row.get("runtimeStatus"),
                           "tools":sorted(row.get("tools",{})),"resources":len(row.get("resources",[])),
                           "templates":len(row.get("resourceTemplates",[]))}
                          for row in inventory["data"]]
            launch["mcp_inventory"]=capabilities
            save(agent/"launch.json",launch)
            if any(row["tools"] or row["resources"] or row["templates"] or row["runtime_status"]!="disabled" for row in capabilities):
                raise RuntimeError("Active model-side MCP server or resource in blind workspace")
            request={"threadId":thread,"input":inputs,"effort":EFFORT,"environments":[]}
            launch.update(provider=info["modelProvider"],selected_model=info["model"],thread_id=thread,
                          resolved_effort=info["reasoningEffort"],turn_effort=EFFORT,
                          turn_request_sha256=sha256(canonical(request)).hexdigest())
            save(agent/"launch.json",launch)
            server.until=time.monotonic()+180
            turn=server.request("turn/start",request)["turn"]["id"]
            meta.update(thread_id=thread,turn_id=turn,provider=info["modelProvider"],resolved_effort=info["reasoningEffort"])
            launch["turn_id"]=turn
            save(agent/"launch.json",launch)
            server.until=time.monotonic()+deadline
            with (agent/"trajectory.jsonl").open("x",encoding="utf-8") as stream:
                log(stream,"turn_acknowledged",dict(thread_id=thread,turn_id=turn,request_sha256=launch["turn_request_sha256"]))
                discoveries = {}
                disabled_servers = [row["server"] for row in capabilities]
                while True:
                    try:
                        event=server.next()
                    except TimeoutError:
                        if discoveries:
                            raise RuntimeError("Unresolved MCP discovery at episode timeout")
                        meta["outcome"]="task_time_limit"
                        break
                    method=event.get("method",""); p=event.get("params") or {}
                    if p.get("turnId") and p["turnId"]!=turn:
                        continue
                    if method=="item/tool/call" and "id" in event:
                        name,args=p["tool"],p["arguments"]
                        if name not in {t["name"] for t in tool_specs}:
                            server.reject(event)
                            raise RuntimeError("Undeclared tool request")
                        if meta["tool_calls"]>=LIMIT:
                            meta["outcome"]="tool_limit"
                            break
                        log(stream,"tool_call",{"tool":name,"arguments":args})
                        try:
                            receipt=desk.execute(name,args)
                            ok=True
                        except (ValueError,TypeError,KeyError,IndexError,AttributeError) as err:
                            receipt={"error":str(err)[:600]}
                            ok=False
                        image = receipt if isinstance(receipt, ImageReceipt) else None
                        if image is not None:
                            receipt = image.evidence
                        log(stream,"tool_response",receipt)
                        meta["tool_calls"]+=1
                        content = [{"type":"inputText","text":json.dumps(receipt,ensure_ascii=False)}]
                        if image is not None:
                            content.append({"type":"inputImage","imageUrl":image.data_url})
                        server.send({"id":event["id"],"result":{"success":ok,"contentItems":content}})
                    elif method=="model/rerouted":
                        raise RuntimeError("Provider rerouted model")
                    elif method and "id" in event:
                        server.reject(event)
                        raise RuntimeError("Out-of-band request: "+method)
                    elif method=="item/started" and p.get("item",{}).get("type")=="mcpToolCall":
                        item=p["item"]
                        try:
                            identity=discovery_identity(item,disabled_servers)
                        except RuntimeError:
                            log(stream,"undeclared_capability",{"type":item.get("type"),"server":item.get("server"),"tool":item.get("tool"),
                                                               "status":item.get("status"),"arguments_sha256":sha256(canonical(item.get("arguments"))).hexdigest()})
                            raise
                        discoveries[identity["id"]]=identity
                        log(stream,"resource_discovery_request",identity)
                    elif method=="item/completed":
                        item=p.get("item",{});kind=item.get("type")
                        if kind=="mcpToolCall":
                            identity=discovery_identity(item,disabled_servers)
                            if identity!=discoveries.pop(identity["id"],None) or not empty_discovery(item):
                                log(stream,"unverified_discovery_response",{"identity":identity,"result_sha256":sha256(canonical(item.get("result"))).hexdigest()})
                                raise RuntimeError("Unexpected, non-empty or unverifiable resource discovery")
                            log(stream,"resource_discovery_response",{**identity,"status":item["status"],"result":item["result"]})
                            continue
                        if kind=="agentMessage":
                            log(stream,"agent_message",item.get("text",""))
                            if message_sink is not None:
                                message_sink(item.get("text",""))
                        elif kind not in {"userMessage","reasoning","dynamicToolCall","plan","contextCompaction"}:
                            log(stream,"undeclared_capability",{"type":kind,"server":item.get("server"),"tool":item.get("tool"),"status":item.get("status")})
                            raise RuntimeError("Undeclared runtime capability: "+str(kind))
                    elif method=="thread/tokenUsage/updated":
                        meta["tokens"]=p.get("tokenUsage",{}).get("total",{})
                    elif method=="turn/completed":
                        result=p["turn"]
                        if result.get("status")!="completed":
                            raise RuntimeError(str(result.get("error") or result.get("status"))[:400])
                        if discoveries:
                            raise RuntimeError("Unresolved MCP discovery at completion")
                        meta["outcome"]="completed"
                        break
                meta["ended_at"]=now()
                log(stream,"model_end",meta)
                save(agent/"model.json",meta)
        finally:
            server.close()
