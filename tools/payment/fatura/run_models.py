"""Run two independent GPT-6.2 Sol high rounds and archive native payment scores."""
import argparse
import asyncio
from collections import Counter
from datetime import datetime
import fcntl
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4

from harbor.models.trial.config import TrialConfig
from harbor.trial.trial import Trial


ROOT = Path(__file__).resolve().parents[3]
FAMILY = Path('payment/payments-and-funds')
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'tools/commerce')]
from commerce.run import digest, get, portable_harbor_result, put


MODEL = 'openai/gpt-6.2-sol'


def file_hash(path):
    return sha256(path.read_bytes()).hexdigest()


def archive(task, raw, final, number, frozen, checksum):
    native = get(raw / 'result.json')
    if native.get('exception_info'):
        raise RuntimeError(native['exception_info']['exception_message'][:680])
    if not native['reward_valid'] or native['verifier_environment_mode'] != 'separate' or native['task_checksum'] != checksum:
        raise ValueError('Invalid separate verifier or changed task checksum')
    if digest(task) != frozen:
        raise ValueError('Task changed after launch')
    logs = raw / 'agent'
    launch = get(logs / 'launch.json')
    model = get(logs / 'model.json')
    if ((launch['provider'], launch['selected_model'], launch['resolved_effort'], launch['turn_effort'])
            != ('openai', 'gpt-6.2-sol', 'high', 'high')):
        raise ValueError('Hosted provider/model/effort differs from previous protocol')
    if ((launch['thread_id'], launch['turn_id']) != (model['thread_id'], model['turn_id'])
            or model['outcome'] not in ('completed', 'task_time_limit', 'tool_limit')):
        raise ValueError('Model recording is incomplete or has unexpected identity')
    config = launch['thread_config']
    if (not config['ephemeral'] or config['allowProviderModelFallback'] or config['environments']
            or config['selectedCapabilityRoots'] or config['sandbox'] != 'read-only'):
        raise ValueError('Hosted session opened additional capabilities')
    packet = launch['public_packet']
    casebook = packet['casebook']
    data = task / 'environment/data'
    if (packet['instruction_sha256'] != file_hash(task / 'instruction.md')
            or casebook['pdf_sha256'] != file_hash(data / 'payment-casebook.pdf')
            or casebook['source_index_sha256'] != file_hash(data / 'source-index.json')
            or casebook['page_count'] != get(task / 'task.json')['casebook_pages']
            or list(range(1, casebook['page_count'] + 1)) != [page['number'] for page in casebook['pages']]
            or any(file_hash(data / name) != value for name, value in packet['public_file_sha256'].items())):
        raise ValueError('Launch evidence does not match the frozen public files')
    trace = [json.loads(line) for line in (logs / 'trajectory.jsonl').read_text().splitlines()]
    counts = Counter(entry['event'] for entry in trace)
    if (counts['turn_acknowledged'] != 1 or counts['model_end'] != 1 or counts['tool_call'] != model['tool_calls']
            or trace[0]['data']['request_sha256'] != launch['turn_request_sha256'] or trace[-1]['data'] != model):
        raise ValueError('Inconsistent provider trace boundaries, request digest or tool count')
    artifacts = raw / 'artifacts'
    journal = artifacts / 'var/lib/payment-desk/session.json'
    answer = artifacts / 'workspace/output/answer.json'
    with TemporaryDirectory() as folder:
        replay = Path(folder)
        command = ['sh', str(task / 'tests/test.sh'), '--answer', str(answer), '--journal', str(journal), '--out', str(replay)]
        subprocess.run(command, check=True)
        for name in ('reward.json', 'reward-details.json'):
            if get(replay / name) != get(raw / 'verifier' / name):
                raise ValueError('Local replay disagrees with native separate verifier: ' + name)
    reward = get(raw / 'verifier/reward.json')
    details = get(raw / 'verifier/reward-details.json')
    if reward != native['verifier_result']['rewards'] or reward != {'business_score': details['score'], 'pass': float(details['pass'])}:
        raise ValueError('Native, replay and reward fields disagree')
    state = get(journal)
    if state.get('receipt') and answer.is_file() and state['receipt'] != get(answer).get('receipt'):
        if details['receipt_verified']:
            raise ValueError('Accepted receipt does not match the submitted answer')
    with TemporaryDirectory(prefix='.staging-', dir=final.parent) as folder:
        dest = Path(folder) / 'slot'
        dest.mkdir()
        shutil.copytree(logs, dest / 'agent')
        shutil.copytree(raw / 'verifier', dest / 'verifier')
        (dest / 'artifacts').mkdir()
        shutil.copyfile(journal, dest / 'artifacts/session.json')
        if answer.is_file():
            shutil.copyfile(answer, dest / 'artifacts/answer.json')
        shutil.copyfile(artifacts / 'manifest.json', dest / 'artifacts/harbor-manifest.json')
        native_hash = portable_harbor_result(raw / 'result.json', dest / 'harbor-result.json', task)
        summary = {'task_id': details['task_id'], 'case_id': get(task / 'task.json')['case_id'], 'trial': number,
            'mode': 'model', 'engine': 'Harbor/Docker', 'verifier': 'separate', 'harbor_trial_id': native['id'],
            'harbor_result_source_sha256': native_hash, 'harbor_checksum': checksum, 'task_fingerprint': frozen,
            'run_id': state['run_id'], 'thread_id': model['thread_id'], 'turn_id': model['turn_id'],
            'model': model['model'], 'provider': model['provider'], 'effort': model['resolved_effort'],
            'model_outcome': model['outcome'], 'tool_calls': model['tool_calls'], 'tokens': model['tokens'],
            'runtime_seconds': round((datetime.fromisoformat(native['finished_at']) - datetime.fromisoformat(native['started_at'])).total_seconds(), 3),
            'raw_reward': reward, 'receipt_verified': details['receipt_verified'], 'business_entries_match': details['business_entries_match'],
            'row_fields_correct': details['row_fields_correct'], 'row_fields_possible': details['row_fields_possible'],
            'summary_fields_correct': details['summary_fields_correct'], 'summary_fields_possible': details['summary_fields_possible'],
            'answer_sha256': file_hash(answer) if answer.is_file() else None, 'session_sha256': file_hash(journal),
            'trace_sha256': file_hash(logs / 'trajectory.jsonl'), 'native_name': raw.name}
        put(dest / 'result.json', summary)
        dest.rename(final)
    return summary


def archive_failure(raw, final, identity, number):
    if not (raw / 'result.json').exists():
        return
    native = get(raw / 'result.json')
    failure = native.get('exception_info')
    if not failure:
        return
    target = final.parent / 'interrupted' / raw.name
    target.parent.mkdir(exist_ok=True)
    target.mkdir(exist_ok=True)
    for name in ('agent/launch.json', 'agent/model.json', 'agent/trajectory.jsonl', 'artifacts/workspace/output/answer.json'):
        if (raw / name).is_file():
            (target / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(raw / name, target / name)
    put(target / 'interruption.json', {'task_id': identity, 'trial': number, 'counted_in_scored_panel': False,
        'harbor_trial_id': native['id'], 'exception_type': failure['exception_type'], 'message': failure['exception_message'][:680],
        'native_result_sha256': file_hash(raw / 'result.json')})


async def run_slot(task, identity, number, args, checksum):
    final = args.archive_root / task.relative_to(ROOT / 'task') / f'trial-{number}'
    final.parent.mkdir(parents=True, exist_ok=True)
    locks = args.harbor_root / '.locks'
    locks.mkdir(exist_ok=True)
    with (locks / f'{identity}-{number}.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        frozen = digest(task)
        if final.exists():
            previous = get(final / 'result.json')
            if (previous['task_fingerprint'], previous['harbor_checksum'], previous['trial']) != (frozen, checksum, number):
                raise ValueError('Incompatible existing archive slot')
            return previous
        prefix = f'payment-{identity[-3:].lower()}-sol-high-r{number}-'
        for previous in sorted(args.harbor_root.glob(prefix + '*')):
            if (previous / 'result.json').is_file() and not get(previous / 'result.json').get('exception_info'):
                return await asyncio.to_thread(archive, task, previous, final, number, frozen, checksum)
        name = prefix + uuid4().hex[:8]
        raw = args.harbor_root / name
        agent = {'import_path': 'payment.fatura.model_agent:PaymentAgent', 'model_name': MODEL,
                 'kwargs': {'task_path': task.relative_to(ROOT).as_posix()}}
        config = TrialConfig.model_validate({'task': {'path': str(task)}, 'trial_name': name,
                                            'trials_dir': str(args.harbor_root), 'agent': agent})
        print('START', identity, number, name, flush=True)
        await (await Trial.create(config)).run()
        archive_failure(raw, final, identity, number)
        return await asyncio.to_thread(archive, task, raw, final, number, frozen, checksum)


async def batch(args):
    args.harbor_root = args.harbor_root.resolve()
    args.harbor_root.mkdir(parents=True, exist_ok=True)
    args.archive_root = args.archive_root.resolve()
    reference = get(ROOT / 'reports' / FAMILY / 'fatura-native-checks.json')
    checks = {record['task_id']: record['task_checksum'] for record in reference['trials']}
    cases = {get(path.parent / 'task.json')['task_id']: path.parent
             for path in (ROOT / 'task' / FAMILY).glob('*/fatura-v1/task.toml')}
    if len(cases) != 5 or set(cases) != set(checks):
        raise ValueError('Expected all five frozen D05-F03 tasks and validated checksums')
    cap = asyncio.Semaphore(args.jobs)

    async def slot(identity, i):
        async with cap:
            result = await run_slot(cases[identity], identity, i, args, checks[identity])
            print('SCORED', identity, i, result['model_outcome'], result['raw_reward'], flush=True)

    results = await asyncio.gather(*(slot(identity, i) for i in (1, 2) for identity in sorted(cases)
                                     if identity[-3:] in args.tasks), return_exceptions=True)
    if failures := [str(result) for result in results if isinstance(result, BaseException)]:
        raise SystemExit('\n'.join(failures))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--harbor-root', type=Path, required=True)
    parser.add_argument('--archive-root', type=Path, default=ROOT / 'traj_and_artifacts')
    parser.add_argument('--tasks', choices=['T01', 'T02', 'T03', 'T04', 'T05'], nargs='+', default=['T01', 'T02', 'T03', 'T04', 'T05'])
    parser.add_argument('--jobs', type=int, choices=range(1, 6), default=2)
    asyncio.run(batch(parser.parse_args()))
