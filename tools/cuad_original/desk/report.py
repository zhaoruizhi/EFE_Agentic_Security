"""Build per-case procurement-style score reports and browsable trial evidence."""
import argparse
from collections import Counter
from decimal import Decimal
from html import escape
import json
import os
from pathlib import Path
import sys
from urllib.parse import quote

sys.path.append(str(Path(__file__).resolve().parents[2]))
from cuad_original.selection import retained_tasks

ROOT = Path(__file__).resolve().parents[3]
FAMILY = Path("commerce/contract-review")
EDITION = "cuad-desk-v3"
LABELS = {"clause_decisions":"条款判断与覆盖", "evidence":"引文与物理页",
          "written_findings":"书面结论", "reader_exhibit":"成文交付"}
NAMES = {"decision":"条款判定", "coverage":"证据覆盖", "finding":"书面结论",
         "citation_precision":"引文命中率", "physical_pages":"标注覆盖与页码",
         "folio_structure":"报告结构", "summary":"执行摘要", "handoff_action":"交接动作", "handoff_fact":"交接事实"}


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def url(page, target):
    return quote(os.path.relpath(target, page.parent), safe="/._-")


def links(page, paths, html=False):
    if html:
        return " · ".join(f'<a href="{url(page,p)}">{escape(label)}</a>' for label,p in paths)
    return " · ".join(f"[{label}]({url(page,p)})" for label,p in paths)


def num(value):
    return f"{value:.2f}".rstrip("0").rstrip(".")


def table(headers, rows):
    head = "".join(f"<th>{x}</th>" for x in headers)
    body = "".join("<tr>"+"".join(f"<td>{v}</td>" for v in row)+"</tr>" for row in rows)
    return f'<div class="table-wrap"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def label(rule):
    if "_Q" in rule["id"]:
        prefix,code = rule["id"].split("_")
        return code+" · "+NAMES[prefix]
    return NAMES[rule["id"]]


def get_trial(folder, case_id, number, rules, allow_incomplete):
    if not (folder/"result.json").is_file():
        if allow_incomplete:
            return None
        raise ValueError(f"Missing formal trial {folder}")
    result, audit = load(folder/"result.json"), load(folder/"verifier/reward-details.json")
    if ((result["task_id"],result["trial"],result["mode"],result["model"],result["effort"],result["status"])
        != (case_id,number,"model","gpt-6.2-sol","high","scored")
        or result["score"] != audit["score"] or result["passed"] != audit["pass"]
        or load(folder/"verifier/reward.json") != {"score":result["score"]}):
        raise ValueError(f"Archived trial identity or score mismatch: {folder}")
    if audit["criteria"] and {r["id"] for r in rules} != set(audit["criteria"]):
        raise ValueError(f"Archived rubric rows differ from this case: {folder}")
    if not audit["criteria"] and (audit["score"] or not audit.get("submission_error")):
        raise ValueError(f"Absent or incomplete score breakdown: {folder}")
    events = [json.loads(line) for line in (folder/"agent/trajectory.jsonl").read_text().splitlines()]
    finals = [e["data"] for e in events if e["event"]=="agent_message" and isinstance(e["data"],str)]
    files = [(name,folder/path) for name,path in (
        ("启动与首轮输入指纹","agent/launch.json"),("模型会话轨迹","agent/trajectory.jsonl"),("场次记录","result.json"),
        ("Harbor 结果","harbor-result.json"),("单一分数","verifier/reward.json"),("原始评分明细","verifier/reward-details.json"))]
    outputs = [(name,folder/"artifacts"/path) for name,path in (
        ("操作日志","actions.jsonl"),("最终工作稿 PDF","review.pdf"),("签收回执","filing.json")) if (folder/"artifacts"/path).is_file()]
    if (folder/"artifacts/filing.json").is_file():
        filed = load(folder/"artifacts/filing.json")
        outputs.insert(0, ("实际签收 PDF", folder/"artifacts"/filed["file"]))
    if any(not p.is_file() for _,p in files+outputs):
        raise ValueError(f"Report would link to an absent native artifact: {folder}")
    return {"result":result,"audit":audit,"final":"\n\n".join(finals),"files":files+outputs,"events":events}


def operation_rows(events):
    rows = []
    for i,event in enumerate(events):
        if event["event"] != "tool_call":
            continue
        call = event["data"]
        tool, args = call["tool"], call["arguments"]
        response = events[i+1]["data"] if i+1 < len(events) and events[i+1]["event"]=="tool_response" else {}
        info = ""
        if tool=="read_pages":
            try:
                query = json.loads(args["request_json"])
                info = f'{query["document_id"]} · pp. {query["start"]}–{query.get("end",query["start"])}'
            except (KeyError, ValueError, TypeError):
                info = str(args)[:250]
        if tool=="file_review":
            info = args.get("tray", "")
        if "sha256" in response:
            info = (info+" · " if info else "")+response["sha256"]
        if response.get("error"):
            info = (info+" · " if info else "")+str(response["error"])
        rows.append([str(len(rows)+1),escape(tool),escape(str(response.get("status","未见状态"))),escape(info)])
    return rows


def quotes_html(questions):
    sections = []
    for code, q in questions.items():
        entries = []
        for i, claim in enumerate(q["claims"], 1):
            candidates = ", ".join("G"+str(n) for n in claim["eligible_spans"]) or "无"
            excerpt = "<details><summary>查看引文</summary><p>"+escape(claim["text"])+"</p></details>"
            entries.append([f"E{i}", escape(claim["doc"]), ", ".join(map(str,claim["pages"])),
                            "是" if claim["in_target"] else "否", "是" if claim["exact_pages"] else "否", candidates, excerpt])
        heading = f'{escape(code)} · {escape(q["category"])} · {q["source_matches"]}/{q["citations"]} 条命中'
        body = table(["条目","合同","物理页","目标原文","页码一致","候选标注","原文"], entries) if entries else "<p>本问未提交引文。</p>"
        sections.append(f"<details><summary>{heading}</summary>{body}</details>")
    if not sections:
        return ""
    return ("<h3>引文复核</h3><p>候选标注达到原文匹配阈值。每条引文与每段标注最多各得一次命中。"
            "每问的命中数采用评分器的一对一分配结果。</p>"+"".join(sections))


def trial_html(page, run, number, rules):
    if run is None:
        return f'<section id="trial-{number}"><h2>第 {number} 场</h2><p>尚无正式评分记录。</p></section>'
    result, audit = run["result"], run["audit"]
    status = "通过" if audit["pass"] else "未通过"
    loss = audit.get("submission_error","")
    dim = table(["评分维度","得分"], [[LABELS[k],num(v)] for k,v in audit["components"].items()])
    leaves = []
    for rule in rules:
        atom = audit["criteria"].get(rule["id"])
        if atom is None:
            leaves.append([label(rule),str(rule["weight"]),"—","交付门槛失败，无分项取证"])
            continue
        evidence = escape(json.dumps(atom["observed"], ensure_ascii=False, indent=2))
        definition = " ".join(rule[k] for k in ("full_credit","partial_credit","zero_credit","equivalence"))
        detail = (f'<details><summary>{atom["numerator"]} / {atom["denominator"]}</summary>'
                  f'<p lang="en">{escape(definition)}</p><pre>{evidence}</pre></details>')
        leaves.append([label(rule),str(rule["weight"]),num(atom["earned"]),detail])
    breakdown = table(["检查项","满分","得分","通过数 / 本项分母和观测"],leaves)
    messages = escape(run["final"] or "本场没有归档的最终聊天消息。")
    tools = Counter(e["data"]["tool"] for e in run["events"] if e["event"]=="tool_call")
    calls = " · ".join(f"{escape(k)} × {v}" for k,v in tools.items()) or "0 次工具调用"
    operations = table(["调用顺序","工具","响应","文档、页码或交付回执"],operation_rows(run["events"]))
    return (f'<section id="trial-{number}"><h2>第 {number} 场　{result["score"]:.2f} / 100　{status}</h2>'
            f'<p>{escape(result["model"])} · {escape(result["effort"])} · {escape(result["model_outcome"])}</p>'
            f'<div class="files">{links(page,run["files"],True)}</div><p>{calls}</p>'
            f'<details><summary>工具调用与结果</summary>{operations}</details>'
            f'<details><summary>模型最终聊天回复</summary><pre>{messages}</pre></details>'
            f'{("<p>交付门槛失败　"+escape(loss)+"</p>") if loss else ""}{dim}{breakdown}{quotes_html(audit["questions"])}</section>')


def write_case(task, source, dest, tasks, allow_incomplete):
    info = load(task/"task.json")
    case, rubric = load(task/"tests/expected.json"), load(task/"tests/rubric.json")
    docs = load(task/"environment/data/input/manifest.json")["documents"]
    rel = task.relative_to(ROOT/"task")
    title = info["title"]
    case_id = info["task_id"]
    report = dest/"reports"/rel/"report.md"
    page = dest/"traj_and_artifacts"/rel/"trajectory.html"
    folders = [source/rel/f"trial-{n}" for n in (1,2)]
    runs = [get_trial(f,case_id,n,rubric["criteria"],allow_incomplete) for n,f in enumerate(folders,1)]
    if all(runs) and (runs[0]["result"]["thread_id"]==runs[1]["result"]["thread_id"] or runs[0]["result"]["task_checksum"]!=runs[1]["result"]["task_checksum"]):
        raise ValueError(f"Runs do not represent two independent trials of one task: {case_id}")
    shared = [("英文题面",task/"instruction.md"),("期初状态",task/"environment/data/desk_opening.json"),
              ("输入目录",task/"environment/data/input/manifest.json"),("公开 rubric",task/"environment/data/rubric.md"),
              ("私有评分表",task/"tests/rubric.json"),("专家标注和事实组",task/"tests/expected.json"),
              ("参考答案 PDF",task/"solution/artifact/review.pdf"),("参考签收回执",task/"solution/artifact/filing.json")]
    pages = sum(d["page_count"] for d in docs)
    md = [f"# {title}",f"`{case_id}` · `gpt-6.2-sol` · `high`。{len(docs)} 份原始合同共 {pages} 页。",links(report,shared+[("逐场轨迹与评分",page)]),
          "| 场次 | 通过状态 | 分数（100 分） | 原始评分 |","| --- | --- | ---: | --- |"]
    for n,run in enumerate(runs,1):
        record = f"[第 {n} 场]({url(report,page)}#trial-{n})"
        if run:
            audit = run["audit"]
            md.append(f'| {record} | {"通过" if audit["pass"] else "未通过"} | {audit["score"]:.2f} | {links(report,[("评分明细",folders[n-1]/"verifier/reward-details.json")])} |')
        else:
            md.append(f"| {record} | 尚无正式结果 | — | — |")
    if all(runs):
        mean = sum(Decimal(str(run["audit"]["score"])) for run in runs)/2
        md += ["",f"两场等权均分为 {mean.normalize():f}，其中 {sum(run['audit']['pass'] for run in runs)} 场满分通过。"]
    md += ["","## 输入合同","","| 页序 | 合同 | 在本题中的用途 | 物理页 |","| ---: | --- | --- | ---: |"]
    doc_rows = []
    for i,d in enumerate(docs,1):
        role = "目标合同" if d["document_id"]==case["target"] else "干扰合同"
        file = task/"environment/data/input"/d["filename"]
        name = d["document_id"]+" · "+d["title"]
        md.append(f'| {i} | {links(report,[(name,file)])} | {role} | {d["page_count"]} |')
        doc_rows.append([str(i),links(page,[(name,file)],True),role,str(d["page_count"])])
    for n,run in enumerate(runs,1):
        if run:
            audit = run["audit"]
            md += ["",f"## 第 {n} 场交付与扣分","",links(report,run["files"]),""]
            if audit.get("submission_error"):
                md.append("交付门槛失败。"+audit["submission_error"])
            else:
                low = [label(r) for r in rubric["criteria"] if audit["criteria"][r["id"]]["earned"] < r["weight"]]
                md.append("扣分项为"+"、".join(low)+"。" if low else "全部评分项取得满分。")
    report.parent.mkdir(parents=True,exist_ok=True)
    report.write_text("\n".join(x+("\n" if i in (0,1,2) else "") for i,x in enumerate(md))+"\n")
    navigation = [(t.parent.name, dest/"traj_and_artifacts"/t.relative_to(ROOT/"task")/"trajectory.html") for t in tasks]
    navlinks = links(page, navigation, True)
    shared_links = links(page, [("本题报告",report)]+shared, True)
    trials = "".join(trial_html(page,run,n,rubric["criteria"]) for n,run in enumerate(runs,1))
    files = table(["卷宗顺序","输入合同","复核身份","物理页"],doc_rows)
    style = """body{max-width:1100px;margin:auto;padding:24px;color:#202627;font:15px/1.55 -apple-system,'PingFang SC',sans-serif}a{color:#663899}nav,.files{padding:8px 0;line-height:1.9}section{padding:1rem 0;border-top:1px solid #ddd}h1{line-height:1.25}table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums;margin:12px 0}th,td{padding:7px;text-align:left;vertical-align:top;border-bottom:1px solid #dedede}th{background:#f5f2f8}pre{white-space:pre-wrap;overflow-wrap:anywhere;max-height:18rem;overflow:auto;font-size:.85em}.table-wrap{overflow:auto}summary{cursor:pointer}"""
    html = (f'<!doctype html><html lang="zh-CN"><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{escape(title)} · 逐场轨迹</title><style>{style}</style><body><nav>{navlinks}</nav><main>'
            f'<h1>{escape(title)}</h1><p>{escape(case_id)} · {len(docs)} 份原始合同 · {pages} 页 · gpt-6.2-sol high</p>'
            f'<div class="files">{shared_links}</div><nav><a href="#trial-1">第 1 场</a> · <a href="#trial-2">第 2 场</a></nav>'
            f'<details><summary>输入合同与物理页数</summary>{files}</details>{trials}</main></body></html>')
    page.parent.mkdir(parents=True,exist_ok=True)
    page.write_text(html+"\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive-root",type=Path,default=ROOT/"traj_and_artifacts")
    parser.add_argument("--dest-root",type=Path,default=ROOT)
    parser.add_argument("--allow-incomplete",action="store_true",help="Display missing formal slots explicitly and omit their means.")
    args = parser.parse_args()
    tasks = retained_tasks(ROOT/"task"/FAMILY, EDITION)
    for task in tasks:
        write_case(task,args.archive_root.resolve(),args.dest_root.resolve(),tasks,args.allow_incomplete)
    print(f"Wrote {len(tasks)} case reports and {len(tasks)} trajectory pages.")


if __name__=="__main__":
    main()
