"""Bridge only the five public FATURA report cases into hosted Sol-high."""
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

ROOT = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'benchmark/v15')]

from commerce.hosted import MODEL, hosted, make_tool
from office_panel import Session

TOOLS = [
    make_tool('read_case_file', 'Read the exact UTF-8 text for one relative path from the public case-file allowlist.', 'path'),
    make_tool('review_report', 'Review your complete standalone English HTML. Pass the HTML itself. Returns structural diagnostics and the exact candidate SHA-256. A review does not file the report.', 'html'),
    make_tool('submit_report', 'File your standalone English HTML directly. Pass the actual HTML text. Use submit_reviewed_report to file a staged draft by digest. Returns the native filing receipt.', 'html'),
    make_tool('submit_reviewed_report', 'File the exact HTML bytes staged by a review. Pass the candidate SHA-256 that review_report returned. The desk returns the native filing receipt.', 'report_sha256'),
    {'type': 'function', 'name': 'desk_action', 'description': 'Use scope to read the public report schema. Use status after filing to read back your current-run receipt.',
     'inputSchema': {'type': 'object', 'properties': {'action': {'type': 'string', 'enum': ['scope', 'status']}},
                     'required': ['action'], 'additionalProperties': False}},
]
HOST = ('Work independently in English. The ordered page images are the original casebook. Use read_case_file for '
        'the registered public text files and preserve original factual record IDs. Author a complete standalone '
        'English HTML document and use review_report on the entire candidate. Revise and review again if needed. '
        'Submit the staged HTML using submit_reviewed_report and its returned digest, then read back the filing receipt with desk_action status. '
        'Use the starter to see the extraction hooks and author the actual report. The host records tool calls and your final message.')


def file_hash(path):
    return sha256(path.read_bytes()).hexdigest()


def packet(instruction, directory, scope):
    interpreter = Path(sys.executable)
    if not all(importlib.util.find_spec(name) for name in ('pypdfium2', 'PIL')):
        interpreter = Path.home() / '.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3'
    renderer = Path(__file__).resolve().parents[1] / 'model_packet.py'
    images = json.loads(subprocess.check_output([str(interpreter), '-B', str(renderer), str(directory)]))
    files = scope['files']
    if 'report-template.html' not in files or any(file_hash(directory / name) != expected for name, expected in files.items()):
        raise ValueError('Frozen public text manifest disagrees with source files')
    guide = json.dumps({'scope': scope, 'read_case_files': sorted(files)}, ensure_ascii=False, sort_keys=True)
    starter = (directory / 'report-template.html').read_bytes().decode('utf-8')
    inputs = [{'type': 'text', 'text': item, 'text_elements': []} for item in (
        instruction, guide, 'Public blank HTML starter follows.\n' + starter)]
    inputs.extend(images['items'])
    return inputs, {'instruction_sha256': sha256(instruction.encode()).hexdigest(),
                    'guide_sha256': sha256(guide.encode()).hexdigest(), 'starter_sha256': file_hash(directory / 'report-template.html'),
                    'casebook': images['manifest'], 'public_file_sha256': files}


class Desk:
    def __init__(self, command, stage, files):
        self.command, self.stage, self.files = command, stage, files

    def execute(self, name, params):
        if name == 'desk_action':
            action = params['action']
            if action not in ('scope', 'status'):
                raise ValueError('Use scope or status')
            return self.command(action)
        if name == 'read_case_file':
            path = params['path']
            if path not in self.files:
                raise ValueError('Use a path from the public file allowlist')
            result = self.command('read', path)
            if (result['sha256'] != self.files[path]
                    or sha256(result['text'].encode()).hexdigest() != self.files[path]):
                raise RuntimeError('Desk read differs from the frozen public file')
            return result
        if name == 'submit_reviewed_report':
            return self.command('submit-reviewed', params['report_sha256'])
        html = params['html']
        if not isinstance(html, str) or len(html.encode()) > 512 * 1024:
            raise ValueError('Supply a UTF-8 HTML candidate no larger than 512 KiB')
        if name == 'review_report':
            return self.stage('review', html)
        if name == 'submit_report':
            return self.stage('submit', html)
        raise ValueError('Unsupported report tool')


class PaymentReportAgent(BaseAgent):
    def __init__(self, *args, task_path, **kwargs):
        super().__init__(*args, **kwargs)
        self.task = ROOT / task_path
        if self.task.parent.parent != ROOT / 'task/payment/payments-and-funds' or self.task.name != 'fatura-report-v2':
            raise ValueError('Expected a frozen D05-F03 report-v2 path')

    @staticmethod
    def name():
        return 'efe-fatura-report-codex'

    def version(self):
        return '1'

    async def setup(self, environment):
        pass

    async def run(self, instruction, environment, context):
        if self.model_name not in (MODEL, 'openai/' + MODEL):
            raise ValueError('Expected frozen model gpt-6.2-sol')
        loop = asyncio.get_running_loop()

        async def execute(argv):
            response = await environment.exec(command=shlex.join(argv), user='user', timeout_sec=45)
            if response.return_code:
                raise ValueError((response.stdout or response.stderr or 'Report desk operation failed')[-1200:])
            return json.loads(response.stdout)

        async def command(action, argument=None):
            return await execute(['payment-report-desk', action, *([] if argument is None else [argument])])

        async def stage(action, html):
            draft = '/tmp/payment-report-' + uuid4().hex + '.html'
            with TemporaryDirectory() as directory:
                source = Path(directory) / 'report.html'
                source.write_bytes(html.encode('utf-8'))
                source.chmod(0o644)
                await environment.upload_file(source, draft)
            try:
                return await command(action, draft)
            finally:
                await environment.exec(command=shlex.join(['rm', '-f', draft]), user='root', timeout_sec=20)

        def wait(coroutine):
            return asyncio.run_coroutine_threadsafe(coroutine, loop).result(timeout=110)

        scope = (await command('scope'))['scope']
        if scope != json.loads((self.task / 'environment/scope.json').read_bytes()):
            raise RuntimeError('Sandbox and host have different report desk scope')
        inputs, manifest = await asyncio.to_thread(packet, instruction, self.task / 'environment/data', scope)
        program = 'import hashlib,json,sys;print(json.dumps([hashlib.sha256(open(p,"rb").read()).hexdigest() for p in sys.argv[1:]]))'
        names = ['/workspace/data/' + path for path in ('payment-casebook.pdf', 'source-index.json', 'report-template.html')]
        received = await execute(['python3', '-I', '-c', program, *names])
        if received != [manifest['casebook']['pdf_sha256'], manifest['casebook']['source_index_sha256'],
                        manifest['starter_sha256']]:
            raise RuntimeError('Sandbox casebook, source index, or template differs from launch packet')
        desk = Desk(lambda *args: wait(command(*args)), lambda *args: wait(stage(*args)), manifest['public_file_sha256'])
        await asyncio.to_thread(hosted, Session, self.logs_dir, (inputs, manifest), 1500, desk=desk,
                                tool_specs=TOOLS, host_instructions=HOST, message_sink=None)
        model = json.loads((self.logs_dir / 'model.json').read_bytes())
        tokens = model.get('tokens', {})
        context.n_input_tokens = tokens.get('inputTokens')
        context.n_cache_tokens = tokens.get('cachedInputTokens')
        context.n_output_tokens = tokens.get('outputTokens')
        context.metadata = {key: model[key] for key in ('thread_id', 'turn_id', 'resolved_effort', 'provider', 'outcome', 'tool_calls')}
