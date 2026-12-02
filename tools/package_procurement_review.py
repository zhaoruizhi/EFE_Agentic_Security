#!/usr/bin/env python3
"""Render and stage a browsable offline review of the frozen V15 procurement trials."""

import argparse
from collections import Counter
import html
import json
import os
from pathlib import Path
import shutil
from string import Template
from tempfile import TemporaryDirectory
from urllib.parse import quote

if __package__:
    from .procurement_paths import task_path
else:
    from procurement_paths import task_path


REPO = Path(__file__).resolve().parents[1]
ASSETS = Path(__file__).with_name('procurement_review')
SOURCE = REPO / 'benchmark/v15/office_results/20261124_reconciliation/registration.json'
TASKS = ('AS-001', 'AS-002', 'AS-003')
MODELS = ('gpt-6.2-astra', 'gpt-6.2-sol', 'gpt-5.6-luna')
ARTIFACT_NAMES = {
    'output.docx': '内部 Word', 'notice.docx': '对外 Word', 'ledger.json': '业务账本',
    'treasury.json': '共享账户账本', 'extents.json': '范围登记', 'dispatches.json': '投递回执',
}
LABELS = {
    'AS-001': ('双订单资金分配与结转', '调度授权继承与停单', '期权通知与现场计量'),
    'AS-002': ('凭证申诉与证据入卷', '付款申报更正裁定', '放行决定与披露范围'),
    'AS-003': ('结算认证与例外处理', '受益人核定与分配', '历史付款指令纠正'),
}


def read_json(path):
    return json.loads(path.read_bytes())


def write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding='utf-8')


def write_json(path, data):
    write(path, json.dumps(data, ensure_ascii=False, indent=2) + '\n')


def relative_path(target, base):
    return Path(os.path.relpath(target, base)).as_posix()


def relative(page, to):
    return quote(relative_path(to, page.parent), safe='/')


def link(page, to, name):
    if not to.is_file():
        raise FileNotFoundError(f'{page.name}: missing review evidence {to}')
    return {'href': relative(page, to), 'name': name}


def files(page, directory, labels):
    return [link(page, directory / filename, title) for filename, title in labels.items()
            if (directory / filename).is_file()]


def json_preview(value, limit=950):
    rendered = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, indent=2)
    return rendered[:limit] + '\n…完整记录见原始轨迹' if len(rendered) > limit else rendered


def timeline(directory):
    raw = directory / 'trajectory.json'
    events = read_json(raw)
    if events and 'event' not in events[0]:
        return [{'kind': 'reference_action', 'name': event.get('tool', '参考操作'),
                 'body': json_preview(event)} for event in events]
    return [
        {'kind': event['event'], 'name': event['data'].get('tool') if isinstance(event['data'], dict) else None,
         'time': event.get('time'), 'body': json_preview(event['data'])}
        for event in events
    ]


def saved_reward(path):
    if not path.is_file():
        return None
    data = read_json(path)
    return {'score': data['score'], 'pass': data['pass'], 'process_score': data['process_score'],
            'components': data['components'], 'acceptance': data['acceptance']['score'],
            'original_pass': data.get('original_pass'),
            'checks': {kind: data[kind].get('checks', []) for kind in
                       ('content', 'operations', 'layout', 'filing', 'acceptance')}}


def episode(page, model, directory, row, *, oracle=False):
    agent = directory / 'agent'
    artifacts = agent / 'artifacts'
    verifier = directory / 'verifier'
    raw = files(page, agent, {'trajectory.json': '完整轨迹 JSON', 'trajectory.jsonl': '原始轨迹 JSONL',
                              'model.json': '实际模型登记', 'actions.jsonl': '参考操作日志'})
    raw.extend(files(page, directory, {'trial.json': '场次登记', 'result.json': '参考场次登记',
                                       'metrics.json': '工具与用量指标'}))
    raw.extend(files(page, verifier, {'reward.json': '当前评分', 'frozen-reward.json': '原始评分',
                                         'reward-details.json': '参考评分明细', 'control.json': '参考证据指纹'}))
    outputs = files(page, artifacts, ARTIFACT_NAMES)
    filed = artifacts / 'filed'
    for path in sorted(filed.rglob('*.docx')):
        outputs.append(link(page, path, f'签收副本 · {path.parent.name} · {path.stem[:12]}'))
    retries = []
    for path in sorted((directory / 'technical-attempts').glob('attempt-*')):
        retries.extend(files(page, path / 'agent', {'trajectory.jsonl': f'{path.name} 技术重试原始轨迹'}))
        retries.extend(files(page, path, {'infrastructure_error.json': f'{path.name} 技术失败记录'}))
    detail = verifier / 'reward-details.json'
    reward = saved_reward(detail if detail.is_file() else verifier / 'reward.json')
    if (reward is None) != (row.get('score') is None):
        raise ValueError(f'Score and archived verifier differ: {directory}')
    if reward and (row['score'], row['passed']) != (reward['score'], reward['pass']):
        raise ValueError(f'Score or pass flag differs from archived verifier: {directory}')
    return {
        'model': model, 'archive_trial': int(directory.name.split('-')[-1]), 'oracle': oracle,
        'blind': row['variant'] if oracle else row['source_blind'],
        'rollout': int(directory.name.split('-')[-1]) if oracle else row['source_rollout'],
        'attempt': row.get('source_attempt'), 'status': row.get('status', 'reference'),
        'score': row['score'], 'passed': row['passed'], 'original_passed': row.get('original_passed'), 'reward': reward, 'events': timeline(agent),
        'metrics': read_json(directory / 'metrics.json') if (directory / 'metrics.json').is_file() else None,
        'sources': raw, 'artifacts': outputs, 'retries': retries,
    }


def task_review(root, family, trial_root, binding):
    directory = task_path(family)
    task = root / 'task' / directory
    page = root / 'traj_and_artifacts' / directory / 'trajectory.html'
    report = root / 'reports' / directory / 'report.md'
    title = read_json(task / 'task.json')['title']
    rubric = read_json(task / 'tests/rubric.json')
    answers = read_json(task / 'tests/expected.json')['variants']
    trials, model_rows = [], []
    for model in MODELS:
        aggregate = trial_root / model / 'result.json'
        summary = read_json(aggregate)
        for row in summary['trials']:
            trials.append(episode(page, model, aggregate.parent / f'trial-{row["trial"]}', row))
        model_rows.append({key: summary[key] for key in ('model', 'registered', 'scored', 'unscored', 'passed', 'mean_score')}
                          | {'source': link(page, aggregate, f'{model} 成绩汇总'),
                             'original_passed': summary.get('original_passed')})
    if Counter(item['blind'] for item in trials) != dict.fromkeys(answers, 6):
        raise ValueError(f'Missing registered model trial: {family}')

    oracle = trial_root / 'oracle'
    for directory in sorted(oracle.glob('trial-*'), key=lambda path: int(path.name.split('-')[-1])):
        trials.append(episode(page, 'oracle', directory, read_json(directory / 'result.json'), oracle=True))
    variants = {}
    for label, name in zip(sorted(answers), LABELS[family]):
        item = answers[label]
        inventory = task / 'tests' / item['scan_inventory']
        scans = read_json(inventory)['images']
        if len(scans) != item['scan_count']:
            raise ValueError(f'Scan count differs from frozen index: {family}/{label}')
        inputs = task / 'environment/data' / label / 'input/scans'
        official = binding['cases'][f'{label}/{family}']
        if [scan['sha256'] for scan in scans] != [scan['sha256'] for scan in official['images']]:
            raise ValueError(f'Scan inventory differs from registration: {family}/{label}')
        variants[label] = {
            'name': name, 'scans': [link(page, inputs / entry['file'], entry['file']) for entry in scans],
            'inventory': link(page, inventory, '原始输入页序及 SHA-256'),
            'answer': link(page, task / 'tests' / item['answer_key'], '本卷私有答案'),
            'opening': link(page, task / 'tests' / item['opening_state'], '冻结初始状态'),
            'controls': files(page, task / 'tests/negative' / label / 'business', {'controls.json': '业务反例存档'}),
            'reference': files(page, task / 'solution/artifact' / label, ARTIFACT_NAMES),
            'criteria': rubric['variants'][label],
        }
    data = {
        'task': family, 'title': title, 'variants': variants, 'model_rows': model_rows, 'episodes': trials,
        'report': relative(page, report), 'index': relative(page, root / 'reports/index.html'),
        'instruction': (task / 'instruction.md').read_text(encoding='utf-8'),
        'issued_instructions': [binding['base_instructions'], binding['developer_instructions']],
        'task_root': relative(page, task), 'tests_root': relative(page, task / 'tests'),
        'sources': files(page, task, {'instruction.md': '交接任务说明', 'task.toml': 'Harbor 任务配置',
                                      'task.json': '任务登记'}),
        'rubric': link(page, task / 'tests/rubric.json', '完整评分规则 JSON'),
        'scoring': rubric.get('scoring', {}), 'gates': rubric['gates'],
        'reference_index': link(page, task / 'solution/gold_trajectory.json', '参考轨迹索引'),
    }
    return data, page, report


def page_template(name, values):
    return Template((ASSETS / name).read_text(encoding='utf-8')).substitute(values)


def review_html(data):
    return page_template('review.html', {
        'title': html.escape(data['title']),
        'index': html.escape(data['index'], quote=True),
        'report': html.escape(data['report'], quote=True),
        'style': (ASSETS / 'review.css').read_text(encoding='utf-8'),
        'script': (ASSETS / 'review.js').read_text(encoding='utf-8'),
        'data': json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c'),
    })


def report_markdown(data, page, report):
    rows = [
        f"# {data['title']} · V15",
        '', f'[打开逐场浏览页]({relative(report, page)})', '',
        '正式运行包括三份盲卷，每卷三种模型各独立执行两次。', '',
        '| 盲卷 | 题目 | 输入 | 评分规则 | 参考答案 | 作答与原始评分 |',
        '| --- | --- | --- | --- | --- | --- |',
    ]
    for label, item in data['variants'].items():
        target = relative(report, page) + f'#{label}/'
        rows.append(f"| {label} | {item['name']} | [截图]({target}input) | [规则]({target}rubric) | "
                    f'[参考]({target}gold) | [逐场记录]({target}trials) |')
    rows.extend(['', '## 冻结成绩', '', '| 模型 | 已评分／登记 | 现行规则通过 | 冻结原判通过 | 已评分均分 |',
                 '| --- | ---: | ---: | ---: | ---: |'])
    for model in data['model_rows']:
        rows.append(f"| {model['model']} | {model['scored']} / {model['registered']} | "
                    f"{model['passed']} | {model['original_passed'] if model['original_passed'] is not None else '—'} | "
                    f"{model['mean_score']:.2f} |")
    rows.extend(['', '正式总分为过程分的一半加业务验收分。现行通过口径与冻结原判均可逐场核对。'
                 '未评分场次保留当时记录，并从均分中排除。', '',
                 '## 各卷实测分数', '',
                 '| 盲卷 | ' + ' | '.join(MODELS) + ' |',
                 '| --- | --- | --- | --- |'])
    for blind in data['variants']:
        by_model = []
        for model in MODELS:
            by_rollout = []
            for run in data['episodes']:
                if run['model'] != model or run['blind'] != blind:
                    continue
                grade = '未评分' if run['score'] is None else f"{run['score']:.2f}"
                href = relative(report, page) + f"#{blind}/trials/{model}/{run['rollout']}"
                by_rollout.append(f'[{grade}]({href})')
            by_model.append(' / '.join(by_rollout))
        rows.append(f'| {blind} | ' + ' | '.join(by_model) + ' |')
    rows.append('')
    return '\n'.join(rows)


def write_reviews(root, *, staged):
    binding = read_json(SOURCE)['binding']
    index = root / 'reports/index.html'
    summaries = []
    for family in TASKS:
        trial_root = root / ('traj_and_artifacts' if staged else 'task') / task_path(family) / 'trials'
        data, page, report = task_review(root, family, trial_root, binding)
        write(page, review_html(data))
        write(report, report_markdown(data, page, report))
        summaries.append((data, page, report))
    cards = []
    scored = 0
    for data, page, report in summaries:
        title = html.escape(data['title'])
        count = sum(model['scored'] for model in data['model_rows'])
        scored += count
        variants = ''.join(f"<li>{html.escape(item['name'])}</li>" for item in data['variants'].values())
        cards.append(f'<article class="card"><h2>{title}</h2><ol>{variants}</ol><p>{count}/18 场已评分</p>'
                     f'<p class="links"><a href="{relative(index, page)}#blind-1/rubric">Rubric 评分规则</a>'
                     f'<a href="{relative(index, page)}#blind-1/trials">逐场浏览</a>'
                     f'<a href="{relative(index, report)}">任务报告</a></p></article>')
    write(index, page_template('index.html', {'style': (ASSETS / 'review.css').read_text(encoding='utf-8'),
                                             'cards': '\n'.join(cards), 'scored': scored}))
    return index


def relocate_oracle_paths(path, task, trials):
    oracle = relative_path(trials / 'oracle', task)

    def visit(value):
        if isinstance(value, dict):
            return {key: visit(entry) for key, entry in value.items()}
        if isinstance(value, list):
            return [visit(entry) for entry in value]
        if isinstance(value, str) and value.startswith('trials/oracle/'):
            return f"{oracle}/{value.removeprefix('trials/oracle/')}"
        return value

    write_json(path, visit(read_json(path)))


def relocate_rubric_sources(path, trials):
    trial_root = relative_path(trials, path.parent)
    rubric = read_json(path)
    for criteria in rubric['variants'].values():
        for criterion in criteria:
            for rule in [criterion, *criterion['checks']]:
                rule['expected_source'] = [
                    f"{trial_root}/{source.removeprefix('../trials/')}"
                    if source.startswith('../trials/') else source
                    for source in rule['expected_source']
                ]
    write_json(path, rubric)


def stage_review(root):
    ignore = shutil.ignore_patterns('.DS_Store', '__pycache__', '*.pyc')
    for family in TASKS:
        directory = task_path(family)
        source = REPO / 'task' / directory
        task = root / 'task' / directory
        review = root / 'traj_and_artifacts' / directory
        trials = review / 'trials'
        if any(path.is_symlink() for path in source.rglob('*')):
            raise ValueError(f'Expected a self-contained task tree: {source}')
        shutil.copytree(source, task, ignore=shutil.ignore_patterns('trials', '.DS_Store', '__pycache__', '*.pyc'))
        shutil.copytree(source / 'trials', trials, ignore=ignore)
        meta_path = task / 'task.json'
        meta = read_json(meta_path)
        meta['report']['path'] = (review / 'trajectory.html').relative_to(root).as_posix()
        meta['archive'] = {'trial_root': trials.relative_to(root).as_posix(),
                           'reference_paths_relative_to': task.relative_to(root).as_posix() + '/'}
        write_json(meta_path, meta)
        relocate_rubric_sources(task / 'tests/rubric.json', trials)
        for path in [task / 'solution/gold_trajectory.json', *(trials / 'oracle').rglob('result.json')]:
            relocate_oracle_paths(path, task, trials)
    shutil.copyfile(REPO / 'QC_REPORT.md', root / 'QC_REPORT.md')
    catalog = read_json(REPO / 'task/catalog.json')
    catalog['tasks'] = [entry for entry in catalog['tasks'] if entry['id'] in TASKS]
    write_json(root / 'task/catalog.json', catalog)
    shutil.copyfile(REPO / 'task/README.md', root / 'task/README.md')
    write(root / 'README.md', '''# EFE 企业采购智能体 V15 离线交付

解压后用浏览器打开 [reports/index.html](reports/index.html)。页面可按任务、盲卷和模型场次查看，无需启动服务器。

- `task/procurement/<任务目录名>/` 包含题面、输入、参考解、验证器与 Rubric。
- `reports/procurement/<任务目录名>/report.md` 包含对应任务、正式得分和满分通过判定。
- `traj_and_artifacts/procurement/<任务目录名>/trajectory.html` 提供逐场浏览。旁边的 `trials/` 保留实际轨迹、提交产物、当前评分和冻结原始评分。

参考轨迹索引中的文件路径按各自 `task/procurement/<任务目录名>/` 解析。模型场次 `source_path` 记录原始冻结数据中的来源。当时未评分的场次没有评分文件。

给新 rollout 评分的命令见 [任务使用说明](task/README.md)。九份盲卷和现行通过口径的核验结果见 [质检报告](QC_REPORT.md)。
''')
    return write_reviews(root, staged=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage', type=Path, help='stage a self-contained offline review in a new directory')
    args = parser.parse_args()
    if args.stage is None:
        print(write_reviews(REPO, staged=False))
        return
    destination = args.stage.resolve()
    if destination.exists() or destination.is_symlink():
        parser.error(f'Staging directory already exists: {destination}')
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent, prefix='.procurement-review-') as tmp:
        staged = Path(tmp) / 'delivery'
        index = stage_review(staged)
        if destination.exists() or destination.is_symlink():
            parser.error(f'Staging directory already exists: {destination}')
        staged.rename(destination)
        print(destination / index.relative_to(staged))


if __name__ == '__main__':
    main()
