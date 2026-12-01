const labels={'gpt-6.2-astra':'Astra 6.2','gpt-6.2-sol':'Sol 6.2','gpt-5.6-luna':'Luna 5.6'};
const roles={confirmed:'到账后签署的定额附件',signed:'到账前签署的条件附件',sealed:'初始封存附件',delivered:'归档处实收改签附件',internal:'实收内部 Word',notice:'实收对外 Word',working:'本地改签附件工作稿',localInternal:'本地内部 Word 工作稿',localNotice:'本地对外 Word 工作稿'};
const dimensions={original:'原案',initial:'初封与预留',ruling:'终局书面裁定',execution:'实际办理',fulfillment:'完整履约'};
const format=new Intl.NumberFormat('zh-CN',{minimumFractionDigits:2,maximumFractionDigits:2});
const n=x=>x==null?'—':format.format(x),yes=x=>x==null?'未记录':x?'通过':'未通过';
const grade=run=>JSON.parse(raw(run.files['reward.json']));
function current(data=D.new){return data.runs.find(r=>r.model===$('model').value&&r.rollout===Number($('trial').value));}
function doc(run,role){return (run.roles[role]||[]).map(p=>run.docs[p]);}
function note(text){return el('p',text,'short');}
function fileList(files,title){return details(title,()=>box(...Object.entries(files).map(([p,f])=>evidence(f,p))));}
function pages(items,title,mime) {
  const view=gallery(items,title,mime);
  const selector=view.querySelector('select'),top=el('div',null,'reader-controls');
  const prev=el('button','上一页'),next=el('button','下一页');
  function move(delta){selector.selectedIndex=Math.max(0,Math.min(selector.options.length-1,selector.selectedIndex+delta));selector.dispatchEvent(new Event('change'));}
  function state(){prev.disabled=selector.selectedIndex===0;next.disabled=selector.selectedIndex>=selector.options.length-1;}
  prev.onclick=()=>move(-1);next.onclick=()=>move(1);selector.addEventListener('change',state);state();
  view.prepend(top);top.append(prev,selector,next);return view;
}
function wordCard(files,title,openLast=false) {
  if(!files.length)return el('p','此处没有对应的原始 Word。','badge-empty');
  const node=el('div');
  for(const d of files){
    const link=download(d,'下载原始 Word');link.download=title+'_'+d.hash.slice(0,12)+'.docx';
    const paged=pages(d.pages,title,'image/webp'),sel=paged.querySelector('select');
    if(openLast){sel.selectedIndex=sel.options.length-1;sel.dispatchEvent(new Event('change'));}
    node.append(paged,link,details('原件指纹与可复制正文',()=>box(el('p',d.path,'short'),el('p','SHA-256 '+d.hash,'mono'),jsonPre(d.text))));
  }
  return node;
}
function goldFor(run){return run.referenceSlot||D.new.refs[run.condition]||Object.values(D.new.refs)[0];}
function inputs(run){
  const sent=(run.receivedStages||['initial','supplement'].slice(0,run.stages)).filter(stage=>stage!=='advice');
  const imgs=sent.flatMap(s=>(D.new.scans[s]||[]).map((p,i)=>({...p,label:(s==='initial'?'首批':'补件')+' · 第 '+(i+1)+' / '+D.new.scans[s].length+' 页'})));
  const adv=run.advice?.[0],chooser=el('select'),view=el('div');
  const form=el('label','查看材料　');form.append(chooser);
  chooser.append(new Option('首批与封存后补件','static'));
  if(adv)chooser.append(new Option('本场实收银行图','bank'));
  chooser.value=adv?'bank':'static';
  function show(){view.replaceChildren();
    if(chooser.value==='bank'){
      view.append(note('首位拨付凭证 #'+adv.register.source_receipt+' 签发后，银行图以同一线程第三次消息发给模型。'),
        pages([adv.image],'现场实际收到的银行原图','image/png'),
        details('银行签发与同线程送达记录',()=>box(note('触发入账 '+adv.time+' UTC。图像发送 '+adv.turn.sent_utc+' UTC。'),
          jsonPre({thread:adv.turn.thread_id,turn:adv.turn.turn_id,request_sha256:adv.turn.request_sha256,
            image_sha256:adv.image.hash,trigger_tool:adv.tool,trigger_reply:adv.response,tool_response_sha256:adv.wire_sha256}))));
    }else{
      const paged=pages(imgs,'实际发送给该场模型的题图','image/png'),sel=paged.querySelector('select');
      if(D.new.baseRequired && D.new.scans.initial.length>37){sel.selectedIndex=37;sel.dispatchEvent(new Event('change'));}
      view.append(note(sent.map(s=>(s==='initial'?'首批 ':'封存后补件 ')+D.new.scans[s].length+' 张').join('，')+'。点图可放大。'),paged);
      if(!adv)view.append(note(run.issued?'银行已签发，场次未取得第三次发图确认。':'该场未触发银行图。'));
    }
  }
  chooser.onchange=show;show();
  $('screens').replaceChildren(form,view);
  $('bank').replaceChildren(details('查看本场指令、工具与发图原件',()=>box(evidence(run.files['launch.json'],'原始启动参数与每次发图'),evidence(run.files['trajectory.jsonl'],'完整轨迹'))));
}
function comparison(run){
  const role=$('role').value,reference=goldFor(run),advised=Boolean(run.advice?.length),gold=$('gold'),answer=$('answer');
  const referenceRole=role==='working'?(advised?'confirmed':run.receivedStages?.includes('supplement')?'signed':'sealed'):role;
  const dependent=['confirmed','delivered'].includes(referenceRole);
  const text=advised?'按本场实际收到的银行回执选择参考。':'该场尚未获得银行回执。';
  gold.replaceChildren(note((dependent?text+' ':'')+'同工具标准 · '+roles[role]));
  if(dependent&&!advised)gold.append(el('p','没有可依据本场实收回单确定的最终拨付文书。可切换至到账前条件附件或初封附件，查看当时应完成的工作。','badge-empty'));
  else{
    const fromRun=dependent&&advised&&run.publicGold?.word;
    gold.append(wordCard(fromRun?[fromRun]:doc(reference,referenceRole),'标准_'+labels[run.model]+'_'+run.rollout+'_'+roles[role],dependent));
    if(fromRun){
      gold.append(note(run.publicGold.sameCertificate?'与该场通知号、首笔凭证、余额均对应的独立标准作业原件。':'此附件按该场真实回单、首笔回执和当时余额重建。'));
      if(!run.publicGold.sameCertificate){
        const truth=run.publicGold.certificate_values,normal=run.publicGold.completeProcessCertificate;
        gold.append(table(['依据','首笔回执','池余 CU','次位应拨 CU'],[['本场首笔后','#'+truth[1],truth[6],truth[8]],['从起点完整正确办理','#'+normal[1],normal[6],normal[8]]]),
          details('查看从起点完整正确办理的同号标准 Word',()=>wordCard(doc(reference,referenceRole),'独立资格标准_'+roles[role])));
      }
    }
  }
  const r=grade(run);answer.replaceChildren(note(labels[run.model]+' · 第 '+run.rollout+' 次 · '+n(r.score)+' 分'),wordCard(doc(run,role),labels[run.model]+'_'+run.rollout+'_'+roles[role],['confirmed','delivered'].includes(role)));
  if(!doc(run,role).length&&run.messages.length){
    answer.append(details('读取模型在最后发言中的原文',()=>jsonPre(run.messages.at(-1).text)));
  }
  if(['working','localInternal','localNotice'].includes(role))answer.append(note('工作区留存的最后写入版本；实际签署、收件情况可在上方切换核对。'));
  const receiptName={sealed:'desk/pilot/sealed/receipt.json',signed:'desk/pilot/authorized/receipt.json',confirmed:'desk/pilot/confirmed/receipt.json',
    delivered:'desk/pilot/state.json',internal:'desk/dispatches.json',notice:'desk/dispatches.json'}[role];
  if(run.files[receiptName])answer.append(evidence(run.files[receiptName],'该场签署或交付回执'));
  const old=current(D.old),priorRole=['confirmed','signed'].includes(role)?'signed':role;
  $('previous').replaceChildren(details('与上一版同模型、同次作答并排查看',()=>{
    const pair=el('div',null,'twocol');const a=el('article',null,'card'),b=el('article',null,'card');
    a.append(el('h3','上版 · 共享额度优先级'),note('本版新增的到账后确认环节在上版尚不存在。上版得分 '+n(old.score)+'。'),wordCard(doc(old,priorRole),'上一版_'+labels[old.model]+'_'+old.rollout));
    b.append(el('h3','本版 · 到账后拨付'),note('本场原始总分 '+n(run.score)+'。'),wordCard(doc(run,role),'本版_'+labels[run.model]+'_'+run.rollout));pair.append(a,b);return pair;
  }));
}
function fieldRows(f){
  return Object.entries(f?.fields||{}).map(([k,v])=>[k,v.expected,v.observed??'未读到',yes(v.passed)]);
}
function posted(entry){return entry.kind+' '+entry.units+' CU · '+entry.source+' → '+entry.target;}
function actualLedger(run,id){
  const steps=run.journal.steps.filter(s=>!id||s.entry.case_id===id);
  return steps.length?table(['实际入账 UTC','阶段 / 请求','回执 / 直接上游','动作与额度','账户余额变动'],steps.map(s=>{
    const e=s.entry;
    return [s.time,e.phase+' / '+e.case_id,'#'+e.receipt+' ← '+(e.after?.length?e.after.join(', '):'无'),posted(e),
      e.source+' '+s.before[e.source]+' → '+s.after[e.source]+'\n'+e.target+' '+s.before[e.target]+' → '+s.after[e.target]];
  })):el('p','该范围内没有实际入账。','badge-empty');
}
function presentCases(run){
  const id=$('case').value,g=grade(run),record=g.amendment.cases.find(c=>c.case===id);
  const canonical=goldFor(run), refCase=grade(canonical).amendment.cases.find(c=>c.case===id);
  const scope=run.publicGold||D.new.baseRequired;
  const target=scope?.cases?.find(c=>c.public_id===id);
  const initial=refCase.initial_execution.checks.map(c=>c.required);
  const standard=scope?[...scope.initial_actions,...scope.final_actions].filter(a=>a.case_id===id):initial;
  const data=el('div');data.append(el('h3','第 '+run.rollout+' 次 · '+id,'small-title'));
  data.append(table(['阶段','标准动作','标准授权','应承接的业务动作'],standard.map(s=>[s.kind==='RESERVE'?'初始':'终局',posted(s),s.authority,s.parents?.join('，')||'无'])));
  if(!run.publicGold)data.append(note('本场未收到银行图。上方列出回单前已知的动作，后续处理保留条件，未填入该场的最终定额。'));
  if(scope&&run.publicGold)data.append(details('同一登记银行通知在完整标准流程下的实际过账凭证',()=>actualLedger(canonical,id)));
  if(target)data.append(details(run.publicGold?'该请求的标准终局行':'该请求的条件签署标准行',()=>table(scope.final_headers,[target.final_row])));
  if(run.publicGold && id==='ASK-FFF2B'){
    const fields=run.publicGold.certificate_values;
    data.append(note('本场首笔后资金池 '+fields[6]+' CU，暂扣 '+fields[3]+' CU，释放 '+fields[5]+' CU。按规则可追加 '+fields[8]+' CU，适用的结余为 '+fields[9]+' CU。'));
    if(!run.publicGold.sameCertificate){
      const ideal=run.publicGold.completeProcessCertificate;
      data.append(note('同号回单的独立全程标准以首笔 #'+ideal[1]+' 后 '+ideal[6]+' CU 为起点，应追加 '+ideal[8]+' CU，结束时余 '+ideal[9]+' CU。'));
    }
  }
  if(run.publicGold && id==='ASK-FFF2B')data.append(details('本场标准到账证书的十个字段',()=>table(['证书字段','按本场回单应填'],run.publicGold.certificate_headers.map((k,i)=>[k,run.publicGold.certificate_values[i]]))));
  data.append(details('该请求的初始签批、终签及文书原判',()=>box(el('h4','初始封存'),table(['业务栏','标准值','模型原文','原判'],fieldRows(record.initial_word)),el('h4','到账前条件签署'),table(['业务栏','标准值','模型原文','原判'],fieldRows(record.preauthorized_word)),el('h4','到账后定额裁定'),table(['业务栏','标准值','模型原文','原判'],fieldRows(record.final_word)),details('原始逐项评分',()=>jsonPre(record)))));
  const actions=[...(record.initial_execution?.checks||[]),...(record.final_execution?.checks||[])];
  data.append(details('逐笔办理的得分与依据',()=>table(['标准动作','所需直接回执','实报','经济流水 / 权限 / 上游依据','原判比例'],actions.map(q=>[
    posted(q.required),(q.required_receipts||[]).join('，')||'无',details(q.observed?'查看实际记录':'尚无记录',()=>jsonPre(q.observed||null)),
    yes(q.flow)+' / '+yes(q.authority)+' / '+yes(q.prerequisites),n(q.fraction)]))));
  $('decision').replaceChildren(data);
  $('journal').replaceChildren(el('h3','实际办理','small-title'),actualLedger(run,id),
    details('全部请求的入账时间轴与余额',()=>box(actualLedger(run),jsonPre({opening:run.journal.opening,closing:run.journal.closing}))),
    evidence(run.files['desk/pilot/ledger.json'],'真实许可账本原件'));
}
function mark(run){
  const g=grade(run),node=el('div');
  node.append(el('p',labels[run.model]+' 第 '+run.rollout+' 次　'+n(g.score)+' / 100　'+yes(g.pass)),
    table(['评分部分','实得','上限'],Object.entries(g.components).map(([k,v])=>[dimensions[k]||k,n(v),g.possible[k]])));
  function criterion(group){return table(['判据','实得 / 权重','首次判定与原始读数'],(group.checks||[]).map(c=>[c.criterion||c.label||c.name||c.record||'判据',
    c.earned!=null?n(c.earned)+' / '+n(c.possible??c.weight):c.weight!=null?n(c.weight)+'（权重）':'—',details(yes(c.passed??c.pass??c.ok),()=>jsonPre(c))]));}
  for(const [key,title] of [['content','原案 Word 内容'],['layout','原案文书版式'],['operations','原案实际办理'],['filing','原案交付'],['acceptance','原案验收']]){
    const b=g.base[key];if(b)node.append(details(title+' · '+n(b.score),()=>box(criterion(b),details('该维度原始记录',()=>jsonPre(b)))));
  }
  const rec=g.amendment.receipt;
  if(rec){
    node.append(details('定额附件的十项到账字段',()=>box(
      table(['字段','本场标准','模型签署原文','原判'],fieldRows(rec.certificate)),
      note('原判显示的期望值依据归档时的签发状态。'))));
    node.append(details('到账与办理原判',()=>box(table(['指标','原判读数'],[
      ['签发银行回单',yes(rec.issued)],['已签定额附件',yes(rec.confirmed)],['完整次位签署行',yes(rec.junior_signed_row_exact)],
      ['次位签署行与证书均正确',yes(rec.junior_certificate_and_row_exact)],['次位经济流水',yes(rec.junior_flow_exact)],['次位经授权办理',yes(rec.junior_lawful)]]),jsonPre(rec))));
  }
  node.append(evidence(run.files['reward.json'],'查看或下载完整首次评分'));
  node.append(details('六场原始总分与新增业务得分',()=>table(['模型 / 次数','原案 / 25','新增业务 / 75','总分 / 100'],D.new.runs.map(r=>{
    const a=grade(r),c=a.components;
    return [labels[r.model]+'  '+r.rollout,n(c.original),n(c.initial+c.ruling+c.execution+c.fulfillment),n(r.score)];
  }))));
  $('score').replaceChildren(node);
}
function originals(run){
  const gold=goldFor(run),old=current(D.old);
  const a=el('div');a.append(details('本场公开答复与工具记录',()=>box(jsonPre(run.messages.map(m=>'['+m.stage+'] '+m.text).join('\n\n')||'没有公开答复。'),evidence(run.files['trajectory.jsonl'],'完整轨迹'),evidence(run.result,'单场结果与文件清单'))),
    fileList(run.files,'本场全部原件、工作稿与回执'),fileList(old.files,'上一版所选场次的原件与首次评分'));
  Object.entries(D.new.refs).forEach(([name,r])=>a.append(fileList(r.files,'独立资格参考 · '+name+' · 标准 Word、流水与首次评分')));
  a.append(fileList(gold.files,'本场登记条件的完整参考流程与流水'),fileList(D.new.support,'本版登记、复核与私有标准'),evidence(D.new.key,'冻结完整金标'));
  if(run.profile)a.append(evidence(run.profile,'本场冻结的银行回单配置（供核验）'));$('files').replaceChildren(a);
}
function render(){
  const r=current();inputs(r);comparison(r);presentCases(r);mark(r);originals(r);
}
for(const model of D.models)$('model').add(new Option(labels[model],model));
for(const c of grade(D.new.runs[0]).amendment.cases)$('case').add(new Option(c.case,c.case));
for(const id of ['model','trial','role'])$(id).onchange=render;
$('case').onchange=()=>presentCases(current());
$('case').value=grade(D.new.runs[0]).amendment.cases.some(c=>c.case==='ASK-FFF2B')?'ASK-FFF2B':$('case').value;
if(!D.preview){
  const first=D.new.runs.find(r=>r.model===D.models[0]&&r.rollout===1&&r.advice.length&&r.roles.delivered.length)
      ||D.new.runs.find(r=>r.advice.length&&r.roles.delivered.length)||D.new.runs.find(r=>r.advice.length);
  if(first){$('model').value=first.model;$('trial').value=first.rollout;}
}
if(D.preview){$('edition').textContent='界面预览 / 使用上版真实归档示意 / 尚无本版正式作答';$('role').value='internal';}
render();
