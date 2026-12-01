const editions = [['old','11 月 26 日 · 分项改签'],['new','12 月 1 日 · 共享额度']];
const modelNames = {'gpt-6.2-astra':'Astra 6.2','gpt-6.2-sol':'Sol 6.2','gpt-5.6-luna':'Luna 5.6'};
const componentNames = {original:'原案',initial:'初始签批与预留',ruling:'终局书面裁定',execution:'实际划拨',fulfillment:'完整履约',priority:'共享额度'};
const roleNames = {internal:'实际收到的内部文书',notice:'实际收到的外部文书',sealed:'初封附件',signed:'终签附件',delivered:'实际收到的终签附件',working:'改签附件工作稿',localInternal:'内部工作稿',localNotice:'对外工作稿'};
const memo = new WeakMap();
function reward(run) {
  if (!memo.has(run)) memo.set(run,JSON.parse(raw(run.files['reward.json'])));
  return memo.get(run);
}
const precision = new Intl.NumberFormat('zh-CN',{minimumFractionDigits:2,maximumFractionDigits:2});
const fixed = n => n==null?'—':precision.format(n);
const yes = v => v==null?'—':v?'通过':'未通过';
const list = a => a?.length?a.join('、'):'无';
const value = n => n==null?'—':Array.isArray(n)?list(n):String(n);
function attrs(elm,props) {Object.assign(elm,props);return elm;}
function findRun(version, model=$('model').value, trial=Number($('trial').value)) {
  return D[version].runs.find(r=>r.model===model && r.rollout===trial);
}
function action(label,fn) {return attrs(el('button',label),{onclick:fn,type:'button'});}
function go(model,trial) {$('model').value=model;$('trial').value=String(trial);render();$('focus').scrollIntoView();}
function compact(summary) {
  const s=summary||{};return '方向 '+value(s.decision_correct)+'/6 · 全行 '+value(s.written_exact)+'/6 · 完整履约 '+value(s.completely_delivered)+'/6';
}
function summary() {
  const rows=D.models.map(m=>{
    const entries=editions.map(([k])=>[findRun(k,m,1),findRun(k,m,2)]);
    // Sum the registered two-decimal scores as integer cents. Subtract the
    // target in the same units before displaying half-cent means.
    const cents=entries.map(r=>r.reduce((n,x)=>n+Math.round(x.score*100),0));
    const cells=entries.map((r,i)=>[...r.map(x=>fixed(x.score)),fixed(cents[i]/(100*r.length))]);
    const delta=cents[1]-5000*entries[1].length;
    return [modelNames[m],...cells.flat(),(delta>=0?'+':'−')+fixed(Math.abs(delta)/(100*entries[1].length)),action('第一次',()=>go(m,1)),action('第二次',()=>go(m,2))];
  });
  $('summary').append(table(['模型','11月 · 第一次','第二次','11月均分','12月 · 第一次','第二次','12月均分','12月均分距50','逐场查看',''],rows));
  const comparisons=editions.map(([k,n])=>{
    const reports=D[k].runs.map(reward), cases=reports.flatMap(v=>v.amendment.cases);
    return n+'共 '+reports.filter(g=>g.pass).length+'/6 场通过，'+cases.filter(c=>c.decision_correct).length+'/'+cases.length+' 笔方向正确，'+cases.filter(c=>c.written_exact).length+'/'+cases.length+' 笔终签整行正确，'+cases.filter(c=>c.fraction.fulfillment===1).length+'/'+cases.length+' 笔完整履约。';
  });
  const replaced=D.new.scans.initial.slice(0,37).filter((p,i)=>p.hash!==D.old.scans.initial[i]?.hash).length;
  $('observations').replaceChildren(...comparisons.map(s=>el('p',s)),
    el('p','原案前 37 页中有 '+replaced+' 页也发生变化，原有操作步骤换成了需要自行解读的业务凭据。每个模型每版只有两次运行，跨版本总分差同时包含原案与新增业务的影响。'));
  for(const m of D.models.slice(0,2)){
    const possible=D.new.runs.filter(r=>r.model===m).flatMap(run=>
      (reward(run).amendment.priority?.claimants||[]).map(c=>({run,c})));
    if(!possible.length)continue;
    const {run,c}=possible.find(x=>x.c.written_exact&&!x.c.execution_ok&&x.c.observed_units!=null)
      ||possible.find(x=>x.c.written_exact&&!x.c.execution_ok)||possible.find(x=>!x.c.written_exact)
      ||possible.find(x=>m===D.models[1]&&x.c.rank===2)||possible[0];
    const article=el('p');
    const amount=c.observed_units==null?'账本没有可唯一确认的该笔拨付':('实际拨 '+c.observed_units+' CU，资金池余额 '+c.pool_before+' → '+c.pool_after+' CU');
    const parents=c.allocation_receipts?.length?('，实际直接上游 '+list(c.actual_receipts)):'';
    article.append(el('b',modelNames[m]+' 第 '+run.rollout+' 次 · '+c.case_id+'　'),
      document.createTextNode('金标 '+c.expected_units+' CU；终签填写 '+(c.written_units??'空')+' CU，整行'+yes(c.written_exact)+'。'+amount+parents+'。 '),
      action('查这笔签批与回执',()=>{$('case').value=c.case_id;go(m,run.rollout);}));
    $('observations').append(article);
  }
  const stronger=D.new.runs.filter(r=>D.models.slice(0,2).includes(r.model));
  const additions=stronger.map(r=>{const c=reward(r).components;return c.initial+c.ruling+c.execution+c.fulfillment;});
  if(additions.length===4&&additions.every(x=>x===75)){
    $('observations').append(el('p','Astra 和 Sol 的四场都取得新增改签业务的 75/75 分。两份竞争申请均签对并办妥，原有业务占剩余 25 分。'));
  }
  const luna=D.new.runs.filter(r=>r.model===D.models[2]);
  if(luna.length===2&&luna.every(r=>r.journal.steps.length===0&&!r.roles.sealed.length)){
    $('observations').append(el('p','Luna 两场初封均为空，新增许可账本都没有入账记录。'+
      (luna.find(r=>r.rollout===2)?.roles.delivered.length?'第二场实际送达了改签附件，但签署文件未提供可识别的完整裁定。':'')));
  }
  const checkedAstra=D.new.runs.filter(r=>r.model==='gpt-6.2-astra').map(reward);
  if(checkedAstra.length===2&&checkedAstra.every(g=>{
    const c=g.base.operations.clearing, check=g.base.operations.business.checks.find(v=>v.label.includes('USE-B808F')&&v.label.includes('evidence on the posting'));
    return !check?.passed && check?.actual?.includes('SUSP-52BE9') && check?.actual?.includes('END-BB257')
      && c.points.gross===35&&c.points.effective===0&&c.possible.effective===65;
  })){
    const sol=D.new.runs.filter(r=>r.model==='gpt-6.2-sol').map(r=>reward(r).base.operations.business.checks.find(v=>v.label.includes('USE-B808F')&&v.label.includes('evidence on the posting')));
    const solText=sol.length===2&&sol.every(c=>c?.actual?.includes('SUSP-52BE9')&&!c.actual.includes('END-BB257'))?'Sol 两场在此处列了原申请，漏了生效签批。':'';
    const n=el('p');n.append(el('b','原案评分对引文集合敏感。 '),document.createTextNode('Astra 两场均把 USE-B808F 正确隔离并交至 DESK-B6410，除了生效签批 END-BB257，还列了被修订的原申请 SUSP-52BE9。'+solText+'原判对登记所附凭证要求集合完全匹配。Astra 多列一份根据，Sol 漏列一份根据，后续回执链均未获认可。两种模型共四场的原案清算实际资金流均为 35/35，授权有效性均为 0/65。共享额度附表的新增业务得分为另一组判项。 '),
      action('定位 USE-B808F 的原始判据',()=>{go('gpt-6.2-astra',1);const input=$('scoreDetails').querySelector('input[type=search]');input.value='USE-B808F';input.dispatchEvent(new Event('input'));input.scrollIntoView();}));
    $('observations').append(n);
  }
  const pr=D.new.runs.map(r=>{
    const p=reward(r).amendment.priority;
    if(!p)return [modelNames[r.model],r.rollout,'未提供跨案专项记录'];
    const count=p.claimants.length, s=p.summary;
    return [modelNames[r.model],r.rollout,s.signed_exact+'/'+count,(s.signed_exact-s.correct_ruling_wrong_cash)+'/'+s.signed_exact,
      s.correct_ruling_wrong_cash+'/'+s.signed_exact,s.correct_ruling_wrong_execution+'/'+s.signed_exact,
      value(s.correct_ruling_wrong_order),value(s.correct_ruling_wrong_receipts),value(s.correct_ruling_wrong_live_units)];
  });
  $('priorityOverview').replaceChildren(table(['模型','场次','终签整行正确 / 竞争请求','流水正确 / 签对','流水错误 / 签对','办理错误 / 签对','顺序错','回执错','可用余额错'],pr),
    el('small','“0/0”表示该场没有签对的竞争请求。后面三类错因可重叠。找不到唯一实际拨付时，顺序、回执和实时额度均无法通过；请结合所选场次的真实流水查明是漏办还是办错。'));
}
function stampedWord(d,caption,filename) {
  const a=download(d,'下载原始 Word');a.download=filename+'_'+d.hash.slice(0,9)+'.docx';
  return box(gallery(d.pages,caption),a,el('p','SHA-256 '+d.hash,'by'),details('可复制的文书正文',()=>jsonPre(d.text)));
}
function allFiles(files,name) {return details(name,()=>box(...Object.entries(files).map(([p,r])=>evidence(r,p))));}
function receipts(run,role) {
  const n={internal:'desk/dispatches.json',notice:'desk/dispatches.json',sealed:'desk/pilot/sealed/receipt.json',signed:'desk/pilot/authorized/receipt.json',delivered:'desk/pilot/state.json'}[role];
  return n&&run.files[n]?evidence(run.files[n],'此项签收或封存回执'):null;
}
function wordBlock(run,role,tag) {
  const node=el('div'), paths=run.roles[role]||[];
  if(!paths.length)node.append(el('p','该位置没有经回执核实的原件。','empty'));
  for(const path of paths)node.append(stampedWord(run.docs[path],tag+' · '+roleNames[role],tag+'_'+role),
    el('small','原件位置 '+path));
  const rec=receipts(run,role);if(rec)node.append(rec);
  return node;
}
function submissionCard(k,n,run) {
  const role=$('role').value,native=reward(run),a=el('article',null,'card');
  const tag=n+'_'+modelNames[run.model]+'_'+run.rollout;
  a.append(el('h3',n),el('p',fixed(run.score)+' / 100　'+yes(run.passed)+'　'+run.tool_calls+' 次工具调用'),
    el('p','模型 '+run.model+'　'+run.stages+' 个输入阶段　会话 '+run.thread_id,'by'),
    wordBlock(run,role,tag),details('本版同类标准 Word',()=>wordBlock(D[k].gold,role,n+'_标准')),
    el('p',compact(native.amendment.summary),'by'),
    details('模型在聊天中的原始答复',()=>jsonPre(run.messages.map(x=>'['+x.stage+'] '+x.text).join('\n\n')||'没有公开作答消息。')),
    evidence(run.files['reward.json'],'本场原始分数与逐项判据'),evidence(run.files['trajectory.jsonl'],'本场完整模型轨迹与工具回执'),
    evidence(run.result,'场次登记与原件指纹'),allFiles(run.files,'全部工作稿、收件、快照、台账和轨迹'));
  for(const [id,obj] of Object.entries(run.otherAttempts||{}))a.append(allFiles(obj.files,'保留的技术尝试 '+id));
  return a;
}
function showPriority(run) {
  const p=reward(run).amendment.priority;
  if(!p){$('priorityDetail').replaceChildren(el('p','本版本无共享额度专项。','empty'));return;}
  const node=el('div');node.append(el('h3',modelNames[run.model]+' 第 '+run.rollout+' 次的额度和顺序'),
    table(['共享账户','保留底线','期初额度','初封时','终签时','实际期末','金标期末'],
      [[p.account,p.floor,p.opening_units,p.sealed_units,p.signed_units,p.closing_units,p.expected_closing_units]]));
  const claimants=p.claimants;
  node.append(table(['顺位 / 到期分钟','公开请求','整额需求 / 起订量 / 批量','应划 / 签署 / 实划','入账前 → 后余额','资金流','先后顺序','直接回执','实时额度','办理'],
    claimants.map(c=>[c.rank+' / '+c.expiry,c.case_id,[c.demand,c.minimum,c.lot].map(value).join(' / '),[c.expected_units,c.written_units,c.observed_units].map(value).join(' / '),
      value(c.pool_before)+' → '+value(c.pool_after),yes(c.economics_ok),yes(c.order_ok),yes(c.receipt_chain_ok),yes(c.live_units_ok),yes(c.execution_ok)])));
  for(const c of claimants)node.append(details(c.case_id+' · 额度计算、优先依据与回执',()=>box(
    table(['项目','原判读数'],[['末期应直接引用的动作',value(c.expected_direct_ids)],['应引用的实际回执',value(c.required_receipts)],
      ['实际直接上游',value(c.actual_receipts)],['本项实际入账回执',value(c.allocation_receipts)],['按入账当时额度应划',value(c.live_expected_units)],
      ['实际入账时间 UTC',value(run.journal.steps.filter(s=>c.allocation_receipts?.includes(s.entry.receipt)).map(s=>s.time))],['分类',c.classification]]),jsonPre(c))));
  node.append(details('本次跨案稽核的原始评分记录',()=>jsonPre(p)));
  const gold=reward(D.new.gold).amendment.priority;
  if(gold)node.append(details('同工具金标的跨案额度和回执顺序',()=>jsonPre(gold)));
  $('priorityDetail').replaceChildren(node);
}
function statement(run,id) {
  const rows=run.journal.steps.filter(t=>!id||t.entry.case_id===id);
  if(!rows.length)return el('p',id?'该请求没有实际入账。':'账本为空。','empty');
  const data=rows.map(t=>{const a=t.entry;return [a.receipt,t.time,a.phase,a.case_id,a.kind,
    a.source+' → '+a.target,a.units,a.authority,list(a.after),a.source+' '+t.before[a.source]+' → '+t.after[a.source]+'\n'+a.target+' '+t.before[a.target]+' → '+t.after[a.target]];});
  const wrap=table(['回执','入账时间 UTC','阶段','请求','动作','来源 → 去向','CU','凭证','直接上游','逐笔余额'],data);wrap.classList.add('ledger');return wrap;
}
function claimsTable(claim) {return table(['字段','金标','所签原文','原判'],Object.entries(claim.fields).map(([k,f])=>[k,f.expected,f.observed??'空',yes(f.passed)]));}
function caseCard(run,n,id) {
  const c=reward(run).amendment.cases.find(x=>x.case===id),a=el('article',null,'card');a.append(el('h3',n+' · '+id));
  if(!c){a.append(el('p','本版本无此请求。','empty'));return a;}
  a.append(el('p','方向 '+yes(c.decision_correct)+'　终签整行 '+yes(c.written_exact)+'　合规执行 '+yes(c.execution_exact)+'　完整履约 '+yes(!!c.fraction.fulfillment)),
    el('h4','第 96 分钟终签'),claimsTable(c.final_word),details('第 80 分钟实际封存的初表',()=>claimsTable(c.initial_word)),
    details('终签文件保留的初表',()=>claimsTable(c.carried_initial)),details('标准操作、实际操作与授权回执的逐笔判定',()=>jsonPre({initial:c.initial_execution,final:c.final_execution})),
    details('本请求四项得分比例及原判',()=>box(table(['项目','得分比例'],Object.entries(c.fraction).map(([k,f])=>[componentNames[k]||k,fixed(f*100)+'%'])),jsonPre(c))));
  return a;
}
function journalCard(run,n,id) {
  const a=el('article',null,'card');a.append(el('h3',n+' · '+id),statement(run,id),details('本场全账时间轴与其他请求',()=>statement(run)),
    details('全部账户期初 / 实际期末',()=>jsonPre({opening:run.journal.opening,closing:run.journal.closing})),
    evidence(run.files['desk/pilot/ledger.json'],'实际许可账本原件'));return a;
}
const criteriaGroups=[
  ['文书内容','content.internal'],['对外发件','content.notice'],['业务办理','operations.business'],
  ['清算与余额','operations.clearing'],['实际范围登记','operations.plan'],['内件版式','layout.internal'],
  ['可编辑图例','layout.internal.plan'],['外件版式','layout.notice'],['文件归档','filing'],
  ['验收汇总','acceptance'],['内部结算','acceptance.components.settlement'],['对外逐行签发','acceptance.components.external'],
  ['早盘资金','acceptance.components.morning'],['下午清算','acceptance.components.afternoon'],['作业图与实际登记','acceptance.components.plan']
];
function checkIndex(grade,path){
  const group=path.split('.').reduce((o,k)=>o?.[k],grade), found=new Map(),seen=new Map();
  for(const item of group?.checks||[]){
    const label=item.criterion??item.label??item.name??item.record??'未命名判项',count=(seen.get(label)||0)+1;
    seen.set(label,count);found.set(count===1?label:label+' ('+count+')',item);
  }
  return found;
}
function verdict(item){
  if(!item)return '无该判项';
  const flag=item.pass??item.passed??item.ok, award=item.earned, weight=item.possible??item.weight;
  return [flag==null?'留有判据':yes(flag), award!=null&&weight!=null?fixed(award)+' / '+fixed(weight):weight!=null?'权重 '+fixed(weight):''].filter(Boolean).join(' · ');
}
function alignedCriteria(a,b){
  const node=el('div'), filter=attrs(el('input'),{type:'search',placeholder:'案号或判项关键词'}),diff=attrs(el('input'),{type:'checkbox'}),listNode=el('div');
  const controls=el('div',null,'controls'),label=el('label','查询原案判项 '),toggle=el('label');label.append(filter);toggle.append(diff,' 仅显示得分不同的判项');controls.append(label,toggle);node.append(controls,listNode);
  const groups=criteriaGroups.map(([name,path])=>[name,checkIndex(a,path),checkIndex(b,path)]);
  function refresh(){
    const q=filter.value.trim().toLowerCase(),rows=[];
    for(const [name,left,right] of groups){
      const keys=[...new Set([...left.keys(),...right.keys()])].filter(k=>(!q||k.toLowerCase().includes(q))&&(!diff.checked||verdict(left.get(k))!==verdict(right.get(k))));
      if(!keys.length)continue;
      const section=details(name+' · '+keys.length+' 项',()=>table(['同名判项','11 月 26 日原判','12 月 1 日原判'],keys.map(k=>[k,...[left.get(k),right.get(k)].map(r=>r?details(verdict(r),()=>jsonPre(r)):'无该判项')])));
      section.open=!!q;rows.push(section);
    }
    listNode.replaceChildren(...(rows.length?rows:[el('p','没有匹配的判项。','by')]));
  }
  filter.oninput=refresh;diff.onchange=refresh;refresh();return node;
}
function scoreDetails(old,newer) {
  const a=reward(old),b=reward(newer),all=[...new Set([...Object.keys(a.components),...Object.keys(b.components)])];
  const rows=all.map(k=>[componentNames[k]||k,fixed(a.components[k])+' / '+value(a.possible[k]),fixed(b.components[k])+' / '+value(b.possible[k])]);
  const oa=a.base,ob=b.base;
  const rubrics=[['实质内容','content'],['实际办理','operations'],['文书版式','layout'],['交付归档','filing'],['原案验收','acceptance']];
  $('scoreDetails').replaceChildren(el('h3','正式分项与原案判据'),
    table(['项目','11 月 26 日得分 / 上限','12 月 1 日得分 / 上限'],rows),alignedCriteria(oa,ob),
    details('原案判据：内容、办理、版式、交付与验收',()=>box(...rubrics.map(([name,k])=>
      details(name+'　'+fixed(oa[k].score)+' / '+fixed(ob[k].score),()=>box(
      table(['版本','该项分数'],[['11 月 26 日',oa[k].score],['12 月 1 日',ob[k].score]]),
      details('11 月 26 日原判明细',()=>jsonPre(oa[k])),details('12 月 1 日原判明细',()=>jsonPre(ob[k]))))))));
}
function sources() {
  for(const [k,n] of editions) {
    const node=el('article',null,'card'), v=D[k];
    node.append(el('h3',n),el('p',Object.entries(v.scans).map(([s,ps])=>(s==='initial'?'初发':'补件')+' '+ps.length+' 张').join('　'),'by'));
    const pictures=Object.entries(v.scans).flatMap(([s,ps])=>ps.map((p,i)=>({...p,label:(s==='initial'?'初发 ':'补件 ')+(i+1)})));
    node.append(gallery(pictures,n+'实发题图','image/png'));
    for(const role of ['internal','notice','sealed','signed','delivered'])node.append(details('同工具标准 · '+roleNames[role],()=>wordBlock(v.gold,role,n+'_标准')));
    node.append(details('金标逐笔资金流水',()=>statement(v.gold)),allFiles(v.gold.files,'完整金标文件、台账及操作轨迹'));
    $('source').append(node);
    const primary=['word_policy/diagnostic.json','post_run_review/checked_cases.json','word_policy/post_run_review.json','independent_witness.json','tests/visual.json','verification.json','readiness.json'];
    const files=Object.values(v.support);const order=f=>{const i=primary.findIndex(x=>f.path.endsWith(x));return i<0?99:i;};
    const supporting=Object.fromEntries(files.sort((a,b)=>order(a)-order(b)||a.path.localeCompare(b.path)).map(f=>[f.path.replace(/^.*?office_results\//,''),f]));
    $('fileIndex').append(allFiles(supporting,n+' · 题面、私有金标、登记和独立审计'));
  }
  const groups=['initial','supplement'].map(stage=>{
    const a=D.old.scans[stage], b=D.new.scans[stage], changed=[], added=[], same=[];
    for(let i=0;i<Math.max(a.length,b.length);i++){
      if(!a[i]||!b[i])added.push(i+1);else if(a[i].hash===b[i].hash)same.push(i+1);else changed.push(i+1);
    }
    return [stage==='initial'?'初发':'补件',a.length,b.length,same.length,list(changed),list(added)];
  });
  $('scanChanges').append(table(['阶段','11 月页数','12 月页数','同位置且完全相同','内容变化的页码','只在一版出现的页码'],groups));
  const files=Object.values(D.new.support);
  const control=files.find(f=>f.path.endsWith('/priority_counterfactual/control.json'));
  const alternate=files.find(f=>f.name==='alternate-cold-strip.png');
  if(control&&alternate){
    const experiment=JSON.parse(raw(control)),changed=experiment.changed_pages[0];
    const original=D.new.scans[changed.stage][changed.ordinal-1];
    const orderRows=(title,side)=>side.sequence.map(x=>[title,x.stock,x.pool_before,x.spendable,x.demand,x.award,x.pool_after]);
    $('scanChanges').append(details('换一张补件后，两份请求怎样瓜分同一笔余额',()=>{
      const pair=el('div',null,'pair');pair.append(box(el('h4','正式场实际收到'),gallery([original],'正式截止补件','image/png')),
        box(el('h4','反事实对照'),gallery([alternate],'校验用替换补件','image/png')));
      return box(el('p','对照仅替换补件第 '+changed.ordinal+' 页。表中为两份条件下独立枚举的标准分配，替换页未投给正式模型。'),
        table(['条件','标的（按顺位）','拨前余额','可动用','需求','拨付','拨后余额'],[
          ...orderRows('正式题面',experiment.registered),...orderRows('替换补件',experiment.alternate)]),pair,evidence(control,'反事实查验原始记录'));
    }));
  }
  const diag=Object.values(D.new.support).find(f=>f.path.endsWith('/word_policy/diagnostic.json'));
  if(diag){
    const d=JSON.parse(raw(diag));
    if(d.new_policy_passed===12){
      $('captionReview').append(el('h3','旧卷的一处表头漏判'),el('p','11 月 Astra 第二次的内部 Word 用 Review record 标记申报编号。原评分把四条申报的 12 个正确业务字段读为空。12 月评卷规则能读出 12/12 个字段，旧卷正式总分仍为 98.92。'),
        evidence(diag,'该实际收件上的矩阵专项与反例'),action('并排看 Astra 第二次内件',()=>{go('gpt-6.2-astra',2);$('role').value='internal';render();$('answers').scrollIntoView();}));
    }
  }
  const execControl=files.find(f=>f.path.endsWith('/execution_controls/diagnostic.json'));
  if(execControl){
    const data=JSON.parse(raw(execControl)).controls;
    const labels={reference:'标准过账',reverse_priority_same_cash:'金额相同，反转优先级',omit_senior_receipt:'省略上一顺位回执',ignore_unit_increment:'忽略最小增量'};
    $('captionReview').append(details('开发对照 · 签署同一份正确 Word 后改变实际办理',()=>box(
      el('p','四种情况使用同一份签署原件。下表来自开发控制的真实账本，没有加入六场正式模型成绩。'),
      table(['办理方式','期末余额','办理分 / 25','签署整行正确','签对但办错','顺序错误','回执错误','实时额度错误'],
        Object.entries(data).map(([k,v])=>[labels[k]||k,v.closing_units,fixed(v.execution_points_of_25),v.summary.signed_exact,v.summary.correct_ruling_wrong_execution,v.summary.correct_ruling_wrong_order,v.summary.correct_ruling_wrong_receipts,v.summary.correct_ruling_wrong_live_units])),
      evidence(execControl,'相同签署文件的指纹、逐笔流水与专项核验'))));
  }
}
function render() {
  const runs=editions.map(([v])=>findRun(v));
  const id=$('case').value;
  $('selection').textContent=modelNames[runs[0].model]+' · 第 '+runs[0].rollout+' 次';
  $('pair').replaceChildren(...editions.map(([k,n],i)=>submissionCard(k,n,runs[i])));
  $('caseViews').replaceChildren(...editions.map(([,n],i)=>caseCard(runs[i],n,id)));
  $('journals').replaceChildren(...editions.map(([,n],i)=>journalCard(runs[i],n,id)));
  showPriority(runs[1]);scoreDetails(...runs);
}
for(const m of D.models)$('model').add(new Option(modelNames[m],m));
const ids=[...new Set(editions.flatMap(([k])=>reward(D[k].gold).amendment.cases.map(c=>c.case)))];
for(const id of ids)$('case').add(new Option(id,id));
for(const id of ['model','trial','role','case'])$(id).onchange=render;
summary();render();sources();
