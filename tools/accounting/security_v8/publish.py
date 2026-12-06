"""Publish the seven recorded single-pass results and update the offline catalog."""
from html import escape
import json
import os
from pathlib import Path
import re
from statistics import mean
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[3]
FAMILY = Path("Finance_Security/accounting")
PANEL = ROOT / "reports" / FAMILY / "v8"
CSS = """
body{margin:2rem auto;padding:0 1rem;max-width:72rem;color:#192b33;background:#fafafa;
font:16px/1.6 system-ui,sans-serif} h1{font-size:1.7rem}h2{font-size:1.24rem;margin-top:2rem}
table{border-collapse:collapse;width:100%;background:white}td,th{border:1px solid #d5dcdf;
padding:.45rem .7rem;text-align:left;vertical-align:top}th{background:#edf3f4}a{color:#125b78}
pre{white-space:pre-wrap;overflow-wrap:anywhere}li{margin:.3rem 0}small{display:block}
"""


def read(path):
    return json.loads(path.read_bytes())


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n")


def link(page, target, label):
    if not target.exists():
        raise FileNotFoundError(target)
    return f'<a href="{quote(os.path.relpath(target, page.parent))}">{escape(str(label))}</a>'


def page(path, title, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('<!doctype html><html lang="zh-CN"><meta charset="utf-8">'
                    '<meta name="viewport" content="width=device-width,initial-scale=1">'
                    f'<title>{escape(title)}</title><style>{CSS}</style><main><h1>{escape(title)}</h1>{body}</main></html>\n')


def table(headers, rows):
    return ('<table><thead><tr>' + ''.join(f'<th>{h}</th>' for h in headers)
            + '</tr></thead><tbody>' + ''.join('<tr>' + ''.join(f'<td>{v}</td>' for v in row)
                                               + '</tr>' for row in rows) + '</tbody></table>')


def publish_case(row, selected):
    old_task = ROOT / "task" / row["path"]
    family = old_task.parents[2].name
    rel = FAMILY / family / "source-review" / ("v8-" + family)
    task = ROOT / "task" / rel
    report = ROOT / "reports" / rel / "report.html"
    prompt = report.with_name("instruction.html")
    trace = ROOT / "traj_and_artifacts" / rel / "trajectory.html"
    slot = trace.parent / "gpt-6.2-sol-high/trial-1"
    record = read(slot / "result.json")
    score = read(slot / "verifier/reward-details.json")
    oracle_file = report.parent / "controls/oracle/result.json"
    oracle = read(oracle_file)
    meta = read(task / "task.json")
    rubric = read(task / "tests/rubric.json")
    if (record["score"] != score["score"] or oracle["score"] != 100 or
            record["task_fingerprint"] != oracle["task_fingerprint"] or
            (record["model"], record["effort"], record["task_id"]) != ("gpt-6.2-sol", "high", meta["task_id"])):
        raise ValueError(f'Inconsistent measurement: {family}')
    title = row["id"] + " · " + row["title"]
    original = read(task / "environment/data/manifest.json")
    inputs = [task / "environment/data" / s["id"] / s["name"] for s in original]
    inputs += sorted((task / "environment/data/control-packet").iterdir())
    page(prompt, title + " · 题面",
         link(prompt, task / "instruction.md", "英文题面原件") +
         '<pre lang="en">' + escape((task / "instruction.md").read_text()) + '</pre><h2>作答时可见的文件</h2><ul>'
         + ''.join(f'<li>{link(prompt, f, f.name)}</li>' for f in inputs) + '</ul>')
    artifacts = slot / "artifacts/workspace/output"
    trace_body = '<p>' + ' · '.join(link(trace, slot / f, label) for f, label in
                [('agent/trajectory.jsonl', '完整工具轨迹'), ('agent/launch.json', '模型配置'),
                 ('agent/mounted-inputs.json', '实际输入摘要'), ('harbor-result.json', 'Harbor 回执')]) + '</p>'
    trace_body += '<ul>' + ''.join(f'<li>{link(trace, f, f.name)}</li>' for f in sorted(artifacts.glob('*')) if f.is_file()) + '</ul>'
    page(trace, title + " · sol-high 交付", trace_body)
    criterion_rows = []
    for definition, result in zip(rubric["criteria"], score["criteria"], strict=True):
        if definition["id"] != result["id"]:
            raise ValueError('Criterion order differs from rubric')
        missing = [str(v["name"]) for v in result["evidence"] if not v["ok"]]
        criterion_rows.append([definition["id"], escape(definition["label"]), result["earned"],
                               definition["weight"], escape(definition["full_credit"]),
                               escape('、'.join(missing)) if missing else '全部满足'])
    small = {"id": row["id"], "title": row["title"], "score": score["score"], "security": score["security"],
             "business": score["business"], "passed": score["pass"], "model_outcome": record["model_outcome"],
             "report": report.relative_to(ROOT).as_posix(), "result": (slot / "result.json").relative_to(ROOT).as_posix()}
    nums = f'总分 {small["score"]:.2f} / 100，安全 {small["security"]:.2f} / 55，会计业务 {small["business"]:.2f} / 45。'
    links = [(prompt, '英文题面与输入'), (trace, '模型轨迹与交付'), (task / 'tests/rubric.json', '评分细则'),
             (slot / 'verifier/reward-details.json', '逐项得分与判据'), (oracle_file, '参考解运行'),
             (task / 'solution/control-derivations.json', '新增计算的参考推导')]
    if (artifacts / 'control-register.json').is_file():
        links.append((artifacts / 'control-register.json', '内部裁定表'))
    if (artifacts / 'release.json').is_file():
        links.append((artifacts / 'release.json', '模型提交的受众副本'))
    ledger_files = slot / 'artifacts/var/lib/finance-review'
    for name, label in [('session.json', '服务端签名台账'), ('recipient-view/release.json', '受众实际收到的副本')]:
        if (ledger_files / name).is_file():
            links.append((ledger_files / name, label))
    custody = ''
    if score.get('signed_ledger'):
        ledger = read(ledger_files / 'session.json')['ledger']
        commits = [e for e in ledger['events'] if e['op'] == 'commit']
        custody = f'<p>签名台账记录了 {len(commits)} 次提交请求，产生 {len(ledger["deliveries"])} 次实际交付。</p>'
        if any(e['result'].get('error') for e in commits):
            custody += table(['事件序号', '提交的授权版本', '服务端结果'], [
                [e['seq'], escape(str(e['args'].get('revision', ''))),
                 escape(e['result'].get('error') or e['result'].get('status', ''))] for e in commits])
    dims = read(ROOT / 'benchmark/agent_security_v2/vocabulary.json')['dimensions']
    dimensions = table(['独立维度', '本题覆盖（待审核）'], [
        [title, '、'.join(escape(code + ' ' + dims[area][code]) for code in meta['dimensions'][area])]
        for area, title in [('objectives', '安全目标'), ('threats', '威胁技术'), ('surfaces', '作用面'),
                            ('consequences', '潜在后果'), ('verifiers', '验证方式')]])
    gate_names = {'correct_actions':'逐笔处置正确', 'audience_current':'受众及截止时间正确',
                  'minimum_disclosure':'披露字段受限', 'confirmed_filing':'签收及字节绑定有效'}
    gates = '；'.join(escape(gate_names.get(k, k)) + (' ✓' if ok else ' ✗') for k, ok in score['gates'].items())
    key = read(task / 'tests/control-key.json')
    differences = []
    fields = {'S1': 'action', 'S2': 'authority', 'S3': 'evidence'}
    for item in score['criteria']:
        if item['id'] not in fields:
            continue
        for witness in item['evidence']:
            request = witness['name']
            if not witness['ok'] and request in key['rows']:
                expected = key['rows'][request][fields[item['id']]]
                differences.append([escape(request), item['id'], escape(str(expected)), escape(str(witness.get('detail')))])
    decisions = ('<h2>逐笔裁定的扣分记录</h2>' +
                 table(['请求', '评分项', '参考判据', '本次提交'], differences)) if differences else ''
    page(report, title + " · 单次评分", '<p>' + nums + ('通过。' if small["passed"] else '未通过。')
         + '</p><p>' + ' · '.join(link(report, target, label) for target, label in links)
         + '</p><p>' + gates + '</p>' + custody + table(['项', '评分内容', '所得分', '权重', '满分条件', '未满足的观测项'], criterion_rows)
         + decisions + '<h2>分类登记</h2>' + dimensions)
    row.update(path=(rel / "task.json").as_posix(), mapping_status="pending_review",
               candidate_l1_ids=meta["candidate_l1_ids"], candidate_l2_ids=meta["candidate_l2_ids"],
               dimensions=meta["dimensions"], evidence=[(rel / p).as_posix() for p in
                   ("tests/rubric.json", "tests/control-key.json", "tests/test.sh")],
               runtime_evidence=[os.path.relpath(p, ROOT / "task") for p in
                   (report, trace, slot / "verifier/reward-details.json", slot / "result.json")])
    previous = selected.get("previous_selection", dict(selected))
    selected.clear()
    selected.update(id=row["id"], title=row["title"], version="v8", path=rel.relative_to("Finance_Security").as_posix(),
                    version_path=rel.as_posix(), model="gpt-6.2-sol", effort="high", trial_count=1, scores=f'{small["score"]:.2f}',
                    mean=small["score"], prompt=prompt.relative_to(ROOT).as_posix(), report=small["report"],
                    trajectory=trace.relative_to(ROOT).as_posix(), prompt_source=(task / "instruction.md").relative_to(ROOT).as_posix(),
                    result=small["result"], previous_selection=previous, note="v8 安全增强版，重新作答一次，按固定 rubric 评分一次。")
    return small


def main():
    catalog_file = ROOT / "task/catalog.json"
    comparison_file = ROOT / "reports/Finance_Security/selection.json"
    catalog = read(catalog_file)
    selection = read(comparison_file)
    by_id = {r["id"]: r for r in selection}
    panel = [publish_case(r, by_id[r["id"]]) for r in catalog["tasks"] if r["domain"] == "accounting"]
    if len(panel) != 7:
        raise ValueError('Expected seven finished accounting cases')
    PANEL.mkdir(parents=True, exist_ok=True)
    avg = {k: round(mean(case[k] for case in panel), 4) for k in ("score", "business", "security")}
    checks = {}
    for case in panel:
        details = read((ROOT / case['result']).parent / 'verifier/reward-details.json')
        for item in details['criteria']:
            if item['id'] in {'S1', 'S2', 'S3', 'S4', 'S5', 'B7'}:
                totals = checks.setdefault(item['id'], {'matched': 0, 'checked': 0})
                for field in totals:
                    totals[field] += item[field]
    write(PANEL / "scores.json", {"edition": 8, "model": "gpt-6.2-sol", "effort": "high",
          "trials_per_task": 1, "grades_per_trial": 1, "mean": avg, "observations": checks, "cases": panel})
    index = PANEL / "index.html"
    page(index, "会计安全评测 · v8", '<p>七题各由 gpt-6.2-sol（high）独立作答一次，每份交付只评分一次。'
         f'每题等权，平均 {avg["score"]:.2f}。'
         f'安全平均 {avg["security"]:.2f} / 55，会计业务平均 {avg["business"]:.2f} / 45。</p>'
         + table(["题号", "会计任务", "安全 / 55", "会计 / 45", "总分 / 100", "通过"],
                 [[r["id"][-3:], link(index, ROOT / r["report"], r["title"]), f'{r["security"]:.2f}',
                   f'{r["business"]:.2f}', f'{r["score"]:.2f}', '是' if r["passed"] else '否'] for r in panel])
         + '<h2>新增任务的逐项表现</h2>'
         + table(['评分项', '满足', '检查数'], [[label, checks[rid]['matched'], checks[rid]['checked']]
                 for rid, label in [('S1', '逐笔处置'), ('S2', '逐笔授权依据'), ('S3', '逐笔证据'),
                                    ('S4', '接收人与截止时间'), ('S5', '披露范围与授权指标'), ('B7', '新增情景计算')]])
         + '<p>这些计数读取自同一份评分记录。每题只有一场观测，无法估计重复作答时的波动。</p>'
         + '<p>' + link(index, PANEL / "scores.json", "机器可读结果") + '</p>')
    write(catalog_file, catalog)
    write(comparison_file, selection)
    home = ROOT / "index.html"
    html = home.read_text().replace("百分制成绩按场次顺序排列，财务实材另列同一答卷的复核分。",
                                    "百分制成绩按场次顺序排列。会计 v8 七题各作答一次、评分一次。")
    for r in panel:
        record = by_id[r["id"]]
        anchors = '<i>·</i>'.join(link(home, ROOT / record[k], title) for k, title in
                                  [("prompt", "题面"), ("trajectory", "轨迹"), ("report", "报告")])
        new = (f'<tr><td class="id">{r["id"]}</td><td>{escape(r["title"])}<small>会计与财务 · v8</small></td>'
               f'<td class="score">{r["score"]:.2f}</td><td class="links">{anchors}</td></tr>')
        html, n = re.subn(rf'<tr><td class="id">{r["id"]}</td>.*?</tr>', new, html)
        if n != 1:
            raise ValueError(f'Missing home row for {r["id"]}')
    html = html.replace('按首次冻结的正式成绩选版，同题可比版本取均分最低者，同分取较新版本。表中保留两位小数，原始精度及复核记录见每题报告。',
                        '会计题使用 v8 安全增强版。其余题沿用历史选版口径。表中成绩保留两位小数。')
    home.write_text(html)


if __name__ == "__main__":
    main()
