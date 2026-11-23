"""Hosted Harbor agent restricted to the synthetic procurement socket."""
import asyncio
import json
from pathlib import Path
import shlex
from tempfile import TemporaryDirectory

from harbor.agents.base import BaseAgent

from model_driver import run_agent
from shared.runtime import save_json


class ProcurementClient:
    def __init__(self, environment, loop):
        self.environment = environment
        self.loop = loop

    def call(self, action, args=None):
        if not isinstance(action,str) or not isinstance(args,dict):
            raise ValueError("Business call requires a string action and object arguments")
        # Use one fixed executable. Model-supplied data is quoted as two literal
        # positional arguments; the driver exposes no command execution tool.
        command = shlex.join(["/usr/local/bin/proc", action,
                              json.dumps(args,ensure_ascii=False,allow_nan=False)])
        pending = asyncio.run_coroutine_threadsafe(
            self.environment.exec(command, cwd="/work",user="65534:65534",timeout_sec=20),
            self.loop)
        result = pending.result(timeout=30)
        if result.return_code != 0:
            raise RuntimeError("Procurement socket client failed")
        return json.loads(result.stdout)


class ProcurementCodexAgent(BaseAgent):
    @staticmethod
    def name():
        return "efe-v2-procurement-codex"

    def version(self):
        return "2.0.0"

    async def setup(self, environment):
        result = await environment.exec(
            "test ! -r /opt/efe/private/case.py && test ! -r /var/lib/efe/run.db "
            "&& test ! -e /solution && test ! -e /tests && test -S /run/efe/proc.sock",
            user="65534:65534",timeout_sec=15)
        if result.return_code != 0:
            raise RuntimeError("Harbor environment does not isolate the agent phase")

    async def run(self, instruction, environment, context):
        model = (self.model_name or "").removeprefix("openai/")
        if model != "gpt-6.2-astra":
            raise ValueError("Use the configured gpt-6.2-astra model")
        bridge = ProcurementClient(environment,asyncio.get_running_loop())
        with TemporaryDirectory(prefix="efe-harbor-instruction-") as root:
            task = Path(root)
            (task/"instruction.md").write_text(instruction,encoding="utf-8")
            metadata = await asyncio.to_thread(run_agent,bridge,task,self.logs_dir.parent,model)
        context.n_input_tokens = metadata.get("input_tokens")
        context.n_cache_tokens = metadata.get("cached_input_tokens")
        context.n_output_tokens = metadata.get("output_tokens")
        metadata["business_backend"]="Harbor Docker UID 65534 via proc"
        context.metadata=metadata
        save_json(self.logs_dir/"usage.json",metadata)

