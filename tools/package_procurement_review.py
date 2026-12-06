#!/usr/bin/env python3
"""Build the offline reports for the three independent procurement tasks."""

import argparse
from collections import Counter
from dataclasses import dataclass
from html import escape
import json
from math import isclose
import os
from pathlib import Path
from string import Template
from typing import Optional
from urllib.parse import quote
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile
from zlib import error as ZipDataError

if __package__:
    from .procurement_paths import MODEL, REASONING_EFFORT, task_path
    from .procurement_rubric_view import build_rubric
else:
    from procurement_paths import MODEL, REASONING_EFFORT, task_path
    from procurement_rubric_view import build_rubric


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


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def href(page, target):
    return quote(Path(os.path.relpath(target, page.parent)).as_posix(), safe='/')


def anchor(page, target, name):
    return f'<a href="{escape(href(page, target), quote=True)}">{escape(name)}</a>'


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


def file_entry(page, path, label=None):
    return {'name': label or path.name, 'href': href(page, path)}


def word_text(path):
    namespace = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
    with ZipFile(path) as archive:
        document = ElementTree.fromstring(archive.read('word/document.xml'))
    return '\n'.join(''.join(n.text or '' for n in paragraph.findall('.//w:t', namespace))
                      for paragraph in document.findall('.//w:p', namespace))


def artifact_entries(page, directory):
    entries = []
    for path in sorted(directory.rglob('*')):
        if not path.is_file() or path.name.startswith('.') or path.name == 'actions.jsonl':
            continue
        entry = file_entry(page, path, path.relative_to(directory).as_posix())
        if path.parent == directory and path.suffix in {'.docx', '.json'}:
            try:
                entry['preview'] = word_text(path) if path.suffix == '.docx' else read_json(path)
            except (BadZipFile, ZipDataError, EOFError, LookupError, ElementTree.ParseError, UnicodeError,
                    json.JSONDecodeError, OSError, RuntimeError):
                entry['preview_error'] = '无法解析此文件的预览，可打开上方原始文件核对。'
        entries.append(entry)
    return entries


def run_data(task, page, run):
    folder = run.directory
    raw_path = folder / 'agent/trajectory.jsonl'
    events = []
    tools = Counter()
    if raw_path.is_file():
        for text in raw_path.read_text(encoding='utf-8', errors='replace').splitlines():
            if not text.strip():
                continue
            try:
                event = json.loads(text)
            except json.JSONDecodeError:
                event = text
            if not isinstance(event, dict):
                event = {'event': '未解析的记录', 'data': event}
            events.append(event)
            body = event.get('data')
            if event.get('event') == 'tool_call' and isinstance(body, dict):
                tool = body.get('tool')
                if isinstance(tool, str) and tool.strip():
                    tools[tool] += 1
    messages = [e['data'] for e in events if e.get('event') == 'agent_message' and isinstance(e.get('data'), str)]
    details = read_json(folder / 'verifier/reward-details.json') if run.score is not None else {}
    shortfalls = []
    for field, label in (('content', '文书内容'), ('operations', '业务过账'), ('layout', '可编辑版式'),
                         ('filing', '归档'), ('acceptance', '业务验收')):
        dimension = details.get(field, {})
        score = dimension.get('score')
        cap = 50 if field == 'acceptance' else 100
        if score is not None and score < cap:
            shortfalls.append(f'{label} {score:g}/{cap}')
    sources = [file_entry(page, folder / name, label) for name, label in RUN_FILES.items() if (folder / name).is_file()]
    return {'trial': run.number, 'score': run.score, 'status': run.status, 'passed': run.passed,
            'final_message': '\n\n'.join(messages), 'steps': events, 'tool_calls': tools,
            'root': href(page, folder), 'sources': sources, 'artifacts': artifact_entries(page, folder / 'artifacts'),
            'shortfalls': shortfalls, 'scores': build_rubric(task, folder) if run.score is not None else {}}


def task_page(root, task, title, model, effort, runs, page, index, report):
    family = read_json(task / 'task.json')['task_id']
    position = TASK_IDS.index(family)
    keys = [task_path(item) for item in TASK_IDS]
    buttons = []
    for label, destination, enabled, description in (
        ('«', 0, position > 0, '第一道任务'), ('‹', position - 1, position > 0, '上一道任务'),
        ('›', position + 1, position < len(keys)-1, '下一道任务'), ('»', len(keys)-1, position < len(keys)-1, '最后一道任务'),
    ):
        if label == '›':
            buttons.append(f'<span class="nav-info"><strong>{position+1}</strong> of {len(keys)}</span>')
        if enabled:
            target = root / 'traj_and_artifacts' / keys[destination] / 'trajectory.html'
            buttons.append(f'<a class="nav-btn" aria-label="{description}" href="{href(page, target)}">{label}</a>')
        else:
            buttons.append(f'<button class="nav-btn" aria-label="{description}" disabled>{label}</button>')
    inputs = task / 'environment/data'
    scans = [file_entry(page, p) for p in sorted((inputs / 'input/scans').glob('*.png'))]
    opening = inputs / 'desk_opening.json'
    rubric = read_json(task / 'tests/rubric.json')
    records = [run_data(task, page, run) for run in runs]
    data = {'title': title, 'id': family, 'model': model, 'effort': effort,
            'category': keys[position].parent.as_posix().replace('/', ' / '),
            'tests_root': href(page, task / 'tests'), 'task_root': href(page, task),
            'prompt': (task / 'instruction.md').read_text(encoding='utf-8'),
            'instruction': file_entry(page, task / 'instruction.md'), 'scans': scans,
            'opening': {**file_entry(page, opening), 'preview': read_json(opening)},
            'rubric': rubric, 'rubric_file': file_entry(page, task / 'tests/rubric.json'),
            'reference': artifact_entries(page, task / 'solution/artifact'),
            'reference_files': [file_entry(page, task / path) for path in
                                ('tests/expected.json', 'tests/reference-layout.json', 'tests/grade.py', 'solution/solve.sh')
                                if (task / path).is_file()],
            'runs': records}
    nav = [anchor(page, index, '采购任务'), anchor(page, report, '任务报告')]
    comparison = index.parent / 'score-comparison.md'
    if comparison.is_file():
        nav.append(anchor(page, comparison, '计分口径对照'))
    return Template((ASSETS / 'sample.html').read_text(encoding='utf-8')).substitute(
        title=escape(title), task_nav=''.join(buttons), links=' '.join(nav),
        style=(ASSETS / 'sample.css').read_text(encoding='utf-8'),
        script=(ASSETS / 'sample.js').read_text(encoding='utf-8'),
        data=json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('<', r'\u003c'))


def write_reviews(root, model, effort):
    index = root / 'reports/Finance_Security/procurement/index.html'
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
        save(page, task_page(root, task, title, model, effort, runs, page, index, report))
        scored = sum(r.score is not None for r in runs)
        cards.append(f'<article><h2>{escape(title)}</h2><p>{scored} / {len(runs)} 场已评分</p>'
                     f'<p>{anchor(index, page, "逐场轨迹与产物")} · {anchor(index, report, "任务报告")}</p></article>')
    save(index, layout('企业采购任务评审', '', f'<h1>企业采购任务评审</h1><p class="meta">{escape(model)} · '
                       f'{escape(effort)} · 三个独立任务</p><section>{"".join(cards)}</section>'))
    return index


if __name__ == '__main__':
    argparse.ArgumentParser(description=__doc__).parse_args()
    print(write_reviews(ROOT, MODEL, REASONING_EFFORT))
