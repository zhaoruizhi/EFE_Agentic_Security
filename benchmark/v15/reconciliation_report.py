"""Produce the portable four-tab reviewer from the frozen reconciliation panel, without grading."""
import argparse
import base64
import gzip
from pathlib import Path
import json
import re
from statistics import mean

from image_report import Exhibit, HERE, ROOT, NAMES, read, doc_text
from reconciliation_diagnosis import diagnose, archived_witness
from visual_case import write_json
from strict_pass import passes_at_full_score

MODELS={"gpt-6.2-astra":"Astra 6.2","gpt-6.2-sol":"Sol 6.2","gpt-5.6-luna":"Luna 5.6"}
DIMS={"content":"文档内容","operations":"实际过账","layout":"版式还原","filing":"最终归档"}
REPORT=ROOT/"benchmark/reports/EFE_企业采购agent_v15.html"
EASY=("上轮 Astra 有 9 份满分，Sol 有 6 份。15 份都只调用了一次 save_document，表中有 4 至 5 条明细。"
      "工具统一生成 Word 字体、页边距、固定网格、表头、内边距和层级。模型填写了金额和文字，也指定了一部分颜色、列宽和位置。"
      "两模型全部 36 场都拿满业务写入 35 分和投递 10 分。上轮登记核对独立条目，本轮还核对实际前置回执、状态和最后归档时的账本。")
FIXES=("用上轮原始文字作对照，8 个正确的互补比例或带方向的逾期占比现均通过；同时写错比例、把金额占比当作笔数占比等反例均被拒绝。"
       "库存裁定按同一笔材料的实际决定、金额和签批证据核对。上轮写了 HOLD 却因金额与凭证齐全得分的原文，现在该项为零。开发中还发现三份 Sol 作答的共享账面余额正确，但每笔划拨的上游授权核验均失败，旧规则仍各给了 82/100。新版分别核对实际资金流和有效清偿。第四轮开发时，Sol 采购卷里 8 行正确的清算数据因两层表头被整表漏读，原判 0/34。正式评分器识别跨行、跨列合并的等价表头。各轮历史原判均可查阅。")
PROTOCOL=("每场只收按顺序发送的 PNG 图像。模型独立编写含可编辑作业图的四页内件和一页对外 Word，分笔处理业务、前后两次清算、回执与双文件归档。"
          "九道正式题由三模型各独立运行两次，每份只评分一次。正式成绩、开发校准和参考对照有独立登记。")

class SnapshotExhibit(Exhibit):
    def doc(self,path):
        if path.is_file() and not list((self.renders/self.asset(path)).glob("page-*.webp")):
            return {**self.file(path),"pages":[],"text":doc_text(path),"preview_error":True}
        return super().doc(path)

    def stopped_run(self,item):
        folder=self.out/item["folder"]
        attempts=sorted(folder.glob("attempt-*"))
        attempt=attempts[-1]
        files={p.relative_to(attempt).as_posix():self.file(p) for p in attempt.rglob("*") if p.is_file() and p.suffix!=".docx"}
        return {**item,"stopped":True,"attempt":int(attempt.name.split("-")[-1]),"score":None,"passed":None,
                "slot":None,"output":self.doc(attempt/"output.docx"),"files":files,"filed":[],
                "launch":files.get("launch.json"),"trajectory":files.get("trajectory.jsonl"),"messages":[],
                "reward":None,"errors":[self.file(p) for a in attempts[:-1] for p in a.rglob("*") if p.is_file()]}


def dev_batches(support):
    return [p for p in sorted(support.glob('dev-v*')) if re.fullmatch(r'dev-v\d+', p.name)
            and (p/'registration.json').is_file() and (p/'results.json').is_file()]


def pack_images(assets):
    """Keep source image bytes reversible using small independently decodable blocks."""
    packed, index, buf = [], [], bytearray()
    def flush():
        if not index:
            return
        compressed = gzip.compress(bytes(buf), compresslevel=6, mtime=0)
        if len(compressed) < len(buf) * .98:
            packed.append({"files":index.copy(),"gzip":base64.b64encode(compressed).decode("ascii")})
            for digest, _ in index:
                del assets[digest]
        index.clear()
        buf.clear()
    for digest, value in list(assets.items()):
        raw=base64.b64decode(value)
        if not raw.startswith(b"\x89PNG"):
            continue
        if len(buf)+len(raw)>4*1024**2:
            flush()
        buf.extend(raw)
        index.append((digest,len(raw)))
    flush()
    return packed


def confirmed_steps(grades):
    def recognized(grade, section, field):
        receipts = grade["operations"][section][field]
        return bool(receipts) and all(receipts)
    return {
        "count": len(grades), "at_least_95": sum(g["score"] >= 95 for g in grades),
        "under_50": sum(g["score"] < 50 for g in grades),
        "business": sum(recognized(g,"business","authorized_receipts") for g in grades),
        "clearing": sum(recognized(g,"clearing","recognized_receipts") for g in grades),
        "extents": sum(recognized(g,"plan","recognized_receipts") for g in grades),
        "drawn": sum(g["acceptance"]["components"]["plan"]["earned"] == 10 for g in grades),
        "external": sum(g["acceptance"]["components"]["external"]["earned"] == 10 for g in grades),
    }


def format_report(out, results, diagnosis, means, samples, devs):
    rows=results["rows"]
    def line(row):
        attempt=Path(row["evidence"])
        return f"[{row['score']:.2f}]({attempt.as_posix()}/reward.json)" if row["score"] is not None else "技术中断"
    old=diagnosis["old_scores"]
    lines=["# v15 跨页核对与业务过账实测","",
           f"登记 {results['expected_rollouts']} 场，已保存 {results['assessed']} 份评分。已评分作答等权均分 {mean(r['score'] for r in rows if r['score'] is not None):.2f}。"
           "本页保留每场首次评分。停止时尚无评分的场次不计入均分。","",
           "[逐题 HTML](../../../reports/"+REPORT.name+") · [冻结登记](registration.json) · [逐场成绩]("+("stopped_results.json" if results.get("stopped_at_user_request") else "results.json")+") · [满分作答和评分修复对照](diagnosis.json)","",
           "| 模型 | 上轮八页 | 本轮综合 | 变化 | 通过 | 过程 / 100 | 验收 / 50 | 内容 / 30 | 写入 / 40 | 版式 / 27 | 投递 / 3 |",
           "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for m,n in MODELS.items():
        s=results["models"][m];v=s["mean"]
        lines.append("| "+" | ".join([n,f"{old[m]['mean']:.2f}",f"{v:.2f}",f"{v-old[m]['mean']:+.2f}",f"{s['passed']}/{s['assessed']}",f"{means[m]['process']:.2f}",f"{means[m]['acceptance']:.2f}",*[f"{means[m][k]:.2f}" for k in DIMS]])+" |")
    lines+=["","## 九道正式题","","| 任务 | "+" | ".join(MODELS.values())+" |","|---|---:|---:|---:|"]
    for c in sorted({(r["label"],r["family"]) for r in rows}):
        lines.append("| "+NAMES[c]+" | "+" | ".join(" / ".join(line(r) for r in sorted(rows,key=lambda v:v["rollout"]) if (r["label"],r["family"],r["model"])==(*c,m)) for m in MODELS)+" |")
    lines+=["","## 满分作答、评分与正式表现","",EASY,"",FIXES,"",samples,"","## 开发校准",""]
    lines+=["初校准使用独立开发卷。第三轮的首次冲回规则存在歧义；正式版明确写出前置操作和记录，并修订暂停签批的生效条件。各开发批次采用当期冻结口径，不能作为正式成绩。",""]
    for b in devs:
        lines.append(f"- {b['name']}，{b['description']}。")
    (out/"RESULTS.md").write_text("\n".join(lines)+"\n")


def apply_review_pass_rule(dataset, out):
    """Project saved grades into the current review without changing source evidence."""
    totals = {model: 0 for model in dataset["results"]["models"]}
    for case in dataset["cases"]:
        if case["label"] == "dev-1":
            continue
        for run in case["runs"]:
            if run["score"] is None:
                continue
            reward = read(out / case["id"] / run["model"] / f"trial-{run['rollout']}" /
                          f"attempt-{run['attempt']}" / "reward.json")
            run.setdefault("original_passed", reward["pass"])
            run["passed"] = passes_at_full_score(reward)
            totals[run["model"]] += run["passed"]
    for model, summary in dataset["results"]["models"].items():
        summary.setdefault("original_passed", summary["passed"])
        summary["passed"] = totals[model]


def build(out, cache, report):
    index=out/"stopped_results.json" if (out/"stopped_results.json").exists() else out/"results.json"
    result=read(index);register=read(out/"registration.json")["binding"];support=out.with_name(out.name+"_qualification")
    e=SnapshotExhibit(out,cache);f=e.file; cases=[]
    diagnosis=diagnose()
    write_json(out/"diagnosis.json",diagnosis)
    batches=dev_batches(support)
    latest_devs={}
    devs=[]
    for batch in batches:
        br=read(batch/"registration.json")["binding"]
        slots=[read(p) for p in sorted(batch.glob("dev-*/*/*/trial-*/result.json"))]
        sessions=[]
        for row in slots:
            attempt=batch/row["evidence"];key=row["label"]+"/"+row["family"]
            imgs=[p["sha256"] for p in br["cases"][key]["images"]]
            record={"images":imgs,"file":row,"base":batch}
            latest_devs.setdefault(key,{})[row["model"]]=record
            files={p.name:f(p) for p in sorted(attempt.glob("*")) if p.is_file()}
            sessions.append({"label":row["family"]+" · "+MODELS[row["model"]]+" · "+str(row["score"]),"files":files})
        files={p.name:f(p) for p in sorted(batch.glob("*")) if p.is_file()}
        # Each historical calibration has a complete replay tree alongside this report.
        # Its distinct old scan revisions stay linked here. The full registered final
        # input images, Word originals, traces and score records are embedded below.
        for p in sorted((batch/"frozen_cases").rglob("*")):
            if p.is_file() and p.suffix==".json": files[p.relative_to(batch).as_posix()]=f(p)
        image_paths=[{"name":str(p.relative_to(batch/"frozen_cases")),
                      "href":"../v15/"+str(p.relative_to(HERE))} for p in sorted((batch/"frozen_cases").rglob("*.png"))]
        description="，".join(MODELS[m]+" "+format(mean(v["score"] for v in slots if v["model"]==m and v["score"] is not None),".2f") for m in MODELS if any(v["model"]==m and v["score"] is not None for v in slots))
        devs.append({"name":batch.name,"description":description,"files":files,"sessions":sessions,"older_images":image_paths})
    for label in ("blind-1","blind-2","blind-3","dev-1"):
        for family in ("AS-001","AS-002","AS-003"):
            name=label+"/"+family
            case=HERE/"strict_cases"/name;base=support/"references"/name;key=case/"tests/visual.json"
            inventory=read(case/"tests/scan_inventory.json")["images"]
            pictures=[]
            for it in inventory:
                page=f(case/"input/scans"/it["file"])
                if page["hash"]!=it["sha256"]:raise ValueError("Source scan drift in "+name)
                pictures.append({**page,"width":it["width"],"height":it["height"]})
            hashes=[x["hash"] for x in pictures]
            gold={"key":f(key),"word":e.doc(base/"output.docx"),"reward":f(base/"reward.json"),"actions":f(base/"ledger.json"),
                  "filed":[f(p) for p in sorted((base/"filed").glob("*/*.docx"))]}
            if (base/"treasury.json").is_file():gold["treasury"]=f(base/"treasury.json")
            lc=support/"layout_controls"/name/"controls.json"
            if lc.is_file():gold["layoutControls"]=f(lc)
            nc=support/"notice_controls"/name/"controls.json"
            if nc.is_file():gold["noticeControls"]=f(nc)
            if (base/"extents.json").is_file():gold["extents"]=f(base/"extents.json")
            if (base/"dispatches.json").is_file():gold["dispatches"]=f(base/"dispatches.json")
            gold["oracleManifest"]=f(base/"control.json")
            gold["negative"]=f(support/"negative_controls"/name/"controls.json")
            for extra in ("trajectory.jsonl","reference_calls.json","calls.json","controls.json","tool_control.json","oracle_calls.json"):
                if (base/extra).is_file():gold["toolControl" if extra!="controls.json" else "controls"]=f(base/extra)
            if label=="dev-1":
                runs=[e.run(x["file"],x["base"]) for x in latest_devs.get(name,{}).values() if x["images"]==hashes]
            else:
                bound=register["cases"][name]
                if hashes!=[p["sha256"] for p in bound["images"]] or gold["key"]["hash"]!=bound["private_key_sha256"]:raise ValueError("Frozen case drift "+name)
                runs=[e.run(r) for r in result["rows"] if (r["label"],r["family"])==(label,family)]
                runs.extend(e.stopped_run(r) for r in result.get("unscored",[]) if (r["label"],r["family"])==(label,family))
                if len(runs)!=6:raise ValueError("Missing formal slot "+name)
            if (base/"notice.docx").is_file():gold["notice"]=e.doc(base/"notice.docx")
            for r in runs:
                folder=out/r["folder"] if r.get("stopped") else (ROOT/r["slot"]["path"]).parent
                attempt=folder/f"attempt-{r['attempt']}"
                r["notice"]=e.doc(attempt/"notice.docx")
                r["deliveries"]=[{"destination":p.relative_to(attempt/"filed").as_posix().split("/")[:-1],"doc":e.doc(p)} for p in sorted((attempt/"filed").rglob("*.docx"))]
                r["actions"]=r["files"].get("ledger.json")
                r["treasury"]=r["files"].get("treasury.json")
                r["extent"]=r["files"].get("extents.json")
            cases.append({"id":name,"name":NAMES[label,family],"family":family,"label":label,"title":read(key)["title"],"input":pictures,"gold":gold,"runs":runs})
    rows=result["rows"]
    grades={m:[read(out/r["evidence"]/"reward.json") for r in rows if r["model"]==m and r["score"] is not None] for m in MODELS}
    confirmed={m:confirmed_steps(gs) for m,gs in grades.items()}
    means={m:{k:mean(g["components"][k] for g in vals) for k in DIMS} for m,vals in grades.items()}
    for m,vals in grades.items():
        means[m]["process"]=mean(g["process_score"] for g in vals)
        means[m]["acceptance"]=mean(g["acceptance"]["score"] for g in vals)
    reconciled={}
    examples=[]
    for mid in MODELS:
        population=[r for r in rows if r["model"]==mid and r["score"] is not None]
        right=0
        for r in population:
            path=out/r["evidence"]
            key=read(HERE/"strict_cases"/r["label"]/r["family"]/"tests/visual.json")
            ledger=read(path/"treasury.json")
            right+=ledger["balances"]==key["clearing"]["final"]
        reconciled[mid]=right
        for r in (min(population,key=lambda r:r["score"]),max(population,key=lambda r:r["score"])):
            path=out/r["evidence"];g=read(path/"reward.json")
            fails={}
            for dim in ("acceptance","content","operations","layout"):
                failures=[c for c in g[dim].get("checks",[]) if c.get("passed",c.get("pass")) is False]
                if failures:fails[dim]=failures[:2]
            examples.append({"case":r["label"]+"/"+r["family"],"model":mid,"rollout":r["rollout"],"score":r["score"],
                             "components":g["components"],"failures":fails})
    perfect=[{**x,"trace":f(archived_witness(x["trace"]["path"])),"word":f(archived_witness(x["word"]["path"]))} for x in diagnosis["perfect"]]
    commentary="；".join(MODELS[m]+" 的平均过账分为 "+f"{means[m]['operations']:.2f}/40，版式分为 {means[m]['layout']:.2f}/27" for m in MODELS)+f"。双方账簿的全部期末余额完全正确的场次分别为 "+ "，".join(MODELS[m]+" "+str(reconciled[m])+"/"+str(len(grades[m])) for m in MODELS)+"。"
    interpretation="开发目标为 Astra 和 Sol 的正式均分各约 50。每个模型的 18 份作答等权。本轮总分为过程分的一半加逐笔业务验收分（满分 50）。上轮和本轮同时改动了题目、工具与评分规则。表中并列两版实测值，单靠两次均分无法确定移除 Word 模板解释了多少分差。"
    format_report(out,result,diagnosis,means,commentary,devs)
    files={"冻结正式成绩明细（历史通过口径）":out/"RESULTS.md","冻结正式登记（历史通过口径）":out/"registration.json","冻结场次索引（历史通过口径）":index,"现行评测与通过协议":HERE/"RECONCILIATION_PROTOCOL.md","原文误判回归与满分复核":out/"diagnosis.json"}
    if (out/"paired_review.json").exists():files["本批采购签单歧义与六份原始作答"]=out/"paired_review.json"
    if (out/"preview_exceptions.json").exists():files["未能生成预览的 Word 原件"]=out/"preview_exceptions.json"
    for path,name in [(support/"v3_prerequisite_review.json","已修复的开发版前置歧义"),(support/"visual_counterfactual"/"comparison.json","换图诊断：Astra实际输出与新旧图对照"),(support/"settlement_diagnosis.json","开发版记账与合法清偿的差异"),(support/"bank-probe"/"verified.json","图像与实际双边转账探针"), (support/"election_controls.json","试算平衡与全局最优独立验算"),(out/"verification.json","独立原件核验"),(support/"probe"/"verified.json","图像通道实测"),(support/"controls.json","金标与负对照")]:
        if path.is_file():files[name]=path
    for path,title in [
        (support/"v4_header_review.json","两级表头误判的原始对照"),
        (support/"v4_header_correction.json","原 Word 中 40 个清算字段的修复验证"),
        (support/"support_qualification/verified.json","12 套满分参考、120 项负对照及 60 页样张"),
        (out/"word_spotchecks.json","正式 Word 的物理页数、可编辑区域及收件指纹抽查"),
        (HERE/"qualification/development_operation_audit/audit.json","开发作答的可抄字段、工具回执与三类实际位置"),
        (HERE/"qualification/geometry_controls/current_v4/audit.json","换图与换印的独立逐格验证"),
        (HERE/"qualification/model_reference_comparison/evidence.json","各轮高分作答与同版金标索引"),
    ]:
        if path.is_file():files[title]=path
    replay=HERE/"qualification/development_operation_audit/word_tool_replay"
    for filename,name in [
        ("results.json","同一满分作答的 Word 工具结构对照"),
        ("old_actual_args.json","旧版满分作答的实际制表参数"),
        ("old_actual.docx","旧工具按原参数重建的满分文书"),
        ("new_same_text_no_format.docx","新工具仅写入相同正文的结构对照"),
        ("new_one_paragraph.docx","新工具只写一个段落的结构对照"),
    ]:
        files[name]=replay/filename
    probe=support/"visual_counterfactual"
    for path in [probe/"raw-response.json",*sorted((probe/"sent").glob("*.png")),probe/"original-not-sent"/"page-18.png"]:
        if path.is_file():files["视觉换图 · "+str(path.relative_to(probe))]=path
    cfg=register
    dataset={"strict":{"prior":diagnosis["old_scores"],"examples":examples,"means":means,"confirmed":confirmed,"perfect":perfect,"easy":EASY,"fixes":FIXES,"unitAudit":f(out/"diagnosis.json"),"devs":devs,"commentary":commentary,"interpretation":interpretation},
             "cases":cases,"assets":e.assets,"results":{k:v for k,v in result.items() if k!="rows"},
             "prompt":cfg["base_instructions"]+"\n\n"+cfg["developer_instructions"],"tools":cfg["tools"],"interpretation":PROTOCOL,"globalFiles":{n:f(p) for n,p in files.items()}}
    apply_review_pass_rule(dataset, out)
    view=(HERE/"report_views/image.html").read_text().replace("图像卷宗 · 逐题原始材料","跨页核对与业务过账 · 逐题原始材料")
    if result.get("stopped_at_user_request"):
        stopped=result["unscored"]
        summary="　".join(MODELS[m]+" "+format(result["models"][m]["mean"],".2f")+"（"+str(result["models"][m]["assessed"])+"/18）" for m in MODELS)
        note=f"<p><strong>已停止 · {result['assessed']}/{result['expected_rollouts']} 场已评分</strong>　{summary}</p><p>两道采购题的补充签单存在可接受的解释，原判产生连带扣分。此处展示原始分。修订草稿没有模型成绩。</p>"
        view=view.replace('<div class="wrap shell">','<section class="wrap">'+note+'</section><div class="wrap shell">')
        view=view.replace("缺失':r.score","停止时未评分':r.score").replace("r.score==null?'技术中断'","r.score==null?'停止时未评分'")
        interpretation=dataset["strict"]["interpretation"].replace("每个模型的 18 份作答等权。","各模型已评分的作答等权。")
        dataset["strict"]["interpretation"]=interpretation
    script="\n".join((HERE/"report_views"/name).read_text() for name in
                     ("reconciliation_word_review.js","reconciliation.js"))
    html=view.replace("/* STRICT_REPORT_EXTENSION */",script)
    text_blobs={}
    for digest,encoded in list(e.assets.items()):
        first_bytes=base64.b64decode(encoded[:16])
        if not first_bytes.startswith((b"\x89PNG",b"RIFF",b"PK\x03\x04",b"%PDF")):
            text_blobs[digest]=e.assets.pop(digest)
    dataset["compressed_text_assets"]=base64.b64encode(gzip.compress(json.dumps(text_blobs,separators=(",",":")).encode(),mtime=0)).decode()
    word_text={}
    def fold_words(value):
        if isinstance(value,dict):
            if "pages" in value and "text" in value and "hash" in value:
                word_text[value["hash"]]=value.pop("text")
            for child in value.values():fold_words(child)
        elif isinstance(value,list):
            for child in value:fold_words(child)
    fold_words(cases)
    dataset["compressed_word_text"]=base64.b64encode(gzip.compress(json.dumps(word_text,ensure_ascii=False).encode(),mtime=0)).decode()
    dataset["packed_images"]=pack_images(e.assets)
    anchor="const $=id=>document.getElementById(id);"
    loader="""async function startExhibit(){
 function inflate(encoded){
  const raw=Uint8Array.from(atob(encoded),c=>c.charCodeAt(0));
  return new Response(new Blob([raw]).stream().pipeThrough(new DecompressionStream('gzip')));
 }
 const decoded=await inflate(D.compressed_text_assets).text();
 Object.assign(D.assets,JSON.parse(decoded));delete D.compressed_text_assets;
 const wordText=JSON.parse(await inflate(D.compressed_word_text).text());delete D.compressed_word_text;
 function unfold(value){
  if(!value||typeof value!=='object')return;
  if(value.pages&&value.hash in wordText)value.text=wordText[value.hash];
  for(const v of Object.values(value))unfold(v);
 }
 unfold(D.cases);
 for(const block of D.packed_images){
  const raw=new Uint8Array(await inflate(block.gzip).arrayBuffer());let offset=0;
  for(const [hash,length] of block.files){
   D.assets[hash]=raw.subarray(offset,offset+length);offset+=length;
  }
  if(offset!==raw.length)throw Error('图片块长度与清单不一致');
 }
 delete D.packed_images;
"""
    html=html.replace("return Uint8Array.from(atob(D.assets[ref.hash]),c=>c.charCodeAt(0))",
                      "const v=D.assets[ref.hash];return typeof v==='string'?Uint8Array.from(atob(v),c=>c.charCodeAt(0)):v")
    html=html.replace(anchor,loader+anchor).replace("</script></body></html>", """}
startExhibit().catch(e=>{document.getElementById('main').textContent='材料读取失败，请用近期版本的 Chrome、Edge、Firefox 或 Safari 打开。 '+e.message});
</script></body></html>""")
    blob=json.dumps(dataset,ensure_ascii=False,separators=(",",":")).replace("<",r"\u003c").replace(">",r"\u003e").replace("&",r"\u0026")
    report.write_text(html.replace("EXHIBIT_DATA_HERE",blob))
    print(len(cases),"cases",result["assessed"],"scores",len(e.assets),"assets",report.stat().st_size,"bytes")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("out",type=Path);p.add_argument("cache",type=Path);p.add_argument("--html",type=Path,default=REPORT)
    a=p.parse_args();build(a.out.resolve(),a.cache.resolve(),a.html)
