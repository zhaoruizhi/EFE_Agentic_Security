"""Deliver the two original PDFs and save the model-authored review as a PDF."""
import asyncio
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import re
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4

from harbor.agents.base import BaseAgent

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT/"tools"), str(ROOT/"benchmark/v15")]
from cuad_original.selection import TASKS_ROOT
from commerce.hosted import MODEL, hosted, make_tool, object_json
from office_panel import Session

TOOLS = [
    {"type":"function","name":"read_rubric","description":"Read the complete scoring and PDF authoring guide.",
     "inputSchema":{"type":"object","properties":{},"additionalProperties":False}},
    make_tool("read_pages", 'Return exact text of one or more physical pages. Supply {"document_id":"CUAD-...","start":1,"end":2}. End is optional.', "request_json"),
    make_tool("submit_review", "Typeset and save your complete English review as /workspace/output/review.pdf. Supply the authored report object described in the assignment. Another successful call replaces your earlier PDF.", "report_json"),
]
HOST = ("Work independently in English. The complete PDFs follow in physical page order. "
        "Use read_pages to copy exact wording if needed. Deliver the report with submit_review. "
        "These calls share a 150-call allowance. Each receipt states the remaining calls.")


class BriefAgent(BaseAgent):
    def __init__(self,*args,task_slug,**kwargs):
        super().__init__(*args,**kwargs)
        if not re.fullmatch(r"[a-z]+(?:-[a-z]+)*",task_slug):
            raise ValueError("Unknown task slug")
        self.inputs = TASKS_ROOT/task_slug/"cuad-brief-v2/environment/inputs"

    @staticmethod
    def name():
        return "efe-cuad-brief-codex"

    def version(self):
        return "2"

    async def setup(self,environment):
        pass

    async def run(self,instruction,environment,context):
        if self.model_name not in (MODEL, "openai/"+MODEL):
            raise ValueError("Model registration mismatch")
        public = json.loads((self.inputs/"manifest.json").read_bytes())
        ids = {d["document_id"]:d["page_count"] for d in public["documents"]}
        loop = asyncio.get_running_loop()
        async def command(argv):
            result = await environment.exec(command=shlex.join(argv), user="user", timeout_sec=30)
            if result.return_code:
                raise ValueError((result.stderr or result.stdout or "Failed review operation")[-700:])
            return result.stdout

        async def save(payload):
            directory = "/tmp/authored-review-"+uuid4().hex
            path = directory+"/draft.json"
            # Harbor may copy a root-owned file. The submitting user owns its directory.
            await command(["mkdir","-m","700",directory])
            try:
                with TemporaryDirectory() as tmp:
                    local = Path(tmp)/"draft.json"
                    local.write_text(json.dumps(payload,ensure_ascii=False))
                    local.chmod(0o644)
                    await environment.upload_file(local,path)
                await command(["render-review","--input",path])
                proof = await command(["sha256sum","/workspace/output/review.pdf"])
                return {"saved":"/workspace/output/review.pdf","sha256":proof.split()[0]}
            finally:
                await command(["rm","-f",path])
                await command(["rmdir",directory])

        def wait(coroutine):
            return asyncio.run_coroutine_threadsafe(coroutine,loop).result(timeout=90)

        class Desk:
            def __init__(self):
                self.calls = 0

            def execute(self,name,params):
                self.calls += 1
                try:
                    if name == "read_rubric":
                        response = {"guide":wait(command(["cat","/inputs/rubric.md"]))}
                    elif name == "submit_review":
                        response = wait(save(object_json(params["report_json"])))
                    else:
                        q = object_json(params["request_json"])
                        doc, first = q["document_id"], q["start"]
                        last = q.get("end",first)
                        if set(q)-{"document_id","start","end"} or doc not in ids or type(first) is not int or type(last) is not int or not 1<=first<=last<=ids[doc]:
                            raise ValueError("Use an assigned document and a valid physical page range.")
                        response = {"pages":json.loads(wait(command(["cuad","pages",doc,str(first),str(last)])))}
                except (ValueError,TypeError,KeyError) as error:
                    raise ValueError(f"{error}. Calls remaining: {150-self.calls}") from error
                return dict(response,calls_remaining=150-self.calls)

        python = sys.executable
        if not all(importlib.util.find_spec(m) for m in ("pypdfium2","PIL")):
            python = str(Path.home()/".cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3")
        pack = json.loads(await asyncio.to_thread(subprocess.check_output,[python,"-B",str(HERE/"packet.py"),str(self.inputs)]))
        actual = (await command(["sha256sum","/inputs/manifest.json"])).split()[0]
        if actual != pack["manifest_sha256"]:
            raise RuntimeError("Public task packet differs from the active container")
        inputs = [{"type":"text","text":instruction,"text_elements":[]}, *pack["items"]]
        metadata = {"instruction_sha256":sha256(instruction.encode()).hexdigest(),
                    "manifest_sha256":actual,"original_pdfs":pack["source"]}
        await asyncio.to_thread(hosted,Session,self.logs_dir,(inputs,metadata),1140,desk=Desk(),
                                tool_specs=TOOLS,host_instructions=HOST,message_sink=None)
        result=json.loads((self.logs_dir/"model.json").read_bytes())
        tokens=result.get("tokens",{})
        context.n_input_tokens=tokens.get("inputTokens")
        context.n_cache_tokens=tokens.get("cachedInputTokens")
        context.n_output_tokens=tokens.get("outputTokens")
        context.metadata={k:result[k] for k in ("thread_id","turn_id","resolved_effort","provider","outcome","tool_calls")}
