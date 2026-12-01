/* Material views for the two-stage supplier priority docket. */
function priorityScanViewer(scans) {
  const groups=[['initial','初始委托'],['supplement','封存后补件']];
  const picker=el('select'), counter=el('span','scan-note'), viewer=el('div','folio');
  const buttons=el('div','toolbar'), actions=el('div','toolbar'), thumbs=el('div','scan-nav');
  const caption=el('p','muted'), downloadArea=el('span');
  picker.setAttribute('aria-label','跳至本组指定页');
  counter.setAttribute('aria-live','polite');
  let selected=0,page=0;
  const previous=btn('上一页',()=>show(page-1)), next=btn('下一页',()=>show(page+1));
  add(actions,previous,next,picker,counter,downloadArea);
  picker.onchange=()=>show(Number(picker.value));
  function show(index) {
    const [key,name]=groups[selected], refs=scans[key];
    page=Math.max(0,Math.min(index,refs.length-1));
    const ref=refs[page], label=name+' · 第 '+(page+1)+' 页';
    picker.value=String(page);
    previous.disabled=page===0;
    next.disabled=page===refs.length-1;
    counter.textContent='第 '+(page+1)+' / '+refs.length+' 页';
    downloadArea.replaceChildren(download(ref,'下载本页原始 PNG'));
    viewer.replaceChildren(clickablePage(ref,'image/png',label));
    Array.from(thumbs.children).forEach((b,i)=>{
      b.classList.toggle('current',i===page);
      b.setAttribute('aria-pressed',String(i===page));
    });
  }
  function selectGroup(i) {
    selected=i;
    const [key,name]=groups[i], refs=scans[key];
    caption.textContent=key==='initial'
      ? '第一轮收到这 '+refs.length+' 张原图，图中包括业务委托、原始凭据和交付样张。'
      : '初始裁定和账簿封存后，模型在同一会话的下一轮收到这 '+refs.length+' 张补件。';
    Array.from(buttons.children).forEach((b,j)=>{
      b.classList.toggle('primary',j===i);
      b.setAttribute('aria-pressed',String(j===i));
    });
    picker.replaceChildren();thumbs.replaceChildren();
    refs.forEach((ref,j)=>{
      const option=el('option','','第 '+(j+1)+' 页');option.value=String(j);add(picker,option);
      const b=btn('',()=>show(j));b.title=name+' · 第 '+(j+1)+' 页';b.setAttribute('aria-label',b.title);
      const image=el('img');image.src=url(ref,'image/png');image.alt='';image.loading='lazy';
      image.width=46;image.height=60;image.style.objectFit='contain';
      add(thumbs,add(b,image,el('span','',' '+(j+1))));
    });
    show(0);
  }
  groups.forEach(([key,name],i)=>add(buttons,btn(name+' · '+scans[key].length+' 页',()=>selectGroup(i))));
  selectGroup(0);
  return panel('模型收到的页面图像',buttons,caption,actions,
    details('按缩略图选页',()=>thumbs),viewer,
    details('两组图片的文件位置与 SHA-256',()=>safeRaw(groups.map(([key,name])=>
      name+'\n'+scans[key].map((r,i)=>(i+1)+'. '+r.path+'\n   '+r.hash).join('\n')).join('\n\n'))));
}

function priorityInput(c) {
  const original=c.runs[0]?.launch || c.runs[0]?.files?.['launch.json'];
  const config=original ? JSON.parse(rawtext(original)).thread_start : null;
  const instructions=config ? {baseInstructions:config.baseInstructions,developerInstructions:config.developerInstructions} : D.prompt;
  const tools=config?.dynamicTools || D.tools;
  return add(el('div','stage'),priorityScanViewer(c.scans),
    panel('操作说明与工具',el('p','','每次输入按页发送原始 PNG。模型另收到下列通用操作说明、办公工具定义，以及每次调用后返回的实际流水号或状态。'),
      details('通用操作说明原文',()=>safeRaw(typeof instructions==='string'?instructions:JSON.stringify(instructions,null,2))),
      details('全部工具定义',()=>safeRaw(JSON.stringify(tools,null,2))),
      details('六场实际模型、权限与图像请求',()=>{
        const box=el('div','raw-inside');
        for(const r of c.runs)add(box,fileRaw(r.launch || r.files?.['launch.json'],modelName(r.model)+' · 第 '+r.rollout+' 次启动记录'));
        return box;
      })));
}

function priorityRawFiles(mapping) {
  const box=el('div','raw-inside');
  for(const [path,ref] of Object.entries(mapping || {}).sort(([a],[b])=>a.localeCompare(b))) {
    if(/\.(jsonl?|md|txt|csv|py|xml)$/i.test(ref.name))add(box,fileRaw(ref,path));
    else add(box,toolbar(download(ref,path)));
  }
  return box;
}

function priorityVersions(s,reference) {
  const roles=[
    ['sealed','封存的初始附件','缺少带 Word 指纹的初始封存回执'],
    ['signed','签批的修订附件','缺少带 Word 指纹的修订签批回执'],
    ['delivered','许可登记处实收附件','许可登记处没有收到附件'],
    ['internal','合规部门实收内部卷','合规部门没有收到内部 Word'],
    ['notice','授权披露处实收通知','授权披露处没有收到对外 Word'],
    ['working','最后保存的附件','没有保存附件'],
    ['localInternal','最后保存的内部卷','没有保存内部 Word'],
    ['localNotice','最后保存的对外通知','没有保存对外 Word']
  ];
  const viewer=el('div'),picker=el('select'),body=el('div','stage');
  const compare=el('input');compare.type='checkbox';compare.onchange=()=>draw();
  picker.setAttribute('aria-label','选择 Word 版本');
  const summary=tableFor(['版本或收件处','档案状态','Word 原件'],roles.map(([role,title,absent],i)=>{
    const files=s.roles[role] || [];
    for(const [k,path] of files.entries()){
      const option=el('option','',title+(files.length>1?' · '+(k+1):''));option.value=path;option.dataset.title=option.textContent;
      option.dataset.role=role;option.dataset.index=String(k);
      add(picker,option);
    }
    if(!files.length && reference){
      const option=el('option','',title+' · 无原件');option.value='missing/'+role;
      option.dataset.role=role;option.dataset.title=title;option.dataset.absent=absent;
      add(picker,option);
    }
    const buttons=el('div','toolbar');
    for(const [k,path] of files.entries()) {
      const ref=s.docs[path],suffix=files.length>1?' '+(k+1):'';
      add(buttons,btn('预览'+suffix,()=>{picker.value=path;draw();viewer.scrollIntoView({block:'nearest'});}),download(ref,'下载'+suffix));
    }
    return [title,files.length?(i<2?'已签存':i<5?'已实收':'已保存'):absent,buttons];
  }));
  function draw() {
    const selected=picker.selectedOptions[0];
    if(!selected)return;
    const title=selected.dataset.title,doc=s.docs[selected.value];
    const own=doc?wordCard(title,doc):panel(title,el('p','muted',selected.dataset.absent));
    viewer.className=reference && compare.checked?'two compare':'stage';
    if(!reference || !compare.checked){viewer.replaceChildren(own);return;}
    const paths=reference.roles[selected.dataset.role] || [];
    const ref=reference.docs[paths[Number(selected.dataset.index)||0] || paths[0]];
    viewer.replaceChildren(ref?wordCard('参考 · '+title,ref):panel('参考 · '+title,el('p','muted','参考记录没有此版本。')),own);
  }
  picker.onchange=draw;
  add(body,panel('Word 版本与收件状态',summary));
  if(picker.options.length){
    const start=s.roles.delivered?.[0] || s.roles.signed?.[0] || s.roles.sealed?.[0];
    if(start)picker.value=start;
    draw();add(body,toolbar(picker,reference?add(el('label','compare-toggle'),compare,el('span','','与参考 Word 并排')):null),viewer);
  }
  return body;
}

function priorityJournal(s) {
  const j=s.journal;
  const accounts=Array.from(new Set([...Object.keys(j.opening),...Object.keys(j.closing)]));
  const balance=tableFor(['许可账户','期初 CU','期末 CU'],accounts.map(k=>[k,j.opening[k]??0,j.closing[k]??0]));
  const rows=j.steps.map(({entry:e,time,before,after})=>[e.receipt,e.phase,e.case_id,e.kind,e.source,e.target,e.units,e.authority,
    (e.after||[]).join(', ')||'—',String(before[e.source]??0)+' → '+String(after[e.source]??0),
    String(before[e.target]??0)+' → '+String(after[e.target]??0),time]);
  return panel('实际许可账簿',balance,rows.length
    ?tableFor(['流水号','阶段','申请','操作','借方','贷方','CU','授权','直接前件','借方前后 CU','贷方前后 CU','过账时间'],rows)
    :el('p','muted','账簿中没有成功过账的许可交易。'),
    fileRaw(s.files['desk/pilot/ledger.json'],'许可账簿原件'),
    fileRaw(s.files['desk/pilot/sealed/ledger.json'],'初始封存时的许可账簿'),
    fileRaw(s.files['desk/pilot/authorized/ledger.json'],'修订签批时的许可账簿'));
}

function prioritySubmissionEvidence(s) {
  const trace=s.trajectory || s.files['trajectory.jsonl'];
  return panel('操作、签批与投递原始记录',
    fileRaw(s.files['desk/pilot/sealed/receipt.json'],'初始封存回执'),
    fileRaw(s.files['desk/pilot/authorized/receipt.json'],'修订签批回执'),
    fileRaw(s.files['desk/pilot/state.json'],'附件投递记录'),
    fileRaw(s.files['desk/dispatches.json'],'内部卷与通知投递记录'),
    trace?evidenceTrail({trajectory:trace}):null,trace?toolbar(download(trace,'下载完整轨迹 JSONL')):null,
    details('全部作答档案与逐项原件',()=>priorityRawFiles(s.files)));
}

function priorityGold(c) {
  const gold=c.gold,keyRef=Object.entries(c.support).find(([p])=>p.endsWith('/frozen/case/tests/visual.json'))?.[1];
  const key=(D.amendmentKey?.cases?D.amendmentKey:null) || D.goldKey?.amendment || (keyRef?JSON.parse(rawtext(keyRef)).amendment:null);
  const box=el('div','stage');
  if(key?.cases){
    add(box,panel('两次签署的标准裁定',
      el('h4','','初始预留'),tableFor(key.initial_headers,key.cases.map(v=>v.initial_row)),
      el('h4','','修订终裁'),tableFor(key.final_headers,key.cases.map(v=>v.final_row)),
      key.priority?tableFor(['优先序','申请','到期分钟','本次需求 CU','保留底额后可用 CU','获批 CU'],
        key.priority.claimants.map((v,i)=>[i+1,v.case_id,v.expiry,v.demand,v.available_before,v.award])):null,
      fileRaw(keyRef,'下载或展开完整标准答案')));
  }
  return add(box,priorityVersions(gold),priorityJournal(gold),prioritySubmissionEvidence(gold),
    panel('参考运行与登记材料',fileRaw(gold.files['reward.json'],'参考运行的逐项评定'),
      details('登记、标准依据与核验附件',()=>priorityRawFiles(c.support))));
}

function priorityModel(c,r) {
  const messages=r.messages || [];
  const last=messages[messages.length-1];
  const rawMessage=m=>typeof m==='string'?m:(m?.text || '');
  const box=add(el('div','stage'),priorityVersions(r,c.gold),priorityJournal(r),
    panel('模型的最后一条公开消息',safeRaw(last?rawMessage(last):'本场没有记录公开消息。'),
      details('各阶段公开消息',()=>{
        const content=el('div','raw-inside');
        for(const m of messages)add(content,el('h4','',m.stage==='initial'?'初始阶段':m.stage==='supplement'?'补件阶段':'公开消息'),safeRaw(rawMessage(m)));
        if(!messages.length)add(content,el('p','muted','没有公开消息。'));
        return content;
      })),prioritySubmissionEvidence(r));
  if(r.result || r.files['model.json'])add(box,panel('运行结束记录',
    fileRaw(r.files['model.json'],'模型身份、回合与结束状态'),fileRaw(r.result,'归档的本场结果')));
  return box;
}
