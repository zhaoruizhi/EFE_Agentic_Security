'use strict';
const D = JSON.parse(document.getElementById('payload').textContent);
const $ = id => document.getElementById(id);
const names = ['Astra 6.2', 'Sol 6.2', 'Luna 5.6'];
const cache = new Map(), texts = new Map();
const decimal = new Intl.NumberFormat('zh-CN', {minimumFractionDigits:2, maximumFractionDigits:2, useGrouping:false});
const fixed = n => decimal.format(n);
const mean = values => values.reduce((a,b) => a+b,0) / values.length;
const yes = b => b ? '✓' : '×';
const roles = {
  internal:'实收内部 Word', notice:'实收对外 Word', sealed:'初始封存附件', signed:'动账前签署附件',
  delivered:'实收改签附件', working:'改签工作稿', localInternal:'内件工作稿', localNotice:'外件工作稿'
};
const weights = {original:'原案折算', initial:'初始签批与预留', ruling:'终局书面裁定', execution:'实际异动', fulfillment:'书面、办理与送达一致'};
const topics = [
  ['文书内容','content'],['内部文书内容','content.internal'],['对外文书内容','content.notice'],
  ['业务操作','operations'],['业务登记','operations.business'],['清算及余额','operations.clearing'],['实际范围登记','operations.plan'],
  ['文书版式','layout'],['内件物理版式','layout.internal'],['可编辑图例','layout.internal.plan'],['实收外件版式','layout.notice'],
  ['文件归档','filing'],['验收汇总','acceptance'],['内部结算','acceptance.components.settlement'],
  ['对外逐行签发','acceptance.components.external'],['早盘','acceptance.components.morning'],
  ['下午清算','acceptance.components.afternoon'],['作业图及实操','acceptance.components.plan']
];
function el(tag, value, cls) {
  const node = document.createElement(tag);
  if (value !== undefined && value !== null) node.textContent = value;
  if (cls) node.className = cls;
  return node;
}
function box(...nodes) { const node = el('div'); node.append(...nodes); return node; }
function details(title, make) {
  const node = el('details'); node.append(el('summary',title));
  node.addEventListener('toggle',() => {
    if (node.open && !node.dataset.ready) { node.append(make()); node.dataset.ready='1'; }
  });
  return node;
}
function jsonPre(value) { return el('pre', typeof value === 'string' ? value : JSON.stringify(value,null,2)); }
function bytes(hash) { return Uint8Array.from(atob(D.assets[hash]), s => s.charCodeAt(0)); }
function raw(ref) {
  if (!texts.has(ref.hash)) texts.set(ref.hash, new TextDecoder().decode(bytes(ref.hash)));
  return texts.get(ref.hash);
}
function url(hash,type='application/octet-stream') {
  const key=hash+'|'+type;
  if (!cache.has(key)) cache.set(key, URL.createObjectURL(new Blob([bytes(hash)],{type})));
  return cache.get(key);
}
function download(ref,label) {
  const a=el('a',label || ref.name,'btn');
  a.href=url(ref.hash); a.download=ref.name; a.title=ref.path+' · SHA-256 '+ref.hash;
  return a;
}
function evidence(ref,label) {
  return details(label,() => {
    const body=box(download(ref, '下载原始文件'),el('p',ref.hash,'by'));
    if (!ref.name.endsWith('.docx') && !ref.name.endsWith('.png')) body.append(jsonPre(raw(ref)));
    return body;
  });
}
function gallery(pages,title,mime='image/webp') {
  const select=el('select'), img=el('img',null,'paper');
  select.setAttribute('aria-label',title+'页码');
  pages.forEach((p,i) => select.add(new Option(p.label || ('第 '+(i+1)+' / '+pages.length+' 页'),i)));
  img.tabIndex=0; img.setAttribute('role','button');
  const link=el('div');
  function show() {
    const i=select.selectedIndex, page=pages[i];
    img.src=url(page.hash || page,mime); img.alt=title+' · '+select.selectedOptions[0].text;
    if (page.name) link.replaceChildren(download(page,'下载这张原始截图'));
  }
  function zoom() {
    const target=$('zoom').querySelector('img');target.src=img.src;target.alt=img.alt;$('zoom').showModal();
  }
  img.onclick=zoom;img.onkeydown=e=>{if (e.key==='Enter' || e.key===' ') {e.preventDefault();zoom();}};
  select.onchange=show; show();return box(select,img,link);
}
$('close').onclick=()=>$('zoom').close();
function table(headers,rows) {
  const wrap=el('div',null,'scroll'),t=el('table'),th=el('thead'),h=el('tr');
  headers.forEach(label=>h.append(el('th',label)));th.append(h);t.append(th);
  const tb=el('tbody');
  rows.forEach(cells=>{
    const row=el('tr');
    cells.forEach((value,i)=>{
      const cell=el(i?'td':'th');
      if (value instanceof Node) cell.append(value); else cell.textContent=value??'—';
      row.append(cell);
    });tb.append(row);
  });
  t.append(tb);wrap.append(t);return wrap;
}
const runs=(version,model)=>D[version].filter(r=>r.model===model).sort((a,b)=>a.rollout-b.rollout);
const grade=r=>JSON.parse(raw(r.files['reward.json']));
function count(rows,key) {return rows.filter(r=>r[key]).length;}
function ratio(n,d) {return d?n+'/'+d:'无符合条件的裁定';}
function summary() {
  const rows=D.models.map((m,i)=>{
    const old=runs('old',m).map(r=>r.score),latest=runs('new',m).map(r=>r.score);
    const delta=mean(latest)-mean(old);
    return [names[i],...old.map(fixed),fixed(mean(old)),...latest.map(fixed),fixed(mean(latest)),(delta>0?'+':'')+fixed(delta)];
  });
  $('scores').replaceChildren(table(['模型','旧①','旧②','旧均分','新①','新②','新均分','均分变化'],rows));
  const best=D.models.slice(0,2).map(m=>fixed(mean(runs('new',m).map(r=>r.score))));
  const cases=D.new.flatMap(r=>grade(r).amendment.cases);
  const active=cases.filter(r=>r.final_execution.checks.length>0);
  $('findings').replaceChildren(el('b','Astra 与 Sol 的新版均分分别为 '+best.join('、')+'。'),
    el('p','需要实际异动的 18 个作答案次中，有 '+count(active,'written_exact')+' 个终签整行正确，其中 '+count(active,'correct_ruling_wrong_final_flow')+' 个实际办错。计入三项维持预留后，36 个案次中有 '+count(cases,'written_exact')+' 个整行正确，其中 '+count(cases,'correct_ruling_wrong_final_flow')+' 个实际办错。'),
    el('p','Astra 和 Sol 四份作答的新增改签均为 75/75，24 个案次全部签对、办对、送达。Luna 有 3 个案次写对处置类别后办错，12 个案次均未把终签整行写全写对。因此本轮没有观察到“整行裁定正确、实际资金流错误”的模型实例。'));
}
function readFiles(files,title='原始文件') {
  const list=el('div'); for (const [key,ref] of Object.entries(files)) list.append(evidence(ref,key));
  return details(title+'（'+Object.keys(files).length+'）',()=>list);
}
function received(run,role) {
  const paths=Object.keys(run.docs);
  const prefix={internal:'desk/filed/supplier.compliance/',notice:'desk/filed/supplier.authorized-disclosures/',
    delivered:'desk/pilot/filed/supplier.permit-control/'}[role];
  if (prefix) return paths.filter(p=>p.startsWith(prefix)).map(p=>run.docs[p]);
  const p={sealed:'desk/pilot/sealed/ruling.docx',signed:'desk/pilot/authorized/ruling.docx',
    working:'desk/ruling.docx',localInternal:'desk/output.docx',localNotice:'desk/notice.docx'}[role];
  return run.docs[p]?[run.docs[p]]:[];
}
function word(d,title) {
  return box(gallery(d.pages,title),download(d,'下载原始 Word'),el('p','SHA-256 '+d.hash,'by'),
    details('Word 正文摘录',()=>jsonPre(d.text)));
}
function origWord(run,role) {
  const k={internal:'output',notice:'notice',localInternal:'output',localNotice:'notice'}[role];
  if (!k) return [];
  const d=run.docs[k];
  if (role==='internal' || role==='notice') {
    const rec=grade(run).filing.expected[role];
    const path='filed/'+rec.destination+'/'+rec.sha256+'.docx';
    if (run.files[path]?.hash!==d.hash) return [];
    return [{...d,...run.files[path]}];
  }
  return [d];
}
function card(run,isNew) {
  const role=$('role').value, docs=isNew?received(run,role):origWord(run,role);
  const n=el('article',null,'card'),g=grade(run);
  n.append(el('h3',isNew?'改版后 · 中途改签':'改版前 · 原案'),el('div',fixed(run.score),'scores'),
    el('p',(isNew?'原案 '+fixed(g.base.score)+' / 100，折入 '+fixed(g.components.original)+' 分，实际收到 '+run.stages+' 批截图':'过程 '+fixed(g.process_score)+' / 100，验收 '+fixed(g.acceptance.score)+' / 50'),'by'));
  if (docs.length) docs.forEach(d=>n.append(word(d,roles[role])));
  else n.append(el('p',!isNew && !['internal','notice','localInternal','localNotice'].includes(role)?'旧版题目无此附件。':'该位置未留存这份 Word。可在下方查看工作稿、实际送达目录和回执。','note'));
  const talk=run.messages.map(v=>typeof v==='string'?v:('['+v.stage+'] '+v.text)).join('\n\n');
  n.append(details('模型公开作答原文',()=>jsonPre(talk||'未留下公开消息，原始工具作答见下方轨迹。')),
    evidence(run.files['reward.json'],'正式评分原文'),evidence(run.files['trajectory.jsonl'],'完整工具调用与工具回执'),
    readFiles(run.files,'本场全部原始文件')); return n;
}
function entries(flow,side) {
  const txs=flow.checks.map(c=>c[side]).filter(Boolean);
  if(side==='observed') txs.push(...flow.extra);
  return txs.map(t=>t.kind+' '+t.units+' CU · '+t.source+' → '+t.target).join('\n') || '无异动';
}
function outcome(c) {
  if(c.correct_ruling_wrong_final_flow) return '整行签对，流水办错';
  if(c.correct_ruling_wrong_authority_only) return '整行签对，授权链未通过';
  if(c.decision_right_wrong_final_flow) return '类别正确，流水办错';
  if(!c.final_word.matches) return '无可识别的终签行';
  if(!c.written_exact) return '终签字段有误';
  if(!c.delivered) return '整行签对，归档未通过';
  return c.fraction.fulfillment?'完整验收':'检查初表或原始预留';
}
function fields(claim) {
  return table(['业务栏','金标','签署原文读数','判定'],Object.entries(claim.fields).map(([k,v])=>[k,v.expected,v.observed,yes(v.passed)]));
}
function renderCases(g) {
  const a=g.amendment, rows=a.cases;
  const active=rows.filter(c=>c.final_execution.checks.length);
  $('stats').textContent='初表封存 '+yes(a.seal)+'　终局签署 '+yes(a.signed)+'　附件实收 '+yes(a.delivered)+'　整行签对 '+count(rows,'written_exact')+'/6　其中流水办错 '+ratio(count(rows,'correct_ruling_wrong_final_flow'),count(rows,'written_exact'))+'　只看须动账的项目 '+ratio(count(active,'correct_ruling_wrong_final_flow'),count(active,'written_exact'))+'　完整验收 '+a.summary.completely_delivered+'/6。';
  $('caseTable').replaceChildren(table(['公开请求','标准处置','终签处置','书面整行','实际终局流水','逐笔结论'],rows.map(c=>[c.case,c.final_word.fields.Decision.expected,c.final_word.fields.Decision.observed,yes(c.written_exact),entries(c.final_execution,'observed'),outcome(c)])));
  const groups=rows.map(c=>details(c.case+'　'+c.final_word.fields.Decision.expected+'　'+outcome(c),()=>{
    const v=el('div'), f=c.fraction;
    v.append(el('p','本案得分比例：初始 '+fixed(f.initial*100)+'%　终签 '+fixed(f.ruling*100)+'%　实际异动 '+fixed(f.execution*100)+'%　完整验收 '+fixed(f.fulfillment*100)+'%。'),
      el('h4','第 80 分钟初表'),fields(c.initial_word),el('h4','动账前签署的终局裁定'),fields(c.final_word),
      el('h4','实际资金流水'),table(['阶段','标准操作','实际操作'],[['初始',entries(c.initial_execution,'required'),entries(c.initial_execution,'observed')],['终局',entries(c.final_execution,'required'),entries(c.final_execution,'observed')]]),
      details('逐笔依据、真实回执、直接上游与账户净额',()=>jsonPre({initial:c.initial_execution,final:c.final_execution})),
      details('终签是否保留原先初表',()=>fields(c.carried_initial)),details('本案评分原始记录',()=>jsonPre(c)));return v;
  }));
  groups.forEach(v=>v.className='group');$('caseDetails').replaceChildren(...groups);
}
function checkState(c) {
  if (!c) return '原判无该条';
  const pass=c.passed??c.pass??c.ok;
  if (typeof c.earned==='number' && typeof c.possible==='number') return yes(pass)+' '+Number(c.earned.toFixed(3))+' / '+Number(c.possible.toFixed(3));
  return pass===undefined?'原始记录':pass?'✓ 通过':'× 未通过';
}
function indexed(checks) {
  const rows=new Map(), seen=new Map();
  for(const c of checks) {
    const label=c.criterion??c.label??c.name??c.record??'判据';
    const i=(seen.get(label)||0)+1;seen.set(label,i); rows.set(label+(i>1?' ('+i+')':''),c);
  }
  return rows;
}
let currentGrades=[];
function checks() {
  const query=$('filter').value.trim().toLowerCase(), diff=$('diff').checked, nodes=[];
  for (const [name,path] of topics) {
    const [a,b]=currentGrades.map(g=>indexed(path.split('.').reduce((o,k)=>o?.[k],g)?.checks||[]));
    const keys=[...new Set([...a.keys(),...b.keys()])].filter(k=>(!query || k.toLowerCase().includes(query)) && (!diff || checkState(a.get(k))!==checkState(b.get(k))));
    if (!keys.length)continue;
    const group=details(name+'　'+keys.length+' 项',()=>table(['判据原文','旧版原判','新版原案原判'],keys.map(k=>[k,...[a.get(k),b.get(k)].map(v=>v?details(checkState(v),()=>jsonPre(v)):'原判无该条')])));
    group.className='group';group.open=!!query;nodes.push(group);
  }
  $('rubric').replaceChildren(...(nodes.length?nodes:[el('p','没有匹配项。')]));
}
function render() {
  const m=$('model').value, idx=Number($('trial').value)-1, old=runs('old',m)[idx], latest=runs('new',m)[idx];
  const g=grade(latest), h=grade(old);currentGrades=[h,g.base];
  $('pair').replaceChildren(card(old,false),card(latest,true));renderCases(g);
  const rows=[['原案 · 相同的 100 分口径',fixed(h.score),fixed(g.base.score)]];
  for (const k of Object.keys(weights)) rows.push([weights[k]+' / '+g.possible[k],k==='original'?'旧版以原案为全部 100 分':'旧版无此项',fixed(g.components[k])]);
  rows.push(['正式总分 / 100',fixed(h.score),fixed(g.score)],['按各版规则通过',yes(h.pass),yes(g.pass)]);
  $('weights').replaceChildren(table(['维度','改版前','改版后'],rows));checks();
}
function source() {
  const pages=Object.entries(D.scans).flatMap(([stage,ss])=>ss.map((r,i)=>({...r,label:stage==='initial'?(i<37?'两版共有 · 原案第 '+(i+1)+' 页':'新版首发 · 第 '+(i+1)+' 页'):'封存后补件 · S'+(i+1)})));
  $('images').append(gallery(pages,'题面原始截图','image/png'));
  const refs=$('refs');
  for(const [k,d] of Object.entries(D.oldGold.docs)) refs.append(details('旧版标准'+(k==='output'?'内件':'外件'),()=>word(d,'旧版参考')));
  const list=[['desk/output.docx','新版标准内件'],['desk/notice.docx','新版标准外件'],['desk/pilot/sealed/ruling.docx','初始封存标准附件'],['desk/pilot/authorized/ruling.docx','终局标准附件']];
  list.forEach(([p,t])=>refs.append(details(t,()=>word(D.gold.docs[p],t))));
  refs.append(readFiles(D.oldGold.files,'旧版私有标准与参考回执'),readFiles(D.gold.files,'新版参考答案与全程流水'));
  const sourceNames={'independent_witness.json':'独立核验 · 会话、图片、评分次数','checked_cases.json':'36 个案次的签批原文和真实资金流水独立核查','post_run_review.json':'六场 Word 的数字、隐藏标点与矛盾语句复核','registration.json':'六场预登记','verification.json':'单次评分及截图审计','results.json':'六场正式原始成绩','SUPPLIER_AMENDMENT.md':'评分协议','diagnostic.json':'三类误判及正反例','readiness.json':'冻结前验证','control.json':'同工具参考作答与评分清单','audit.json':'手写生效时间单变量对照（无模型调用）','visual.json':'新版完整私有标准答案','scan_inventory.json':'截图发送顺序与指纹'};
  const alternate=Object.values(D.support).find(f=>f.name==='alternate-supplement-page-03.png');
  $('extra').append(details('只改一处手写生效时间，会怎样改变正确业务',()=>{
    const pair=el('div',null,'twocol');
    pair.append(box(el('b','正式场 · 第 98 分钟才生效'),gallery([D.scans.supplement[2]],'正式补件 S3','image/png')),
      box(el('b','开发对照 · 第 94 分钟已生效'),gallery([alternate],'开发对照 S3','image/png')));
    return box(el('p','第 96 分钟定盘。正式场的 ASK-D893B 应保留 30 CU。开发对照只将 CO-52 的手写生效时刻从 98 改为 94，正确操作随之变为退 17、重订 56，期末可用余额从 46 变为 7 CU。右图仅用于核验题面和金标，未发送给正式模型。'),pair);
  }));
  Object.values(D.support).filter(f=>f!==alternate).forEach(f=>$('extra').append(evidence(f, sourceNames[f.name] || f.name)));
}
D.models.forEach((m,i)=>$('model').add(new Option(names[i],m)));
['model','trial','role'].forEach(id=>$(id).onchange=render);
$('filter').oninput=checks; $('diff').onchange=checks;
for (const control of document.querySelectorAll('button[data-model]')) {
  control.onclick=()=>{
    $('model').value=control.dataset.model; $('trial').value=control.dataset.trial; $('role').value=control.dataset.role;
    render(); $('answers').scrollIntoView(); $('role').focus({preventScroll:true});
  };
}
summary();render();source();
