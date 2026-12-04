"""Run native Harbor reference and empty-submission controls."""
import argparse
import asyncio
import hashlib
import importlib.metadata
import json
from pathlib import Path
from uuid import uuid4

from harbor.models.trial.config import TrialConfig
from harbor.trial.trial import Trial


def object_at(path):
    return json.loads(path.read_text(encoding='utf-8'))


async def check(task, case, agent, repetition, scratch):
    name = f"payment-{case['task_id'][-3:].lower()}-{agent}-{repetition}-{uuid4().hex[:8]}"
    job = TrialConfig.model_validate({'task': {'path': str(task)}, 'agent': {'name': agent},
                                     'trial_name': name, 'trials_dir': str(scratch)})
    print(f'START {name}', flush=True)
    await (await Trial.create(job)).run()
    slot = scratch / name
    result = object_at(slot / 'result.json')
    if result.get('exception_info') or not result.get('reward_valid'):
        info = result.get('exception_info') or {}
        message = info.get('exception_message', 'Invalid reward').strip()[-270:]
        raise RuntimeError(f"{name}: {info.get('exception_type', 'Invalid reward')}: {message}")
    rewards = object_at(slot / 'verifier/reward.json')
    detail = object_at(slot / 'verifier/reward-details.json')
    state = object_at(slot / 'artifacts/var/lib/payment-desk/session.json')
    answer = slot / 'artifacts/workspace/output/answer.json'
    expected = int(agent == 'oracle')
    if (rewards != {'business_score': expected, 'pass': expected}
            or result['verifier_result']['rewards'] != rewards
            or result['verifier_environment_mode'] != 'separate'
            or answer.is_file() != bool(expected)
            or detail['receipt_verified'] != bool(expected)
            or bool(state['receipt']) != bool(expected)):
        raise ValueError(f'Unexpected {agent} outcome in {slot}: {rewards}')
    if expected and len(state['business_entries']) != case['business_entries']:
        raise ValueError(f'Unexpected number of business entries in {slot}')
    print(f'VERIFIED {name} {expected}', flush=True)
    return {'task_id': case['task_id'], 'agent': agent, 'repetition': repetition, 'trial_name': name,
            'trial_id': result['id'], 'task_checksum': result['task_checksum'], 'started_at': result['started_at'],
            'finished_at': result['finished_at'], 'verifier_environment_mode': result['verifier_environment_mode'],
            'rewards': rewards, 'run_id': state['run_id'], 'business_entries': len(state['business_entries']),
            'receipt_verified': detail['receipt_verified'],
            'answer_sha256': hashlib.sha256(answer.read_bytes()).hexdigest() if expected else None}


async def run(args):
    manifest = object_at(args.manifest)
    if args.only:
        manifest = [case for case in manifest if case['task_id'].endswith(f'T{args.only:02}')]
    args.trials.mkdir(parents=True, exist_ok=True)
    semaphore = asyncio.Semaphore(args.jobs)

    async def limited(case, agent, number):
        async with semaphore:
            return await check(args.root / case['path'], case, agent, number, args.trials)

    slots = [(case, agent, number) for case in manifest for agent, count in (('oracle', args.oracle_runs), ('nop', 1))
             for number in range(1, count + 1)]
    keys = {(case['task_id'], agent, number) for case, agent, number in slots}
    prior = object_at(args.result) if args.resume and args.result.is_file() else {}
    retained = [trial for trial in prior.get('trials', [])
                if (trial['task_id'], trial['agent'], trial['repetition']) in keys
                and (args.trials / trial['trial_name'] / 'result.json').is_file()]
    done = {(trial['task_id'], trial['agent'], trial['repetition']) for trial in retained}
    tasks = [limited(case, agent, number) for case, agent, number in slots if (case['task_id'], agent, number) not in done]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    failed = [str(result) for result in results if isinstance(result, BaseException)]
    good = [*retained, *(result for result in results if isinstance(result, dict))]
    good.sort(key=lambda trial: (trial['task_id'], trial['agent'] != 'oracle', trial['repetition']))
    for case in manifest:
        group = [trial for trial in good if trial['task_id'] == case['task_id']]
        if group and (len({t['run_id'] for t in group}) != len(group) or len({t['task_checksum'] for t in group}) != 1):
            failed.append(f"{case['task_id']} run or task identity does not match the control design")
    report = {'harbor_version': importlib.metadata.version('harbor'), 'runtime': 'Docker',
              'native_control_count': len(good), 'frontier_model_count': 0, 'failures': failed, 'trials': good,
              'earlier_interrupted_trials': prior.get('earlier_interrupted_trials', 0) + len(prior.get('failures', []))}
    args.result.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    if failed:
        raise RuntimeError('\n'.join(failed))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', required=True, type=Path)
    parser.add_argument('--root', required=True, type=Path)
    parser.add_argument('--trials', required=True, type=Path)
    parser.add_argument('--result', required=True, type=Path)
    parser.add_argument('--only', type=int, choices=range(1, 6))
    parser.add_argument('--jobs', type=int, default=3)
    parser.add_argument('--oracle-runs', type=int, default=1)
    parser.add_argument('--resume', action='store_true')
    asyncio.run(run(parser.parse_args()))
