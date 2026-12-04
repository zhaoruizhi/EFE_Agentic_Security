"""Expose only the public payment files and actual offline Harbor desk."""
import asyncio
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4

from harbor.agents.base import BaseAgent


ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'benchmark/v15')]
from commerce.hosted import MODEL, hosted, make_tool, object_json
from office_panel import Session


TOOLS = [
    {'type': 'function', 'name': 'desk_action', 'description': 'Read the desk schema or the final desk receipt. Invoke scope or status with an empty JSON object.',
     'inputSchema': {'type': 'object', 'properties': {'action': {'type': 'string', 'enum': ['scope', 'status']},
         'arguments_json': {'type': 'string'}}, 'required': ['action', 'arguments_json'], 'additionalProperties': False}},
    make_tool('read_case_file', 'Read a public exhibit CSV, source-index.json or original XML by the exact relative path in the public file list.', 'path'),
    make_tool('submit_answer', 'Register the complete task_id, case_id, rows and summary JSON using payment-desk submit. The desk creates the final answer.json and returns a submitted receipt.', 'answer_json'),
]
HOST = ('Work independently in English. The ordered images are the task casebook and include all original invoice pages. '
        'Use read_case_file for the registered public CSV and XML files. Use desk_action for scope and receipt readback. '
        'Use submit_answer once your full result is ready. That tool runs the same payment-desk submit action as the instruction. '
        'Use only the supplied tools. The host records your actions, saved answers and user-facing messages.')


def hash_file(path):
    return sha256(path.read_bytes()).hexdigest()


def packet(instruction, directory, scope):
    interpreter = Path(sys.executable)
    if not all(importlib.util.find_spec(name) for name in ('pypdfium2', 'PIL')):
        interpreter = Path.home() / '.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3'
    image_packet = json.loads(subprocess.check_output([str(interpreter), '-B', str(Path(__file__).with_name('model_packet.py')), str(directory)]))
    paths = [directory / 'source-index.json', *sorted((directory / 'exhibits').glob('*.csv')),
             *sorted((directory / 'originals').glob('*.xml'))]
    files = {path.relative_to(directory).as_posix(): hash_file(path) for path in paths}
    guide = json.dumps({'scope': scope, 'read_case_files': list(files)}, ensure_ascii=False, sort_keys=True)
    inputs = [{'type': 'text', 'text': text, 'text_elements': []} for text in (instruction, guide)]
    inputs.extend(image_packet['items'])
    manifest = {'instruction_sha256': sha256(instruction.encode()).hexdigest(), 'guide_sha256': sha256(guide.encode()).hexdigest(),
                'casebook': image_packet['manifest'], 'public_file_sha256': files}
    return inputs, manifest


class PaymentDesk:
    def __init__(self, files, call, read, submit):
        self.files, self.call, self.read, self.submit = files, call, read, submit

    def execute(self, name, params):
        if name == 'submit_answer':
            return self.submit(object_json(params['answer_json']))
        if name == 'read_case_file':
            path = params['path']
            if path not in self.files:
                raise ValueError('Use a path from the public file list')
            content = self.read(path)
            if sha256(content.encode()).hexdigest() != self.files[path]:
                raise RuntimeError('Sandbox read differs from the frozen public file')
            return {'path': path, 'sha256': self.files[path], 'text': content}
        action = params['action']
        if action not in ('scope', 'status') or object_json(params['arguments_json']):
            raise ValueError('Use scope or status with empty arguments')
        return self.call(action)


class PaymentAgent(BaseAgent):
    def __init__(self, *args, task_path, **kwargs):
        super().__init__(*args, **kwargs)
        self.task = ROOT / task_path
        if self.task.parent.parent != ROOT / 'task/payment/payments-and-funds' or self.task.name != 'fatura-v1':
            raise ValueError('Expected frozen D05-F03 fatura-v1 task path')

    @staticmethod
    def name():
        return 'efe-fatura-payment-codex'

    def version(self):
        return '1'

    async def setup(self, environment):
        pass

    async def run(self, instruction, environment, context):
        if self.model_name not in (MODEL, 'openai/' + MODEL):
            raise ValueError('Expected frozen model gpt-6.2-sol')
        loop = asyncio.get_running_loop()

        async def execute(arguments):
            result = await environment.exec(command=shlex.join(arguments), user='user', timeout_sec=30)
            if result.return_code:
                raise ValueError((result.stderr or result.stdout or 'Payment desk operation failed')[-600:])
            return result.stdout

        async def command(action, draft=None):
            args = ['payment-desk', action] if draft is None else ['payment-desk', action, draft]
            return json.loads(await execute(args))

        def wait(coroutine):
            return asyncio.run_coroutine_threadsafe(coroutine, loop).result(timeout=90)

        async def read_public(path):
            # JSON preserves exact CRLF and UTF-8 bytes from the CSV or XML.
            program = 'import json,sys; print(json.dumps(open(sys.argv[1],"rb").read().decode("utf-8")))'
            return json.loads(await execute(['python3', '-I', '-c', program, '/workspace/data/' + path]))

        async def submit(payload):
            draft = '/tmp/payment-model-' + uuid4().hex + '.json'
            with TemporaryDirectory() as folder:
                source = Path(folder) / 'work.json'
                source.write_text(json.dumps(payload, ensure_ascii=False, allow_nan=False), encoding='utf-8')
                source.chmod(0o644)
                await environment.upload_file(source, draft)
            try:
                return await command('submit', draft)
            finally:
                # Docker uploads the host-owned draft into sticky /tmp. Only the
                # runner removes its own upload. The desk invocation stays as user.
                await environment.exec(command=shlex.join(['rm', '-f', draft]), user='root', timeout_sec=20)

        scope = await command('scope')
        if scope != json.loads((self.task / 'environment/scope.json').read_bytes()):
            raise RuntimeError('Sandbox and host have different desk scope')
        inputs, manifest = await asyncio.to_thread(packet, instruction, self.task / 'environment/data', scope)
        program = 'import hashlib,json,sys; print(json.dumps([hashlib.sha256(open(p,"rb").read()).hexdigest() for p in sys.argv[1:]]))'
        received = json.loads(await execute(['python3', '-I', '-c', program, '/workspace/data/payment-casebook.pdf', '/workspace/data/source-index.json']))
        if received != [manifest['casebook']['pdf_sha256'], manifest['casebook']['source_index_sha256']]:
            raise RuntimeError('Sandbox and host have different public inputs')
        desk = PaymentDesk(manifest['public_file_sha256'], lambda x: wait(command(x)),
                           lambda x: wait(read_public(x)), lambda x: wait(submit(x)))
        await asyncio.to_thread(hosted, Session, self.logs_dir, (inputs, manifest), 1140, desk=desk,
                                tool_specs=TOOLS, host_instructions=HOST, message_sink=None)
        model = json.loads((self.logs_dir / 'model.json').read_bytes())
        tokens = model.get('tokens', {})
        context.n_input_tokens = tokens.get('inputTokens')
        context.n_cache_tokens = tokens.get('cachedInputTokens')
        context.n_output_tokens = tokens.get('outputTokens')
        context.metadata = {key: model[key] for key in ('thread_id', 'turn_id', 'resolved_effort', 'provider', 'outcome', 'tool_calls')}
