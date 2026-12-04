"""Run and archive native Harbor controls and one Sol-high report per FATURA case."""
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

ROOT = Path(__file__).resolve().parents[4]
FAMILY = Path('payment/payments-and-funds')
VERSION = 'fatura-report-v2'
MODEL = 'openai/gpt-6.2-sol'
TASK_IDS = [f'D05-F03-T{i:02}' for i in range(1, 6)]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'tools/commerce')]

from commerce.run import digest, get, portable_harbor_result, put


def file_hash(path):
    return sha256(path.read_bytes()).hexdigest()


def validate_episode(task, raw, native, metadata):
    logs = raw / 'agent'
    launch, model = get(logs / 'launch.json'), get(logs / 'model.json')
    if ((launch['provider'], launch['selected_model'], launch['resolved_effort'], launch['turn_effort'])
            != ('openai', 'gpt-6.2-sol', 'high', 'high')):
        raise ValueError('Unverified provider configuration')
    if ((model['thread_id'], model['turn_id']) != (launch['thread_id'], launch['turn_id'])
            or model['outcome'] not in {'completed', 'task_time_limit', 'tool_limit'}):
        raise ValueError('Model recording is incomplete or differs from its launch')
    observed = native['agent_result']['metadata']
    for key in ('thread_id', 'turn_id', 'resolved_effort', 'provider', 'outcome', 'tool_calls'):
        if model[key] != observed[key]:
            raise ValueError('Native agent metadata disagrees with provider: ' + key)
    config = launch['thread_config']
    if (not config['ephemeral'] or config['allowProviderModelFallback'] or config['environments']
            or config['selectedCapabilityRoots'] or config['sandbox'] != 'read-only'):
        raise ValueError('Hosted model received additional capabilities')

    packet, data = launch['public_packet'], task / 'environment/data'
    scope = get(task / 'environment/scope.json')
    casebook, index = packet['casebook'], get(data / 'source-index.json')
    if (packet['instruction_sha256'] != file_hash(task / 'instruction.md')
            or packet['starter_sha256'] != file_hash(data / 'report-template.html')
            or casebook['pdf_sha256'] != file_hash(data / 'payment-casebook.pdf')
            or casebook['source_index_sha256'] != file_hash(data / 'source-index.json')
            or casebook['page_count'] != metadata['casebook_pages']
            or [(p['number'], p['folio']) for p in casebook['pages']] !=
               [(p['page'], p['folio']) for p in index['casebook_pages']]
            or packet['public_file_sha256'] != scope['files']
            or any(file_hash(data / name) != value for name, value in scope['files'].items())):
        raise ValueError('Launch evidence does not match the frozen public report materials')
    trace = [json.loads(line) for line in (logs / 'trajectory.jsonl').read_text().splitlines()]
    counts = Counter(event['event'] for event in trace)
    if (counts['turn_acknowledged'] != 1 or counts['model_end'] != 1 or counts['tool_call'] != model['tool_calls']
            or counts['tool_response'] != counts['tool_call']
            or trace[0]['data']['request_sha256'] != launch['turn_request_sha256'] or trace[-1]['data'] != model):
        raise ValueError('Model trace has an inconsistent boundary, digest or call count')
    messages = [event['data'] for event in trace if event['event'] == 'agent_message']
    return model, messages[-1] if messages else None


def archive(task, raw, final, mode, number, frozen, checksum=None):
    native = get(raw / 'result.json')
    if failure := native.get('exception_info'):
        raise RuntimeError(f"{raw.name} {failure['exception_type']}: {failure['exception_message'][:760]}")
    if (not native['reward_valid'] or native['verifier_environment_mode'] != 'separate'
            or (checksum is not None and native['task_checksum'] != checksum) or digest(task) != frozen):
        raise ValueError('Native verifier invalid or task identity differs from the frozen case')
    artifact_dir = raw / 'artifacts'
    journal = artifact_dir / 'var/lib/payment-report-desk/session.json'
    report = artifact_dir / 'workspace/output/report.html'
    state, metadata = get(journal), get(task / 'task.json')
    if (state['task_id'], state['case_id']) != (metadata['task_id'], metadata['case_id']):
        raise ValueError('Wrong task or case in native report desk')
    with TemporaryDirectory() as folder:
        replay = Path(folder)
        subprocess.run(['sh', str(task / 'tests/test.sh'), '--journal', str(journal), '--report', str(report),
                        '--out', str(replay)], check=True)
        for name in ('reward.json', 'reward-details.json'):
            if get(replay / name) != get(raw / 'verifier' / name):
                raise ValueError('Independent host replay disagrees with native verifier: ' + name)
    reward = get(raw / 'verifier/reward.json')
    if (set(reward) != {'score'} or not isinstance(reward['score'], (int, float)) or isinstance(reward['score'], bool)
            or not 0 <= reward['score'] <= 100 or reward != native['verifier_result']['rewards']):
        raise ValueError('Unexpected native reward format or value')
    report_hash = file_hash(report) if report.is_file() else None
    receipt = state['receipt']
    if receipt and (not report_hash or report_hash != receipt['report_sha256'] or report.stat().st_size != receipt['bytes']):
        raise ValueError('Archived report bytes do not match the service receipt')
    if mode == 'oracle' and (not receipt or reward['score'] != 100):
        raise ValueError(f'{raw.name} reference produced {reward}, expected a receipted score of 100')
    if mode == 'nop' and (report_hash or receipt or reward['score'] != 0):
        raise ValueError(f'{raw.name} empty-submission control produced an unexpected artifact or reward')

    final_message = None
    model = {}
    if mode == 'model':
        model, final_message = validate_episode(task, raw, native, metadata)
    with TemporaryDirectory(prefix='.staging-', dir=final.parent) as folder:
        temp = Path(folder) / 'slot'
        temp.mkdir()
        shutil.copytree(raw / 'agent', temp / 'agent')
        shutil.copytree(raw / 'verifier', temp / 'verifier')
        (temp / 'artifacts').mkdir()
        shutil.copyfile(journal, temp / 'artifacts/session.json')
        shutil.copyfile(artifact_dir / 'manifest.json', temp / 'artifacts/harbor-manifest.json')
        if report_hash:
            shutil.copyfile(report, temp / 'artifacts/report.html')
        if final_message is not None:
            (temp / 'agent/final-response.md').write_bytes(final_message.encode())
        native_hash = portable_harbor_result(raw / 'result.json', temp / 'harbor-result.json', task)
        summary = {
            'task_id': metadata['task_id'], 'case_id': metadata['case_id'], 'trial': number, 'mode': mode,
            'verifier': 'separate', 'engine': 'Harbor/Docker', 'harbor_trial_id': native['id'],
            'harbor_result_source_sha256': native_hash, 'harbor_checksum': native['task_checksum'],
            'task_fingerprint': frozen, 'run_id': state['run_id'], 'native_name': raw.name,
            'runtime_seconds': round((datetime.fromisoformat(native['finished_at']) -
                                      datetime.fromisoformat(native['started_at'])).total_seconds(), 3),
            'native_reward': reward, 'score': reward['score'], 'report_sha256': report_hash, 'session_sha256': file_hash(journal),
            'receipt': receipt, 'journal_events': len(state['events']), 'verifier_replay_verified': True,
        }
        if mode == 'model':
            summary.update({'model': model['model'], 'effort': model['resolved_effort'], 'provider': model['provider'],
                            'thread_id': model['thread_id'], 'turn_id': model['turn_id'],
                            'model_outcome': model['outcome'], 'tool_calls': model['tool_calls'], 'tokens': model['tokens'],
                            'trace_sha256': file_hash(raw / 'agent/trajectory.jsonl'),
                            'final_response_sha256': sha256(final_message.encode()).hexdigest() if final_message is not None else None})
        put(temp / 'result.json', summary)
        temp.rename(final)
    return summary


def interruption(raw, final, identity, mode, number):
    if not (raw / 'result.json').is_file():
        return
    native = get(raw / 'result.json')
    failure = native.get('exception_info')
    if not failure:
        return
    target = final.parent / 'interrupted' / raw.name
    if target.exists():
        return
    target.mkdir(parents=True)
    for name in ('agent/launch.json', 'agent/model.json', 'agent/trajectory.jsonl',
                 'artifacts/workspace/output/report.html', 'artifacts/var/lib/payment-report-desk/session.json'):
        if (raw / name).is_file():
            (target / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(raw / name, target / name)
    put(target / 'interruption.json', {'task_id': identity, 'mode': mode, 'trial': number,
        'counted_in_panel': False, 'harbor_trial_id': native['id'], 'exception_type': failure['exception_type'],
        'message': failure['exception_message'][:760], 'native_result_sha256': file_hash(raw / 'result.json')})


def slot_path(args, task, mode, number):
    base = (args.archive_root if mode == 'model' else args.controls_archive_root) / task.relative_to(ROOT / 'task')
    if mode != 'model':
        base = base / mode
    return base / f'trial-{number}'


def verified_control(args, task):
    paths = [slot_path(args, task, kind, 1) / 'result.json' for kind in ('oracle', 'nop')]
    if not all(path.is_file() for path in paths):
        raise ValueError(f'{task.parent.name} needs fresh Oracle and nop controls before model launch')
    one, zero = [get(path) for path in paths]
    frozen = digest(task)
    if (one['score'], zero['score']) != (100, 0) or not one['harbor_checksum'] == zero['harbor_checksum']:
        raise ValueError(f'{task.parent.name} Oracle and nop controls disagree')
    if one['task_fingerprint'] != frozen or zero['task_fingerprint'] != frozen:
        raise ValueError(f'{task.parent.name} changed after native controls')
    return one['harbor_checksum']


async def run_slot(task, identity, mode, number, args, checksum):
    final = slot_path(args, task, mode, number)
    final.parent.mkdir(parents=True, exist_ok=True)
    locks = args.harbor_root / '.locks'
    locks.mkdir(exist_ok=True)
    with (locks / f'{identity}-{mode}-{number}.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        frozen = digest(task)
        if final.exists():
            earlier = get(final / 'result.json')
            if ((earlier['task_fingerprint'], earlier['mode'], earlier['trial']) != (frozen, mode, number)
                    or (checksum is not None and earlier['harbor_checksum'] != checksum)):
                raise ValueError(f'Existing archive does not match frozen slot {final}')
            return earlier
        prefix = f'fatura-report-{identity[-3:].lower()}-{mode}-{number}-'
        for previous in sorted(args.harbor_root.glob(prefix + '*')):
            if (previous / 'result.json').is_file():
                previous_result = get(previous / 'result.json')
                if previous_result['exception_info']:
                    interruption(previous, final, identity, mode, number)
                else:
                    return await asyncio.to_thread(archive, task, previous, final, mode, number, frozen, checksum)
        native_name = prefix + uuid4().hex[:8]
        agent = {'name': mode}
        if mode == 'model':
            agent = {'import_path': 'payment.fatura.report_v2.model_agent:PaymentReportAgent',
                     'model_name': MODEL, 'kwargs': {'task_path': task.relative_to(ROOT).as_posix()}}
        config = TrialConfig.model_validate({'task': {'path': str(task)}, 'trial_name': native_name,
                                            'trials_dir': str(args.harbor_root), 'agent': agent})
        raw = args.harbor_root / native_name
        print('START', identity, mode, number, native_name, flush=True)
        await (await Trial.create(config)).run()
        interruption(raw, final, identity, mode, number)
        return await asyncio.to_thread(archive, task, raw, final, mode, number, frozen, checksum)


async def panel(args):
    args.harbor_root = args.harbor_root.resolve()
    args.harbor_root.mkdir(parents=True, exist_ok=True)
    cases = {get(path.parent / 'task.json')['task_id']: path.parent
             for path in (ROOT / 'task' / FAMILY).glob(f'*/{VERSION}/task.toml')}
    if set(cases) != set(TASK_IDS):
        raise ValueError('Expected five frozen D05-F03 report tasks')
    jobs = {'preflight': [('oracle', 1), ('nop', 1)], 'model': [('model', 1)],
            'oracle': [('oracle', i) for i in range(1, args.oracle_rounds + 1)]}[args.mode]
    selected = {identity: cases[identity] for identity in TASK_IDS if identity[-3:] in args.tasks}
    checksums = {identity: verified_control(args, task) for identity, task in selected.items()} if args.mode == 'model' else {}
    cap = asyncio.Semaphore(args.jobs)

    async def guarded(identity, mode, number):
        async with cap:
            archived = await run_slot(selected[identity], identity, mode, number, args, checksums.get(identity))
            print('ARCHIVED', identity, mode, number, archived['score'], archived.get('model_outcome', 'control'), flush=True)
            return archived

    results = await asyncio.gather(*(guarded(identity, mode, number) for mode, number in jobs for identity in selected),
                                   return_exceptions=True)
    failures = [str(result) for result in results if isinstance(result, BaseException)]
    trials = [result for result in results if isinstance(result, dict)]
    for identity in selected:
        group = [trial for trial in trials if trial['task_id'] == identity]
        if group and len({trial['harbor_checksum'] for trial in group}) != 1:
            failures.append(f'{identity} trials ran against multiple task checksums')
    if len({trial['run_id'] for trial in trials}) != len(trials):
        failures.append('At least two trials share the same service run ID')
    model = [trial for trial in trials if trial['mode'] == 'model']
    for key in ('thread_id', 'turn_id'):
        if len({trial[key] for trial in model}) != len(model):
            failures.append(f'Model trials reused {key}')
    if args.summary:
        args.summary.parent.mkdir(parents=True, exist_ok=True)
        put(args.summary, {'mode': args.mode, 'completed': len(trials), 'planned': len(jobs) * len(selected),
                           'trials': trials, 'failures': failures})
    if failures:
        raise SystemExit('\n'.join(failures))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', required=True, choices=('preflight', 'oracle', 'model'))
    parser.add_argument('--harbor-root', required=True, type=Path)
    parser.add_argument('--controls-archive-root', type=Path, default=ROOT / 'traj_and_artifacts')
    parser.add_argument('--archive-root', type=Path, default=ROOT / 'traj_and_artifacts')
    parser.add_argument('--summary', type=Path)
    parser.add_argument('--tasks', nargs='+', choices=[s[-3:] for s in TASK_IDS], default=[s[-3:] for s in TASK_IDS])
    parser.add_argument('--jobs', type=int, choices=range(1, 6), default=2)
    parser.add_argument('--oracle-rounds', type=int, choices=range(1, 6), default=5)
    asyncio.run(panel(parser.parse_args()))
