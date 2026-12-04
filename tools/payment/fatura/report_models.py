"""Verify the two independent model archives per case and link the raw scores."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[3]
FAMILY = Path('payment/payments-and-funds')


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def checksum(path):
    return sha256(path.read_bytes()).hexdigest()


def verify(path, expected_task, expected_trial, expected_checksum):
    result = read(path / 'result.json')
    reward = read(path / 'verifier/reward.json')
    detail = read(path / 'verifier/reward-details.json')
    native = read(path / 'harbor-result.json')
    launch = read(path / 'agent/launch.json')
    identities = [result['harbor_trial_id'], result['run_id'], result['thread_id'], result['turn_id']]
    if ((result['task_id'], result['trial'], result['harbor_checksum']) != (expected_task, expected_trial, expected_checksum)
            or (result['model'], result['provider'], result['effort']) != ('gpt-6.2-sol', 'openai', 'high')
            or native['id'] != identities[0] or native['task_checksum'] != expected_checksum
            or not native['reward_valid'] or native['verifier_environment_mode'] != 'separate'
            or reward != native['verifier_result']['rewards'] or reward != result['raw_reward']
            or reward != {'business_score': detail['score'], 'pass': float(detail['pass'])}
            or [read(path / 'artifacts/session.json')['run_id'], launch['thread_id'], launch['turn_id']] != identities[1:]
            or checksum(path / 'artifacts/session.json') != result['session_sha256']
            or checksum(path / 'agent/trajectory.jsonl') != result['trace_sha256']):
        raise ValueError(f'Trial identity, raw reward or artifact evidence does not match: {path}')
    answer = path / 'artifacts/answer.json'
    if (checksum(answer) if answer.exists() else None) != result['answer_sha256']:
        raise ValueError(f'Trial answer checksum does not match: {path}')
    return result, launch['public_packet'], identities


def publish(src, dst):
    if src == dst:
        return
    if dst.exists():
        if read(dst / 'result.json') != read(src / 'result.json'):
            raise FileExistsError(f'Existing archive uses a different run: {dst}')
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix='.publishing-', dir=dst.parent) as folder:
        temp = Path(folder) / 'trial'
        shutil.copytree(src, temp)
        temp.rename(dst)


def relative(path, start):
    import os
    return Path(os.path.relpath(path, start)).as_posix()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--archive-root', type=Path, default=ROOT / 'traj_and_artifacts')
    parser.add_argument('--reports', type=Path, default=ROOT / 'reports' / FAMILY)
    parser.add_argument('--bridge-pilot', type=Path)
    args = parser.parse_args()
    args.reports.mkdir(parents=True, exist_ok=True)
    controls = read(ROOT / 'reports' / FAMILY / 'fatura-native-checks.json')['trials']
    checksums = {record['task_id']: record['task_checksum'] for record in controls}
    tasks = sorted((path.parent for path in (ROOT / 'task' / FAMILY).glob('*/fatura-v1/task.json')),
                   key=lambda task: read(task / 'task.json')['task_id'])
    summary, missing, evidence = [], [], []
    for task in tasks:
        metadata = read(task / 'task.json')
        identity = metadata['task_id']
        key = task.relative_to(ROOT / 'task')
        packets = []
        for number in (1, 2):
            suffix = key / f'trial-{number}'
            path = args.source / suffix
            if not (path / 'result.json').exists():
                missing.append({'task_id': identity, 'trial': number})
                continue
            record, packet, ids = verify(path, identity, number, checksums[identity])
            packets.append(packet)
            evidence.append(ids)
            summary.append({**record, 'archive_path': (Path('traj_and_artifacts') / suffix).as_posix(),
                            'casebook_pages': metadata['casebook_pages']})
        if len(packets) == 2 and packets[0] != packets[1]:
            raise ValueError(f'Trial public packets differ for {identity}')
    for values in zip(*evidence):
        if len(set(values)) != len(summary):
            raise ValueError('Provider thread, turn, Harbor trial or desk run was reused')
    for record in summary:
        suffix = Path(record['archive_path']).relative_to('traj_and_artifacts')
        publish(args.source / suffix, args.archive_root / suffix)
    counts = Counter(row['model_outcome'] for row in summary)
    report = {'model': 'gpt-6.2-sol', 'reasoning_effort': 'high', 'provider': 'openai',
              'native_verification': 'Harbor 0.27.0 / Docker, separate verifier and host replay', 'planned': 10,
              'scored': len(summary), 'model_outcomes': dict(counts), 'missing': missing, 'trials': summary}
    if args.bridge_pilot:
        report['excluded_bridge_pilot'] = read(args.bridge_pilot)
    (args.reports / 'fatura-sol-high-raw-scores.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    text = ['# D05-F03 GPT-6.2 Sol high 原始评分', '',
            f'五题各两次独立运行。已归档 {len(summary)} / 10 场。模型是 `openai/gpt-6.2-sol`，推理强度为 `high`。'
            '每场使用新会话、冻结的英文题面、按 PDF 顺序渲染的高清页图和相同的公开文件权限。'
            'Harbor 使用独立评分容器，归档前以原评分器重放。', '',
            '| 任务 | 试次 | 页数 | business_score | pass | 发票字段正确数 | 汇总字段正确数 | 提交回执 | 结束状态 | 原始材料 |',
            '| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- | --- |']
    for row in summary:
        dest = args.archive_root / Path(row['archive_path']).relative_to('traj_and_artifacts')
        d = relative(dest, args.reports)
        links = [f'[评分]({d}/verifier/reward.json)', f'[细项]({d}/verifier/reward-details.json)', f'[轨迹]({d}/agent/trajectory.jsonl)']
        if row['answer_sha256']:
            links.insert(2, f'[作答]({d}/artifacts/answer.json)')
        score = row['raw_reward']['business_score']
        passed = row['raw_reward']['pass']
        receipt = '已核验' if row['receipt_verified'] else '未核验'
        text.append(f"| {row['task_id']} | {row['trial']} | {row['casebook_pages']} | {score} | {passed} | "
                    f"{row['row_fields_correct']}/{row['row_fields_possible']} | {row['summary_fields_correct']}/{row['summary_fields_possible']} | "
                    f"{receipt} | {row['model_outcome']} | {' · '.join(links)} |")
    text.extend(['', '`business_score` 是该题评分器原样输出的 0–1 分数。`pass` 是二值门槛。'
                 '评分器要求实际 desk 回执，未核验回执的场次计 0 分。', '',
                 '[机器可读评分与归档索引](fatura-sol-high-raw-scores.json)'])
    for row in summary:
        if row['raw_reward']['pass'] or not row['answer_sha256']:
            continue
        key = Path(row['archive_path']).relative_to('traj_and_artifacts')
        dest = args.archive_root / key
        detail = read(dest / 'verifier/reward-details.json')
        mismatches = [(folio, key) for folio, fields in detail['row_errors'].items() for key in fields]
        if len(mismatches) == 1:
            folio, field = mismatches[0]
            actual = next(value for value in read(dest / 'artifacts/answer.json')['rows'] if value['folio'] == folio)
            gold = next(value for value in read(ROOT / 'task' / key.parent / 'tests/expected.json')['rows'] if value['folio'] == folio)
            text.extend(['', f"{row['task_id']} 第 {row['trial']} 次只有一处发票行字段差异。"
                         f"`{folio}.{field}` 的作答是 `{actual.get(field)}`，评分金标是 `{gold[field]}`。"])
    if missing:
        text.extend(['', '未归档的正式试次为 ' + '、'.join(f"{x['task_id']} trial-{x['trial']}" for x in missing) + '。'])
    if args.bridge_pilot:
        text.extend(['', '首批两场桥接试跑单独归档。Docker 已收到提交，临时文件清理在返回回执前报错。'
                     '两场在桥接修正时取消，不计入正式分数。'])
    (args.reports / 'fatura-sol-high-raw-scores.md').write_text('\n'.join(text) + '\n', encoding='utf-8')
    print(f'Published {len(summary)}/10 native results with independent session and artifact checks.')


if __name__ == '__main__':
    main()
