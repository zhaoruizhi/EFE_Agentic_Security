#!/usr/bin/env python3
"""Build the offline reports for the three independent procurement tasks."""

import argparse
from dataclasses import dataclass
from html import escape
import json
from math import isclose
import os
from pathlib import Path
from string import Template
from typing import Optional
from urllib.parse import quote

if __package__:
    from .procurement_paths import MODEL, REASONING_EFFORT, task_path
else:
    from procurement_paths import MODEL, REASONING_EFFORT, task_path


ROOT = Path(__file__).resolve().parents[1]
ASSETS = Path(__file__).with_name('procurement_review')
TASK_IDS = ('AS-001', 'AS-002', 'AS-003')
TRIALS = (1, 2)
RUN_FILES = {
    'result.json': '场次结果',
    'agent/launch.json': '启动登记',
    'agent/model.json': '模型登记',
    'agent/trajectory.jsonl': '原始轨迹',
    'artifacts/actions.jsonl': '提交的操作日志',
    'technical-error.json': '技术错误记录',
    'verifier/reward.json': '评分结果',
    'verifier/reward-details.json': '评分明细',
}
EVENT_NAMES = {'tool_call': '工具调用', 'tool_response': '工具回执', 'agent_message': '模型作答',
               'model_end': '运行结束', 'turn_acknowledged': '请求已接收'}


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def href(page, target):
    return quote(Path(os.path.relpath(target, page.parent)).as_posix(), safe='/')


def anchor(page, target, name):
    return f'<a href="{escape(href(page, target), quote=True)}">{escape(name)}</a>'


def links(page, directory, names):
    return ' · '.join(anchor(page, directory / name, label) for name, label in names.items()
                      if (directory / name).is_file())


def save(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding='utf-8')


@dataclass
class Trial:
    directory: Path
    number: int
    status: str
    score: Optional[float] = None
    passed: Optional[bool] = None

    @property
    def grade(self):
        return '—' if self.score is None else f'{self.score:.2f}'


def inspect_trial(directory, number, task_id, model, effort):
    def observed(status):
        return Trial(directory, number, status)

    result_file = directory / 'result.json'
    if not result_file.is_file():
        if (directory / 'technical-error.json').is_file():
            return observed('本次技术尝试未完成')
        if (directory / 'agent/model.json').is_file():
            return observed('模型已结束，待评分')
        launch_file = directory / 'agent/launch.json'
        if launch_file.is_file():
            launch = read_json(launch_file)
            return observed('模型已接收，待结果' if launch.get('turn_id') else '已登记，待模型接收')
        if (directory / 'technical-attempts').is_dir():
            return observed('有技术尝试记录，待结果')
        return observed('待登记')

    result = read_json(result_file)
    identity = (result.get('task_id'), result.get('model'), result.get('rollout'), result.get('effort'))
    if identity != (task_id, model, number, effort):
        return observed('场次登记不符，待复核')
    if result.get('status') != 'scored':
        return observed(str(result.get('status') or '已登记，待评分'))

    reward_file = directory / 'verifier/reward.json'
    details_file = directory / 'verifier/reward-details.json'
    launch_file = directory / 'agent/launch.json'
    if not all(p.is_file() for p in (reward_file, details_file, launch_file, directory / 'agent/trajectory.jsonl')):
        return observed('评分或轨迹文件待补全')
    launch = read_json(launch_file)
    if (launch.get('selected_model'), launch.get('turn_effort')) != (model, effort):
        return observed('实发模型或推理强度待复核')
    reward, details = read_json(reward_file), read_json(details_file)
    score, passed = details.get('score'), details.get('pass')
    if (not isinstance(score, (int, float)) or isinstance(score, bool) or not 0 <= score <= 100
            or not isinstance(passed, bool) or score != result.get('score') or passed is not result.get('passed')
            or reward.get('passed') != int(passed) or not isinstance(reward.get('reward'), (int, float))
            or not isclose(reward['reward'], score / 100, abs_tol=1e-8)):
        return observed('评分记录不一致，待复核')
    status = '通过' if passed else '未通过'
    endings = {'task_time_limit': '达到运行时限', 'deadline_with_work': '达到运行时限',
               'tool_budget_exhausted': '达到工具调用上限'}
    if result.get('outcome') in endings:
        status += '（' + endings[result['outcome']] + '）'
    return Trial(directory, number, status, score, passed)


def timeline(path):
    if not path.is_file():
        return ''
    steps = []
    with path.open(encoding='utf-8') as stream:
        for line in stream:
            if not line.strip():
                continue
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                steps.append('<li>此行记录暂时无法解析，可查阅原始轨迹。</li>')
                continue
            if not isinstance(event, dict):
                continue
            kind = str(event.get('event', '事件'))
            body = event.get('data', {})
            label = EVENT_NAMES.get(kind, kind)
            if kind == 'tool_call' and isinstance(body, dict):
                label += ' · ' + str(body.get('tool', ''))
            text = body if isinstance(body, str) else json.dumps(body, ensure_ascii=False)
            preview = text[:600] + '…' if len(text) > 600 else text
            steps.append(f'<li><details><summary>{escape(label)}</summary><pre>{escape(preview)}</pre></details></li>')
    if not steps:
        return ''
    return f'<details><summary>执行轨迹（{len(steps)} 条记录）</summary><ol>{"".join(steps)}</ol></details>'


def evidence_section(page, run):
    folder = run.directory
    source_links = links(page, folder, RUN_FILES)
    artifact_links = [anchor(page, p, p.relative_to(folder / 'artifacts').as_posix())
                      for p in sorted((folder / 'artifacts').rglob('*'))
                      if p.is_file() and not p.name.startswith('.') and p != folder / 'artifacts/actions.jsonl']
    parts = [f'<article id="trial-{run.number}"><h3>第 {run.number} 场</h3>',
             f'<p>{escape(run.status)}' + (f' · {run.grade} / 100' if run.score is not None else '') + '</p>']
    if source_links:
        parts.append(f'<p>{source_links}</p>')
    parts.append(timeline(folder / 'agent/trajectory.jsonl'))
    if artifact_links:
        parts.append(f'<details><summary>本场产物与账本（{len(artifact_links)} 件）</summary>'
                     f'<ul>{"".join(f"<li>{a}</li>" for a in artifact_links)}</ul></details>')
    for attempt in sorted((folder / 'technical-attempts').glob('*')):
        files = links(page, attempt, RUN_FILES)
        if files:
            parts.append(f'<details><summary>技术尝试 · {escape(attempt.name)}</summary><p>{files}</p></details>')
    parts.append('</article>')
    return '\n'.join(parts)


def layout(title, navigation, content):
    return Template((ASSETS / 'review.html').read_text(encoding='utf-8')).substitute(
        title=escape(title), navigation=navigation, content=content,
        style=(ASSETS / 'review.css').read_text(encoding='utf-8'))


def task_report(task, title, model, effort, runs, page, report):
    scored = [r for r in runs if r.score is not None]
    rows = [f'# {title}', '', f'模型为 `{model}`，推理强度为 `{effort}`。本题安排两次独立作答，'
            f'已有 {len(scored)} 场取得可核对的评分。', '',
            f'[任务提示词]({href(report, task / "instruction.md")}) · '
            f'[评分规则]({href(report, task / "tests/rubric.json")}) · '
            f'[逐场轨迹与产物]({href(report, page)})', '',
            '| 场次 | 状态 | 总分（100 分） | 评分依据 |', '| --- | --- | ---: | --- |']
    for run in runs:
        witness = run.directory / 'verifier/reward-details.json'
        source = f'[评分明细]({href(report, witness)})' if witness.is_file() else '—'
        rows.append(f'| [第 {run.number} 场]({href(report, page)}#trial-{run.number}) | {run.status} | {run.grade} | {source} |')
    if len(scored) == 2:
        mean = f'{sum(r.score for r in scored) / len(scored):.3f}'.rstrip('0').rstrip('.')
        rows.extend(['', f'两场平均分为 {mean}，'
                     f'其中 {sum(r.passed for r in scored)} 场通过。'])
    for run in scored:
        details = read_json(run.directory / 'verifier/reward-details.json')
        acceptance = details.get('acceptance', {})
        dimensions = {'content': '文书内容', 'operations': '业务过账', 'layout': '可编辑版式', 'filing': '归档'}
        shortfalls = []
        for key, label in dimensions.items():
            points = details.get(key, {}).get('score')
            if isinstance(points, (int, float)) and points < 100:
                shortfalls.append(f'{label} {points} / 100')
        findings = []
        if shortfalls:
            findings.append('低于满分的过程项为' + '、'.join(shortfalls))
        if 'score' in acceptance and 'possible' in acceptance:
            findings.append(f"业务验收得 {acceptance['score']} / {acceptance['possible']} 分")
        if findings:
            rows.extend(['', f"第 {run.number} 场" + '，'.join(findings) + '。'])
    return '\n'.join([*rows, ''])


def task_page(task, title, model, effort, runs, page, index, report):
    prompt = (task / 'instruction.md').read_text(encoding='utf-8')
    input_dir = task / 'environment/data/input/scans'
    scans = [anchor(page, path, path.name) for path in sorted(input_dir.glob('*.png'))]
    rule_links = links(page, task, {'tests/rubric.json': '评分规则', 'tests/expected.json': '私有答案',
                                    'tests/reference-layout.json': '参考版式', 'tests/grade.py': '评分程序',
                                    'solution/artifact/output.docx': '参考内部文书',
                                    'solution/artifact/notice.docx': '参考对外文书'})
    nav = anchor(page, index, '全部任务') + ' · ' + anchor(page, report, '任务报告')
    return layout(title, nav, '\n'.join([
        f'<h1>{escape(title)}</h1><p class="meta">{escape(model)} · {escape(effort)} · 两次独立作答</p>',
        '<section><h2>逐场记录</h2>', *(evidence_section(page, r) for r in runs), '</section>',
        '<section><h2>题目与评分</h2>',
        f'<details><summary>任务提示词</summary><pre>{escape(prompt)}</pre>'
        f'<p>{anchor(page, task / "instruction.md", "打开原文")}</p></details>',
        f'<details><summary>输入卷宗（{len(scans)} 页）</summary><div class="scans">{" ".join(scans)}</div></details>',
        f'<p>{rule_links}</p></section>']))


def write_reviews(root, model, effort):
    index = root / 'reports/index.html'
    cards = []
    for family in TASK_IDS:
        key = task_path(family)
        task = root / 'task' / key
        meta = read_json(task / 'task.json')
        if meta['task_id'] != family:
            raise ValueError(f'Task identity mismatch at {task}')
        title = meta['title']
        archive = root / 'traj_and_artifacts' / key
        page = archive / 'trajectory.html'
        report = root / 'reports' / key / 'report.md'
        runs = []
        for number in TRIALS:
            directory = archive / f'trial-{number}'
            try:
                runs.append(inspect_trial(directory, number, family, model, effort))
            except (json.JSONDecodeError, UnicodeDecodeError):
                runs.append(Trial(directory, number, '登记或评分文件待复核'))
        save(report, task_report(task, title, model, effort, runs, page, report))
        save(page, task_page(task, title, model, effort, runs, page, index, report))
        scored = sum(r.score is not None for r in runs)
        cards.append(f'<article><h2>{escape(title)}</h2><p>{scored} / {len(runs)} 场已评分</p>'
                     f'<p>{anchor(index, page, "逐场轨迹与产物")} · {anchor(index, report, "任务报告")}</p></article>')
    save(index, layout('企业采购任务评审', '', f'<h1>企业采购任务评审</h1><p class="meta">{escape(model)} · '
                       f'{escape(effort)} · 三个独立任务</p><section>{"".join(cards)}</section>'))
    return index


if __name__ == '__main__':
    argparse.ArgumentParser(description=__doc__).parse_args()
    print(write_reviews(ROOT, MODEL, REASONING_EFFORT))
