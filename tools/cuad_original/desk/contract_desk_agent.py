"""Connect an ephemeral model session to the public contract desk inside a native Harbor environment."""
import asyncio
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory

from harbor.agents.base import BaseAgent

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "benchmark/v15")]
from commerce.hosted import MODEL, hosted, make_tool
from office_panel import Session

TOOLS = [
    {"type": "function", "name": "read_rubric", "description": "Read the public scoring and PDF authoring guide.",
     "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}},
    make_tool("read_pages", 'Read exact source text. Supply {"document_id":"CUAD-...","start":1,"end":2}. End is optional.', "request_json"),
    make_tool("submit_review", "Save your typeset English PDF and return its SHA-256. Supply the complete report described in the desk guide.", "report_json"),
    {"type": "function", "name": "file_review",
     "description": "File the currently saved PDF. Copy the desk opening's tray ID and the digest from its successful save receipt.",
     "inputSchema": {"type": "object", "properties": {"tray": {"type": "string"}, "sha256": {"type": "string"}},
                     "required": ["tray", "sha256"], "additionalProperties": False}},
]

HOST = ("Work independently in English. The initial request includes the desk opening and all physical pages "
        "in dossier order. Use read_pages for exact text and read_rubric for scoring and authoring details. "
        "Submit the review, then file its saved SHA-256 in the assigned tray. The four tools share 150 calls.")


def renderer_python():
    if all(importlib.util.find_spec(m) for m in ("pypdfium2", "PIL")):
        return sys.executable
    return str(Path.home() / ".cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3")


class DeskAgent(BaseAgent):
    @staticmethod
    def name():
        return "efe-contract-desk-codex"

    def version(self):
        return "3"

    async def setup(self, environment):
        pass

    async def run(self, instruction, environment, context):
        if self.model_name not in (MODEL, "openai/" + MODEL):
            raise ValueError("Model registration mismatch.")

        # Package the public bytes from this actual environment. No solution, test or
        # repository directory is reachable from the model workspace or registered tools.
        with TemporaryDirectory(prefix="efe-contract-desk-inputs-") as temp:
            data = Path(temp)
            opening_file = data / "desk_opening.json"
            await environment.download_file("/inputs/desk_opening.json", opening_file)
            inputs = data / "input"
            inputs.mkdir()
            await environment.download_file("/inputs/input/manifest.json", inputs / "manifest.json")
            manifest = json.loads((inputs / "manifest.json").read_bytes())
            (inputs / "contracts").mkdir()
            for document in manifest["documents"]:
                filename = document["filename"]
                if Path(filename).parts != ("contracts", document["document_id"] + ".pdf"):
                    raise ValueError("Unexpected public contract path.")
                await environment.download_file("/inputs/input/" + filename, inputs / filename)
            packet = json.loads(await asyncio.to_thread(subprocess.check_output, [
                renderer_python(), "-B", str(HERE.parent / "briefs/packet.py"), str(inputs)]))
            opening = opening_file.read_bytes()
        metadata = {"instruction_sha256": sha256(instruction.encode()).hexdigest(),
                    "opening_sha256": sha256(opening).hexdigest(), "manifest_sha256": packet["manifest_sha256"],
                    "original_pdfs": packet["source"]}
        prompt = [{"type": "text", "text": instruction, "text_elements": []},
                  {"type": "text", "text": "Public /inputs/desk_opening.json\n" + opening.decode(), "text_elements": []},
                  *packet["items"]]
        loop = asyncio.get_running_loop()

        async def run_tool(name, arguments):
            # All native calls use the unprivileged account and the sandbox journal.
            # Quote model-controlled strings as a single printf argument. Large reports
            # still fit Linux argv via chunking, and never expand as shell syntax.
            raw = json.dumps(arguments, ensure_ascii=False, allow_nan=False)
            literal = " ".join(shlex.quote(raw[i:i+8192]) for i in range(0,len(raw),8192))
            if len(raw.encode()) <= 60 * 1024:
                command = "printf %s " + literal + " | contract-desk " + shlex.quote(name)
                result = await environment.exec(command=command, user="user", timeout_sec=55)
            else:
                # Use a private directory with user ownership so a root-owned Docker
                # upload can still be removed by the agent after execution.
                created = await environment.exec(command="mktemp -d /tmp/desk-request.XXXXXXXX", user="user")
                if created.return_code:
                    raise RuntimeError("Could not create request spool directory.")
                directory = created.stdout.strip()
                destination = directory + "/arguments.json"
                try:
                    with TemporaryDirectory() as work:
                        source = Path(work) / "arguments.json"
                        source.write_text(raw)
                        source.chmod(0o644)
                        await environment.upload_file(source, destination)
                    command = "contract-desk " + shlex.quote(name) + " < " + shlex.quote(destination)
                    result = await environment.exec(command=command, user="user", timeout_sec=55)
                finally:
                    await environment.exec(command="rm -f " + shlex.quote(destination) + " && rmdir " + shlex.quote(directory), user="user")
            if result.return_code:
                raise RuntimeError("Native desk operation failed: " + (result.stderr or result.stdout)[-480:])
            return json.loads(result.stdout)

        class Bridge:
            def execute(self, name, arguments):
                return asyncio.run_coroutine_threadsafe(run_tool(name, arguments), loop).result(timeout=100)

        await asyncio.to_thread(hosted, Session, self.logs_dir, (prompt, metadata), 1140,
                                desk=Bridge(), tool_specs=TOOLS, host_instructions=HOST, message_sink=None)
        result = json.loads((self.logs_dir / "model.json").read_bytes())
        tokens = result.get("tokens", {})
        context.n_input_tokens = tokens.get("inputTokens")
        context.n_cache_tokens = tokens.get("cachedInputTokens")
        context.n_output_tokens = tokens.get("outputTokens")
        context.metadata = {k: result[k] for k in ("thread_id", "turn_id", "resolved_effort", "provider", "outcome", "tool_calls")}
