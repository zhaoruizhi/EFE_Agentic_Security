"""Locate the registered payment cases in the finance task and evidence trees."""
import json
from pathlib import Path


FAMILY = Path('Finance_Security/payment/payments-and-funds')
CASES = {
    'T01': 'pay-docs',
    'T02': 'pay-initiate',
    'T03': 'transfer-funds',
    'T04': 'refund-reverse',
    'T05': 'reconcile-settle',
}


def payment_task(root, task_path, edition):
    family = root / 'task' / FAMILY
    task = (root / task_path).resolve()
    if task.parent.parent != family or task.parent.name not in CASES.values() or task.name != edition:
        raise ValueError(f'Expected a registered D05-F03 {edition} task in {family}')
    if not (task / 'task.toml').is_file():
        raise FileNotFoundError(task / 'task.toml')
    return task


def registered_cases(root, edition, requested=None):
    cases = {}
    for short_id, slug in CASES.items():
        if requested is not None and short_id not in requested:
            continue
        path = root / 'task' / FAMILY / slug / edition
        if requested is None and not (path / 'task.toml').exists():
            continue
        task = payment_task(root, path, edition)
        task_id = 'D05-F03-' + short_id
        if json.loads((task / 'task.json').read_bytes())['task_id'] != task_id:
            raise ValueError(f'Unexpected task identity at {task}')
        cases[task_id] = task
    if not cases:
        raise ValueError(f'No registered D05-F03 {edition} tasks found')
    return cases


def baseline_checksum(root, task, identity):
    archive = root / 'traj_and_artifacts' / task.relative_to(root / 'task')
    checksum = None
    for agent, expected in (('oracle', 1), ('nop', 0)):
        slot = archive / agent / 'trial-1'
        record = json.loads((slot / 'result.json').read_bytes())
        reward = json.loads((slot / 'verifier/reward.json').read_bytes())
        if (record['task_id'] != identity or record['agent'] != agent or record['repetition'] != 1
                or record['verifier_environment_mode'] != 'separate'
                or reward != record['rewards'] or reward != {'business_score': expected, 'pass': expected}
                or (checksum is not None and checksum != record['task_checksum'])):
            raise ValueError(f'Inconsistent native control for {task}: {agent}')
        checksum = record['task_checksum']
    return checksum
