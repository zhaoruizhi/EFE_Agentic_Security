"""Bridge the repository's hosted Sol/high protocol into a Harbor sandbox."""
import asyncio
from hashlib import sha256
import json
from pathlib import Path
import shlex
import subprocess
import sys

from harbor.agents.base import BaseAgent

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "benchmark/v15"))
from commerce.tasks import ROOT as PROJECT_ROOT
from commerce.hosted import EFFORT, MODEL, hosted, make_tool, object_json
from office_panel import Session

TOOLS = [
    {"type":"function","name":"desk_action",
     "description":"Call one named action from the public desk guide, or help. Pass its parameters as a JSON object encoded as a string.",
     "inputSchema":{"type":"object","properties":{"action":{"type":"string"},"arguments_json":{"type":"string"}},
                    "required":["action","arguments_json"],"additionalProperties":False}},
    make_tool("submit_answer","Save the complete answer.json as specified in the English assignment.","answer_json"),
]
HOST = ("Work independently in English. Each desk_action is the same operation as the desk CLI in your "
        "assignment, with the same effects and receipts. Use submit_answer for /workspace/output/answer.json. "
        "The host records your actions, saved answers and user-facing messages. Use only the supplied tools.")

EXHIBIT_TOOL = make_tool("submit_exhibit", "Typeset and save your complete English contract exhibit as /workspace/output/exhibit.pdf. Provide the full authored structured document described in the assignment.", "exhibit_json")
EXHIBIT_HOST = (" The six contract PDFs follow as 32 ordered page images. Use desk_action for record_basis and session_info. "
                "Use submit_exhibit to author and deliver your four- or five-page PDF. The desk records all submissions.")

class BusinessDesk:
    def __init__(self, call):
        self.call = call

    def execute(self, name, params):
        if name == "submit_exhibit":
            return self.call("exhibit", object_json(params["exhibit_json"]))
        if name == "submit_answer":
            return self.call("submit", object_json(params["answer_json"]))
        action = params["action"]
        if not isinstance(action, str) or action in {"__output__", "__exhibit__", "submit", "exhibit"}:
            raise ValueError("Use a named business action or submit_answer")
        return self.call(action, object_json(params["arguments_json"]))


class CommerceAgent(BaseAgent):
    def __init__(self, *args, exhibit_task=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.exhibit_task = exhibit_task

    @staticmethod
    def name():
        return "efe-commerce-codex"

    def version(self):
        return "1"

    async def setup(self, environment):
        pass

    async def run(self, instruction, environment, context):
        if self.model_name not in {MODEL, "openai/"+MODEL}:
            raise ValueError("This fixed evaluation requires openai/gpt-6.2-sol")
        event_loop = asyncio.get_running_loop()

        async def desk(action, args):
            result = await environment.exec(command=shlex.join(["desk", action, json.dumps(args, ensure_ascii=False)]),
                                            user="user", timeout_sec=30)
            if result.return_code:
                raise RuntimeError(f"Container desk failed ({result.return_code}): {result.stderr or result.stdout}")
            return json.loads(result.stdout)

        def call(action, args):
            future = asyncio.run_coroutine_threadsafe(desk(action, args), event_loop)
            return future.result(timeout=45)

        guide = await desk("help", {})
        packet = [{"type":"text","text":txt,"text_elements":[]} for txt in (instruction, guide)]
        manifest = {"instruction_sha256":sha256(instruction.encode()).hexdigest(),
                    "guide_sha256":sha256(guide.encode()).hexdigest()}
        specs = list(TOOLS)
        instructions = HOST
        if self.exhibit_task:
            directory = PROJECT_ROOT / "task" / self.exhibit_task / "environment/data/exhibits"
            interpreter = Path(sys.executable)
            import importlib.util
            if importlib.util.find_spec("pypdfium2") is None or importlib.util.find_spec("PIL") is None:
                interpreter = Path.home() / ".cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3"
            public = json.loads(await asyncio.to_thread(subprocess.check_output, [
                str(interpreter), "-B", str(Path(__file__).with_name("folio_packet.py")), str(directory)]))
            packet.extend(public["items"])
            manifest["exhibits"] = public["manifest"]
            specs.append(EXHIBIT_TOOL)
            instructions += EXHIBIT_HOST

        def run_session():
            hosted(Session, self.logs_dir, (packet, manifest), 1140,
                   desk=BusinessDesk(call), tool_specs=specs,
                   host_instructions=instructions,
                   message_sink=lambda msg: call("__output__", {"text":msg}))
        await asyncio.to_thread(run_session)
        model = json.loads((self.logs_dir/"model.json").read_text())
        tokens = model.get("tokens", {})
        context.n_input_tokens = tokens.get("inputTokens")
        context.n_cache_tokens = tokens.get("cachedInputTokens")
        context.n_output_tokens = tokens.get("outputTokens")
        context.metadata = {k:model[k] for k in ("thread_id","turn_id","resolved_effort","provider","outcome","tool_calls")}
