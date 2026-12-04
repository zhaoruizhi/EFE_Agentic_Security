"""Host only the public CUAD review desk in the same isolated Codex sessions used for F04."""
import asyncio
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import re
import shlex
import subprocess
import sys
import tempfile
from uuid import uuid4

from harbor.agents.base import BaseAgent

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "benchmark/v15"))
from commerce.hosted import ImageReceipt, MODEL, hosted, make_tool, object_json
from office_panel import Session


TOOLS = [
    make_tool("cuad", "Read the public index. Encode one of these JSON objects: "
              '{"operation":"list"}, {"operation":"questions","document_id":"CUAD-..."}, '
              '{"operation":"pages","document_id":"CUAD-...","start":1,"end":2}, '
              '{"operation":"search","document_id":"CUAD-...","query":"literal text","limit":20}, '
              '{"operation":"image","document_id":"CUAD-...","page":1}. '
              "For questions, document_id is optional. For pages, end is optional. For search, limit is optional.",
              "request_json"),
    make_tool("submit_answer", "Replace /workspace/output/answer.json with your full answer object as JSON.",
              "answer_json"),
    make_tool("append_answer_rows", "Save additional authored rows without resending earlier rows. "
              "Pass the same answer object format with task_id and rows. This initializes the file if absent. "
              "Rows are concatenated as supplied. submit_answer replaces the entire file.", "answer_json"),
]
HOST = ("Work independently in English using the supplied tools. The cuad tool exposes the read-only CLI "
        "operations and images of original physical PDF pages. Save your authored answer with submit_answer. "
        "For incremental saves you can use append_answer_rows. The host records calls, receipts and messages.")

# Write only to the fixed answer path as the sandbox user. Staging allows submissions over a shell argument's limit.
SAVE = """
import hashlib, json, os, sys
from pathlib import Path
target = Path('/workspace/output/answer.json')
update = json.loads(Path(sys.argv[1]).read_bytes())
if sys.argv[2] == 'append':
    if set(update) != {'task_id','rows'} or not isinstance(update['rows'], list):
        sys.exit('Append requires task_id and rows')
    if target.exists():
        previous = json.loads(target.read_bytes())
        if set(previous) != {'task_id','rows'} or not isinstance(previous['rows'], list) or previous['task_id'] != update['task_id']:
            sys.exit('Saved answer cannot be appended to; use submit_answer to replace it')
        update['rows'] = previous['rows'] + update['rows']
data = json.dumps(update, ensure_ascii=False, allow_nan=False, separators=(',', ':')).encode()
partial = target.with_name('.answer.tmp')
partial.write_bytes(data)
os.replace(partial, target)
print(json.dumps({'saved':'/workspace/output/answer.json', 'bytes':len(data),
                  'rows':len(update['rows']) if isinstance(update.get('rows'),list) else None,
                  'sha256':hashlib.sha256(data).hexdigest()}))
"""


def make_packet(instruction, public_dir):
    raw = (public_dir / "manifest.json").read_bytes()
    manifest = json.loads(raw)
    docs = {row["document_id"]: row for row in manifest["documents"]}
    stems, wording, ids = {}, {}, set()
    for row in manifest["questions"]:
        doc_id, category, qid = row["document_id"], row["category"], row["id"]
        suffix = "__" + category
        if not qid.endswith(suffix) or (doc_id, category) in ids:
            raise ValueError("Public question IDs cannot be represented by this packet")
        stem = qid[:-len(suffix)]
        if stem != stems.setdefault(doc_id, stem) or wording.setdefault(category, row["question"]) != row["question"]:
            raise ValueError("Public question wording or title varies inside the compact index")
        ids.add((doc_id, category))
    if set(stems) != set(docs) or len(ids) != len(docs) * len(wording):
        raise ValueError("Question cross product differs from the public manifest")
    index = {
        "task_id": manifest["task_id"],
        "question_id_format": "<question_id_prefix>__<exact category>",
        "categories_and_verbatim_questions": wording,
        "contracts": [{"document_id": key, "question_id_prefix": stems[key], "physical_pages": doc["page_count"]}
                      for key, doc in docs.items()],
    }
    text = json.dumps(index, ensure_ascii=False, separators=(",", ":"))
    inputs = [{"type": "text", "text": item, "text_elements": []} for item in (instruction, text)]
    hashes = {"instruction_sha256": sha256(instruction.encode()).hexdigest(),
              "public_manifest_sha256": sha256(raw).hexdigest(), "question_index_sha256": sha256(text.encode()).hexdigest(),
              "documents": len(docs), "physical_pages": sum(d["page_count"] for d in docs.values()),
              "assigned_pairs": len(ids), "pdf_access": "on-demand physical page tool"}
    return inputs, hashes, docs


class ReviewDesk:
    def __init__(self, public_dir, documents, call, save):
        self.public_dir, self.documents, self.call, self.save = public_dir, documents, call, save

    def execute(self, name, params):
        if name in ("submit_answer", "append_answer_rows"):
            answer = object_json(params["answer_json"])
            return self.save(answer, name == "append_answer_rows")
        req = object_json(params["request_json"])
        operation = req["operation"]
        fields = {"list": set(), "questions": {"document_id"}, "pages": {"document_id","start","end"},
                  "search": {"document_id","query","limit"}, "image": {"document_id","page"}}
        if operation not in fields or set(req) - fields[operation] - {"operation"}:
            raise ValueError("Unknown operation or argument")
        arguments = [operation]
        if "document_id" in req or operation in ("pages","search","image"):
            doc_id = req["document_id"]
            if doc_id not in self.documents:
                raise ValueError("Unknown assigned document ID")
            arguments.append(doc_id)
        if operation in ("image","pages"):
            first = req["page" if operation == "image" else "start"]
            end = req.get("end", first)
            if type(first) is not int or type(end) is not int or not 1 <= first <= end <= self.documents[doc_id]["page_count"]:
                raise ValueError("Physical page range must exist in the assigned PDF")
            if operation == "image":
                return self.image(doc_id, first)
            arguments.extend((str(first), str(end)))
        if operation == "search":
            query, limit = req["query"], req.get("limit", 20)
            if not isinstance(query, str) or not query.strip() or type(limit) is not int or not 1 <= limit <= 100:
                raise ValueError("Supply nonblank literal text and a limit from 1 to 100")
            arguments.extend(("--limit", str(limit), "--", query))
        return self.call(arguments)

    def image(self, doc_id, page):
        interpreter = Path(sys.executable)
        if not all(importlib.util.find_spec(module) for module in ("pypdfium2","PIL")):
            interpreter = Path.home()/".cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3"
        doc = self.documents[doc_id]
        pdf = self.public_dir/"contracts"/(doc_id + ".pdf")
        result = subprocess.check_output([str(interpreter), "-B", str(Path(__file__).with_name("render_page.py")),
                                          str(pdf), doc["sha256"], str(page)], timeout=30)
        decoded = json.loads(result)
        return ImageReceipt({"document_id": doc_id, **decoded["evidence"]}, decoded["data_url"])


class CuadAgent(BaseAgent):
    def __init__(self, *args, task_slug, **kwargs):
        super().__init__(*args, **kwargs)
        if not re.fullmatch("[a-z]+(?:-[a-z]+)*", task_slug):
            raise ValueError("Invalid CUAD portfolio slug")
        self.public_dir = ROOT/"task/commerce/contract-review"/task_slug/"cuad-v1/environment/inputs"

    @staticmethod
    def name():
        return "efe-cuad-codex"

    def version(self):
        return "1"

    async def setup(self, environment):
        pass

    async def run(self, instruction, environment, context):
        if self.model_name not in (MODEL, "openai/" + MODEL):
            raise ValueError("Expected frozen model gpt-6.2-sol")
        loop = asyncio.get_running_loop()

        async def execute(argv):
            res = await environment.exec(command=shlex.join(argv), user="user", timeout_sec=30)
            if res.return_code:
                raise ValueError((res.stderr or res.stdout or "CUAD operation failed")[-600:])
            return json.loads(res.stdout)

        def wait(coroutine):
            return asyncio.run_coroutine_threadsafe(coroutine, loop).result(timeout=90)

        async def save(answer, append):
            source = "/tmp/cuad-submission-" + uuid4().hex + ".json"
            with tempfile.TemporaryDirectory() as directory:
                payload = Path(directory) / "submission.json"
                payload.write_text(json.dumps(answer, ensure_ascii=False, allow_nan=False), encoding="utf-8")
                payload.chmod(0o644)
                await environment.upload_file(payload, source)
            try:
                return await execute(["python3", "-I", "-c", SAVE, source, "append" if append else "replace"])
            finally:
                await environment.exec(command=shlex.join(["rm", "-f", source]), timeout_sec=20)

        inputs, manifest, docs = make_packet(instruction, self.public_dir)
        runtime_sha = await execute(["python3","-I","-c","import hashlib,json;print(json.dumps(hashlib.sha256(open('/inputs/manifest.json','rb').read()).hexdigest()))"])
        if runtime_sha != manifest["public_manifest_sha256"]:
            raise RuntimeError("Host and sandbox have different public manifests")
        desk = ReviewDesk(self.public_dir, docs, lambda args: wait(execute(["cuad", *args])),
                          lambda answer, append: wait(save(answer, append)))
        await asyncio.to_thread(hosted, Session, self.logs_dir, (inputs, manifest), 1140, desk=desk, tool_specs=TOOLS,
                                host_instructions=HOST, message_sink=None)
        model = json.loads((self.logs_dir/"model.json").read_text())
        tokens = model.get("tokens", {})
        context.n_input_tokens = tokens.get("inputTokens")
        context.n_cache_tokens = tokens.get("cachedInputTokens")
        context.n_output_tokens = tokens.get("outputTokens")
        context.metadata = {key:model[key] for key in ("thread_id","turn_id","resolved_effort","provider","outcome","tool_calls")}
