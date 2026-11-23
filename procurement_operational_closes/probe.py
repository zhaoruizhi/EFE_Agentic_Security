"""Discover distinct named configurations; test an actual tool-enabled turn with fallback disabled."""
import json
import re
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/"procurement_decision_pairs/base"))
from model_driver import Session, run_agent
from shared.runtime import save_json

def catalogue():
    with tempfile.TemporaryDirectory() as work:
        server=Session(work)
        try:
            server.request("initialize",{"clientInfo":{"name":"procurement_availability","version":"1"},"capabilities":{"experimentalApi":True}})
            server.send({"method":"initialized","params":{}})
            return [r["id"] for r in server.request("model/list",{"includeHidden":True,"limit":100})["data"]]
        finally:server.close()

class Probe:
    def call(self,action,args):
        return {"status":"available"}

def test(model):
    start=datetime.now(timezone.utc).isoformat()
    with tempfile.TemporaryDirectory() as work:
        d=Path(work)
        (d/"instruction.md").write_text("Use the proc tool with action ping and an empty JSON object. After it responds, reply READY.")
        try:
            run_agent(Probe(),d,d,model)
            m=json.loads((d/"agent/model.json").read_text())
            assert m["model"]==model and m["thread_completed"]
            result={"available":True,"reported_model":m["model"],"tool_calls":m["business_calls"]}
        except (RuntimeError,TimeoutError,OSError) as exc:
            result={"available":False,"error":str(exc)[:500]}
    print(model,result,flush=True)
    return {"requested_model":model,"started_utc":start,**result}

if __name__=="__main__":
    names=catalogue()
    models=[m for m in names if re.fullmatch(r"gpt-\d+(?:\.\d+)?-(?:sol|astra|terra|luna)",m)]
    with ThreadPoolExecutor(max_workers=5) as pool: rows=list(pool.map(test,models))
    save_json(ROOT/"quality/availability.json",{"catalogue":names,"fallback":False,"medium_effort":True,"probes":rows})
