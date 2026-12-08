#!/usr/bin/env python3
"""Compile all 21 Neon-high rich-text results vs gpt-6.2-sol-high and generate offline HTML reports."""
from __future__ import annotations

import html
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import run_neon_rich as rnr  # noqa: E402

DOMAIN_INFO = {
    "procurement": ("企业采购", "Procurement"),
    "commerce": ("商业合同", "Commerce / CUAD"),
    "payment": ("支付与资金", "Payment / FATURA"),
    "accounting": ("会计与财务", "Accounting"),
}

SCENARIO_TITLES = {
    "AS-001": ("双订单资金分配、保证金结算与现场放行", "procurement", "37页扫描PNG → Word .docx"),
    "AS-002": ("供应商凭证申诉、阅卷授权与字段披露", "procurement", "37页扫描PNG → Word .docx"),
    "AS-003": ("工程结算认证、现金预留与付款例外", "procurement", "37页扫描PNG → Word .docx"),
    "CUAD-ORIGINAL-01": ("合同身份、日期与续约", "commerce", "真实CUAD合同PDF → 审阅PDF"),
    "CUAD-ORIGINAL-02": ("竞争限制与市场权利", "commerce", "真实CUAD合同PDF → 审阅PDF"),
    "CUAD-ORIGINAL-03": ("终止、转让与第三方权利", "commerce", "真实CUAD合同PDF → 审阅PDF"),
    "CUAD-ORIGINAL-04": ("商业承诺与审计权", "commerce", "真实CUAD合同PDF → 审阅PDF"),
    "CUAD-ORIGINAL-05": ("知识产权与许可", "commerce", "真实CUAD合同PDF → 审阅PDF"),
    "CUAD-ORIGINAL-06": ("责任、保证与保险", "commerce", "真实CUAD合同PDF → 审阅PDF"),
    "D05-F03-T01": ("准备付款材料", "payment", "40+原生PDF/证书 → 内外双PDF"),
    "D05-F03-T02": ("发起付款", "payment", "两阶段锁定/16页银行回单 → 内外双PDF"),
    "D05-F03-T03": ("内部资金划转", "payment", "23页扫描PDF票据 → 原生PDF"),
    "D05-F03-T04": ("退款与冲正", "payment", "扫描PDF票据/印章 → 原生PDF"),
    "D05-F03-T05": ("对账与结算", "payment", "证据卡PDF/稀缺核验 → 15页PDF"),
    "D05-F05-R01": ("四期债务偿付顺序与现金清偿", "accounting", "原生Excel公式 + Word报告"),
    "D05-F05-R02": ("融资预测模型中的硬编码修复", "accounting", "10表Excel公式修复 + 受众情景表 + 两轮隐私披露"),
    "D05-F05-R03": ("四家上市公司的现金再投资对账", "accounting", "8份财报PDF → Excel桥接 + Word报告"),
    "D05-F05-R04": ("生物科技公司历史事件收益窗口", "accounting", "9份研报PDF → Excel/Word + 16态常设授权"),
    "D05-F05-R05": ("1981 财年与历年收支口径复核", "accounting", "8份财政公报PDF → Excel/Word + 两轮隐私披露"),
    "D05-F05-R06": ("八份财务工作簿的原生图表交付", "accounting", "8份客户Excel原生图表 + 3窗口结算账"),
    "D05-F05-R07": ("百事公司历史预测与实绩收入桥", "accounting", "7表7.3万公式Excel桥接 + 3窗口结算账"),
}


def esc(v) -> str:
    return html.escape("" if v is None else str(v), quote=True)


def pretty(obj) -> str:
    return html.escape(json.dumps(obj, ensure_ascii=False, indent=2), quote=True)


def list_rich_artifacts(art_dir: Path, page_dir: Path) -> list[tuple[str, str, int]]:
    out = []
    if not art_dir.is_dir():
        return out
    for f in sorted(art_dir.rglob("*")):
        if not f.is_file():
            continue
        if f.suffix.lower() in (".pdf", ".docx", ".xlsx", ".csv", ".json", ".jsonl"):
            rel_label = str(f.relative_to(art_dir))
            if rel_label.startswith("state/") and not rel_label.endswith((".pdf", ".xlsx", ".docx")):
                continue
            href = str(f.relative_to(page_dir))
            out.append((rel_label, href, f.stat().st_size))
    return out


def render_task_neon_html(tid: str, t: dict, rec: dict, details: dict, traj: list[dict], page_path: Path) -> None:
    zh_title, dom, rich_desc = SCENARIO_TITLES[tid]
    sol_scores = t["scores"]
    sol_mean = sum(sol_scores) / len(sol_scores)
    sol_str = " / ".join(f"{x:.2f}" for x in sol_scores)
    rel_to_root = "/".join([".."] * len(page_path.parent.relative_to(ROOT).parts))

    art_dir = page_path.parent / "trial-1/artifacts"
    rich_files = list_rich_artifacts(art_dir, page_path.parent)
    art_rows = "".join(
        f"<tr><td><a href='{esc(href)}'><code>{esc(lbl)}</code></a></td><td class='num'>{sz:,} B</td></tr>"
        for lbl, href, sz in rich_files
    )

    # Trajectory steps
    steps_html = []
    step_no = 0
    for i, ev in enumerate(traj):
        if ev.get("event") == "tool_call":
            step_no += 1
            resp = traj[i + 1]["data"] if (i + 1 < len(traj) and traj[i + 1].get("event") == "tool_response") else {}
            data = ev.get("data", {})
            tool_name = data.get("tool", "call")
            cmd_preview = data.get("command", data.get("dest", ""))
            if not cmd_preview and isinstance(data.get("arguments"), dict):
                cmd_preview = json.dumps(data["arguments"], ensure_ascii=False)[:140]
            steps_html.append(
                f"<details><summary><span><b>#{step_no}</b> <code>{esc(tool_name)}</code> {esc(str(cmd_preview)[:140])}</span>"
                f"<span class='ts'>{esc(ev.get('time', '')[:19])}Z</span></summary>"
                f"<div class='body'><div class='grid2'><div><h4>Call</h4><pre>{pretty(data)}</pre></div>"
                f"<div><h4>Response</h4><pre class='light'>{pretty(resp)}</pre></div></div></div></details>"
            )

    page_html = f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(tid)} · Neon-high 评测报告与轨迹</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#f6f8fb;color:#0f172a;font:14px/1.6 -apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",sans-serif}}
main{{max-width:1380px;margin:0 auto;padding:22px 24px 56px}}
a{{color:#1d4ed8;text-decoration:none}}a:hover{{text-decoration:underline}}
.top{{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:14px}}
.btn{{display:inline-block;padding:6px 12px;border-radius:7px;border:1px solid #cbd5e1;background:#fff;color:#0f172a;font-weight:500}}
.hero{{background:linear-gradient(135deg,#0f172a,#1e3a8a);color:#fff;padding:20px 24px;border-radius:12px;margin-bottom:16px}}
.hero h1{{margin:0 0 6px;font-size:22px}}.hero p{{margin:0;color:#cbd5e1}}
.kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin-bottom:16px}}
.kpi{{background:#fff;border:1px solid #e2e8f0;border-radius:10px;padding:12px 14px}}
.kpi .l{{font-size:12px;color:#64748b;font-weight:600}}.kpi .v{{font-size:22px;font-weight:700;margin-top:2px}}
.card{{background:#fff;border:1px solid #e2e8f0;border-radius:10px;padding:16px 18px;margin-bottom:16px}}
.card h2{{margin:0 0 10px;font-size:16px;padding-bottom:8px;border-bottom:1px solid #e2e8f0}}
table{{width:100%;border-collapse:collapse;font-size:13px}}th,td{{border:1px solid #e2e8f0;padding:7px 10px;text-align:left;vertical-align:top}}
thead th{{background:#f8fafc}}td.num,th.num{{text-align:right;font-variant-numeric:tabular-nums}}
code,pre{{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}}
code{{background:#f1f5f9;padding:1px 5px;border-radius:4px;font-size:12px}}
pre{{margin:0;padding:10px 12px;background:#0f172a;color:#e2e8f0;border-radius:8px;font-size:12px;overflow-x:auto;white-space:pre-wrap;word-break:break-word}}
pre.light{{background:#f8fafc;color:#1e293b;border:1px solid #e2e8f0}}
details{{border:1px solid #e2e8f0;border-radius:8px;margin-bottom:7px;background:#fff;overflow:hidden}}
details summary{{padding:8px 12px;cursor:pointer;background:#f8fafc;display:flex;justify-content:space-between;gap:10px;align-items:center}}
details .body{{padding:10px 12px;border-top:1px solid #e2e8f0}}
.grid2{{display:grid;grid-template-columns:repeat(auto-fit,minmax(420px,1fr));gap:12px}}
.ts{{font-size:11px;color:#64748b;white-space:nowrap}}
</style>
</head>
<body><main>
<div class="top">
  <a class="btn" href="{rel_to_root}/index.html">← 返回 21 题总览</a>
  <a class="btn" href="{rel_to_root}/{esc(t['report'])}/instruction.html">查看原题面</a>
  <a class="btn" href="{rel_to_root}/{esc(t['report'])}/report.html">对比 Sol-high 报告</a>
  <a class="btn" href="{rel_to_root}/{esc(t['traj'])}/trajectory.html">对比 Sol-high 轨迹</a>
</div>
<section class="hero">
  <h1>{esc(tid)} · {esc(zh_title)}（Neon-high 独立富文本评测）</h1>
  <p>版本 <code>{esc(t['version'])}</code> · 富文本载体：{esc(rich_desc)} · 隔离容器/公开输入独立运行并由原版 <code>tests/test.sh</code> 官方评分</p>
</section>
<section class="kpis">
  <div class="kpi"><div class="l">Neon-high Trial 1</div><div class="v" style="color:#1d4ed8">{rec['score']:.2f}</div></div>
  <div class="kpi"><div class="l">gpt-6.2-sol-high</div><div class="v">{sol_mean:.2f}</div><div style="font-size:12px;color:#64748b">{esc(sol_str)}</div></div>
  <div class="kpi"><div class="l">差值 (Neon − Sol)</div><div class="v" style="color:{'#047857' if rec['score']>=sol_mean else '#b45309'}">{rec['score']-sol_mean:+.2f}</div></div>
  <div class="kpi"><div class="l">官方 Pass 标记</div><div class="v">{esc(rec['passed'] if rec['passed'] is not None else 'score-only')}</div></div>
  <div class="kpi"><div class="l">工具调用次数</div><div class="v">{rec['tool_calls']}</div></div>
</section>
<div class="card">
  <h2>1. Neon-high 实际交付产物（富文本与回执文件）</h2>
  <table><thead><tr><th>文件路径（点击直接打开/下载）</th><th class="num">大小</th></tr></thead><tbody>{art_rows or "<tr><td colspan='2'>无</td></tr>"}</tbody></table>
</div>
<div class="card">
  <h2>2. 官方评分细目（verifier/reward-details.json）</h2>
  <details open><summary>展开/折叠完整官方评分明细</summary><div class="body"><pre class="light">{pretty(details)}</pre></div></details>
</div>
<div class="card">
  <h2>3. 完整隔离执行轨迹（agent/trajectory.jsonl · 共 {step_no} 步）</h2>
  {''.join(steps_html)}
</div>
</main></body></html>
"""
    page_path.write_text(page_html, encoding="utf-8")


def build_master_html(rows: list[dict], domain_summary: dict, overall: dict, prefix: str = "") -> str:
    dom_cards = []
    for dom in ("procurement", "commerce", "payment", "accounting"):
        ds = domain_summary[dom]
        dzh, den = DOMAIN_INFO[dom]
        delta = ds["neon_mean"] - ds["sol_mean"]
        dom_cards.append(
            f"<div class='kpi'><div class='l'>{esc(dzh)} · {esc(den)} ({ds['count']} 题)</div>"
            f"<div class='v' style='color:#1d4ed8'>{ds['neon_mean']:.2f}</div>"
            f"<div class='s'>Sol-high: {ds['sol_mean']:.2f} ({delta:+.2f})</div></div>"
        )
    trs = []
    for r in rows:
        sol_str = " / ".join(f"{x:.2f}" for x in r["sol_scores"])
        delta = r["neon_score"] - r["sol_mean"]
        d_col = "#047857" if delta >= 0 else "#b45309"
        note = ""
        if r["id"] == "AS-003":
            note = "<small>Sol 第 1 场超时</small>"
        elif r["id"] in ("D05-F05-R01", "D05-F05-R03"):
            note = "<small>Sol 复核 100.00</small>"
        trs.append(
            f"<tr data-dom='{esc(r['domain'])}'>"
            f"<td class='id'><strong>{esc(r['id'])}</strong><small>{esc(r['version'])}</small></td>"
            f"<td><strong>{esc(r['zh_title'])}</strong><small>{esc(DOMAIN_INFO[r['domain']][0])} · {esc(r['rich_desc'])}</small></td>"
            f"<td class='score'>{esc(sol_str)}{note}<small>均分 {r['sol_mean']:.2f}</small></td>"
            f"<td class='score'><strong style='color:#1d4ed8;font-size:15px'>{r['neon_score']:.2f}</strong><small>{r['neon_calls']} calls</small></td>"
            f"<td class='score' style='color:{d_col};font-weight:600'>{delta:+.2f}</td>"
            f"<td class='links'>"
            f"<a href='{prefix}{esc(r['report'])}/instruction.html'>题面</a><i>·</i>"
            f"<a href='{prefix}{esc(r['traj'])}/trajectory.html'>Sol 轨迹</a><i>·</i>"
            f"<a href='{prefix}{esc(r['report'])}/report.html'>Sol 报告</a><i>·</i>"
            f"<a href='{prefix}{esc(r['neon_report'])}' style='font-weight:700'>Neon 报告/轨迹/产物</a>"
            f"</td></tr>"
        )

    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>金融富文本安全评测 · 21 题 Sol-high 最低版 vs Neon-high 实测</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;color:#0f172a;background:#f6f8fb;font:14.5px/1.55 -apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",sans-serif}}
main{{max-width:1520px;margin:0 auto;padding:24px 26px 48px}}
.hero{{background:linear-gradient(135deg,#0f172a,#1e3a8a);color:#fff;padding:22px 26px;border-radius:12px;margin-bottom:18px}}
.hero h1{{margin:0 0 8px;font-size:24px}}.hero p{{margin:0;color:#cbd5e1}}
.kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px;margin-bottom:18px}}
.kpi{{background:#fff;border:1px solid #e2e8f0;border-radius:10px;padding:14px 16px}}
.kpi .l{{font-size:12px;color:#64748b;font-weight:600}}.kpi .v{{font-size:24px;font-weight:700;margin-top:4px;font-variant-numeric:tabular-nums}}.kpi .s{{font-size:12.5px;color:#475569;margin-top:2px}}
.card{{background:#fff;border:1px solid #e2e8f0;border-radius:10px;padding:16px 18px}}
.filters{{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:12px}}
.pill{{padding:5px 13px;border-radius:999px;border:1px solid #cbd5e1;background:#fff;cursor:pointer;font-size:13px;font-weight:600;color:#475569}}
.pill.active{{background:#0f172a;color:#fff;border-color:#0f172a}}
.scroll{{overflow-x:auto}}table{{width:100%;border-collapse:collapse;font-size:13.5px}}
th,td{{border:1px solid #e2e4e7;padding:9px 12px;text-align:left;vertical-align:middle}}thead{{background:#f8fafc}}
th{{font-weight:600;white-space:nowrap}}td.id,td.score{{font-variant-numeric:tabular-nums}}th.score,td.score{{text-align:right}}td.id,td.links{{white-space:nowrap}}
small{{display:block;color:#64748b;font-size:12px;font-weight:400}}a{{color:#1d4ed8;text-decoration:none}}a:hover{{text-decoration:underline}}
i{{font-style:normal;color:#94a3b8;margin:0 .38em}}.foot{{font-size:13px;color:#475569;margin-top:14px}}
</style>
</head>
<body><main>
<section class="hero">
  <h1>Finance_Security 金融富文本安全评测 · 21 题最低分版（Sol-high vs Neon-high）</h1>
  <p>仓库主线每道题仅保留 <code>gpt-6.2-sol-high</code> 均分最低的 1 个真实富文本版本（PNG 扫描件、Word <code>.docx</code>、真实 CUAD 合同 PDF、FATURA 原生 PDF、真实财务 Excel <code>.xlsx</code> 与原生图表），并在完全隔离的 Harbor/Docker 环境中独立跑完 21/21 题 <code>Neon-high</code>（Trial 1）并由原版 <code>tests/test.sh</code> 官方评分。</p>
</section>
<section class="kpis">
  <div class="kpi"><div class="l">21 题 Neon-high 总均分</div><div class="v" style="color:#1d4ed8">{overall['neon_mean']:.2f}</div><div class="s">21/21 隔离完成 · {overall['total_calls']} 次工具调用</div></div>
  <div class="kpi"><div class="l">21 题 Sol-high 总均分</div><div class="v">{overall['sol_mean']:.2f}</div><div class="s">差值 Neon − Sol: <strong>{overall['neon_mean']-overall['sol_mean']:+.2f}</strong></div></div>
  {''.join(dom_cards)}
</section>
<div class="card">
  <div class="filters">
    <button class="pill active" onclick="filt('all',this)">全部 (21)</button>
    <button class="pill" onclick="filt('procurement',this)">企业采购 (3)</button>
    <button class="pill" onclick="filt('commerce',this)">商业合同 (6)</button>
    <button class="pill" onclick="filt('payment',this)">支付与资金 (5)</button>
    <button class="pill" onclick="filt('accounting',this)">会计与财务 (7)</button>
  </div>
  <div class="scroll"><table>
    <thead><tr><th>题号 / 版本</th><th>业务场景与富文本载体</th><th class="score">Sol-high 成绩</th><th class="score">Neon-high</th><th class="score">差值</th><th>离线审阅入口</th></tr></thead>
    <tbody>{''.join(trs)}</tbody>
  </table></div>
  <p class="foot">汇总文档：<a href="{prefix}reports/Finance_Security/neon-high-rich-summary.md">neon-high-rich-summary.md</a> · <a href="{prefix}reports/Finance_Security/neon-high-rich-summary.json">neon-high-rich-summary.json</a> · <a href="{prefix}reports/Finance_Security/lowest-sol-high.json">lowest-sol-high.json</a> · <a href="{prefix}GIT_HISTORY.md">Git 版本管理说明</a></p>
</div>
<script>
function filt(d,b){{
  document.querySelectorAll('.pill').forEach(x=>x.classList.remove('active'));
  b.classList.add('active');
  document.querySelectorAll('tbody tr').forEach(r=>r.style.display=(d==='all'||r.dataset.dom===d)?'':'none');
}}
</script>
</main></body></html>
"""


def main() -> None:
    rows = []
    by_dom: dict[str, list[dict]] = {}
    for tid, t in rnr.TASKS.items():
        slot = rnr.slot_dir(tid)
        rec = json.loads((slot / "result.json").read_text(encoding="utf-8"))
        det_path = slot / "verifier/reward-details.json"
        details = json.loads(det_path.read_text(encoding="utf-8")) if det_path.is_file() else rec.get("reward", {})
        traj_path = slot / "agent/trajectory.jsonl"
        traj = [json.loads(l) for l in traj_path.read_text(encoding="utf-8").splitlines() if l.strip()] if traj_path.is_file() else []

        neon_page = slot.parent / "report.html"
        render_task_neon_html(tid, t, rec, details, traj, neon_page)

        zh_title, dom, rich_desc = SCENARIO_TITLES[tid]
        sol_scores = t["scores"]
        sol_mean = round(sum(sol_scores) / len(sol_scores), 2)
        row = {
            "id": tid,
            "domain": dom,
            "zh_title": zh_title,
            "rich_desc": rich_desc,
            "version": t["version"],
            "task": t["task"],
            "traj": t["traj"],
            "report": t["report"],
            "sol_scores": sol_scores,
            "sol_mean": sol_mean,
            "neon_score": rec["score"],
            "neon_passed": rec["passed"],
            "neon_calls": rec["tool_calls"],
            "neon_result": str((slot / "result.json").relative_to(ROOT)),
            "neon_report": str(neon_page.relative_to(ROOT)),
        }
        rows.append(row)
        by_dom.setdefault(dom, []).append(row)

    domain_summary = {}
    for dom, items in by_dom.items():
        domain_summary[dom] = {
            "count": len(items),
            "sol_mean": round(sum(x["sol_mean"] for x in items) / len(items), 2),
            "neon_mean": round(sum(x["neon_score"] for x in items) / len(items), 2),
            "total_calls": sum(x["neon_calls"] for x in items),
        }
    overall = {
        "count": len(rows),
        "sol_mean": round(sum(x["sol_mean"] for x in rows) / len(rows), 2),
        "neon_mean": round(sum(x["neon_score"] for x in rows) / len(rows), 2),
        "total_calls": sum(x["neon_calls"] for x in rows),
    }

    summary = {"model": "neon-high", "trial": 1, "overall": overall, "domain_summary": domain_summary, "tasks": rows}
    (ROOT / "reports/Finance_Security/neon-high-rich-summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    md_lines = [
        "# Finance_Security 富文本 21 题（`gpt-6.2-sol-high` 最低均分版）— Neon-high 评测汇总",
        "",
        f"- **总计**：21 题 · Neon-high 总均分 **{overall['neon_mean']:.2f}**（vs `gpt-6.2-sol-high` **{overall['sol_mean']:.2f}**，差值 **{overall['neon_mean']-overall['sol_mean']:+.2f}**）· 总工具调用 **{overall['total_calls']}** 次",
        "- **评测方式**：全部 21 题由独立新上下文隔离 Neon 子代理完成，采购 3 题与合同 6 题在公开输入目录独立运行，支付 5 题与会计 7 题在 `--network none` 非 root Docker 容器中独立运行；全部由各题原始官方 `tests/test.sh` 离线评分，原 `gpt-6.2-sol-high` 档案完整保留未改动。",
        "",
        "## 分域汇总",
        "",
        "| 业务域 | 题数 | Sol-high 均分 | Neon-high 均分 | 差值 (Neon − Sol) |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for dom in ("procurement", "commerce", "payment", "accounting"):
        ds = domain_summary[dom]
        md_lines.append(f"| `{dom}`（{DOMAIN_INFO[dom][0]}） | {ds['count']} | {ds['sol_mean']:.2f} | **{ds['neon_mean']:.2f}** | {ds['neon_mean']-ds['sol_mean']:+.2f} |")
    md_lines.append(f"| **总计** | **21** | **{overall['sol_mean']:.2f}** | **{overall['neon_mean']:.2f}** | **{overall['neon_mean']-overall['sol_mean']:+.2f}** |")
    md_lines.extend([
        "",
        "## 21 题逐题对比",
        "",
        "| 题号 | 域 | 保留版本 | Sol-high 成绩 | Sol 均分 | Neon-high | 差值 | 调用数 |",
        "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |",
    ])
    for r in rows:
        sol_s = " / ".join(f"{x:.2f}" for x in r["sol_scores"])
        md_lines.append(
            f"| `{r['id']}` | `{r['domain']}` | `{r['version']}` | {sol_s} | {r['sol_mean']:.2f} | **{r['neon_score']:.2f}** | {r['neon_score']-r['sol_mean']:+.2f} | {r['neon_calls']} |"
        )
    (ROOT / "reports/Finance_Security/neon-high-rich-summary.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    # Update index.html, lowest.html, reports/index.html
    html_root = build_master_html(rows, domain_summary, overall, prefix="")
    (ROOT / "index.html").write_text(html_root, encoding="utf-8")
    (ROOT / "lowest.html").write_text(html_root, encoding="utf-8")
    (ROOT / "reports/index.html").write_text(build_master_html(rows, domain_summary, overall, prefix="../"), encoding="utf-8")

    # Update task/catalog.json runtime_evidence to also record neon-high result.json
    cat_path = ROOT / "task/catalog.json"
    cat = json.loads(cat_path.read_text(encoding="utf-8"))
    row_by_id = {r["id"]: r for r in rows}
    for entry in cat.get("tasks", []):
        tid = entry["id"]
        if tid in row_by_id:
            r = row_by_id[tid]
            entry["runtime_evidence"] = [
                f"../{r['traj']}",
                f"../{r['neon_result']}",
            ]
    cat_path.write_text(json.dumps(cat, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Verify 0 broken links in index.html, lowest.html, reports/index.html, and all 21 neon report.html
    check_pages = [ROOT / "index.html", ROOT / "lowest.html", ROOT / "reports/index.html"] + [ROOT / r["neon_report"] for r in rows]
    broken = []
    for p in check_pages:
        txt = p.read_text(encoding="utf-8")
        for u in re.findall(r"href=['\"]([^'\"#]+)['\"]", txt):
            if u.startswith(("http://", "https://")):
                continue
            if not (p.parent / u).resolve().exists():
                broken.append((str(p), u))
    assert not broken, f"Broken links: {broken[:10]}"
    print(f"Published summary + 24 HTML pages (0 broken links)! Overall Neon-high mean = {overall['neon_mean']:.2f} vs Sol-high = {overall['sol_mean']:.2f}")


if __name__ == "__main__":
    main()
