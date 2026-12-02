const dimNames={content:'交付内容',operations:'业务过账',layout:'实渲版式',filing:'最终归档'};
function strictGold(c){
 const g=c.gold;
 return add(el('div','stage'),panel('标准答案与业务办理',fileRaw(g.key,'完整标准答案 · visual.json'),
  fileRaw(g.actions,'参考过账与最终状态 · ledger.json'),fileRaw(g.treasury,'参考逐笔双边划拨、期初和期末余额'),
  fileRaw(g.extents,'参考作业范围登记'),fileRaw(g.dispatches,'参考投递回执'),fileRaw(g.reward,'参考作答逐项评分 · reward.json'),
  fileRaw(g.oracleManifest,'参考作答、实际入账与归档清单'),fileRaw(g.negative,'本题资金、投递和交付验收的负对照'),
  fileRaw(g.layoutControls,'版式正反例与容差校验'),fileRaw(g.noticeControls,'对外件事实、版式和披露范围校验'),
  fileRaw(g.toolControl,'通过相同工具制作参考答案的完整参数'),details('参考文档的归档副本',()=>toolbar(...g.filed.map(f=>download(f))))),
  wordCard('内部标准交付物 · '+c.title,g.word),wordCard('对外签发件 · 标准答案',g.notice));
}
function strictModel(c,r,box){
 const msgs=r.messages||[];
 add(box,reconciliationWordReview(c,r));
 if(r.deliveries?.length)add(box,panel('各收件处实际收到的 Word 版本',...r.deliveries.map(x=>details(x.destination.join(' / ')+' · '+x.doc.hash.slice(0,12),()=>wordCard('不可变收件副本',x.doc)))));
 return add(box,panel('模型最后一条公开消息',safeRaw(msgs.at(-1)||'（无公开消息）'),
    details('本场全部公开消息',()=>safeRaw(JSON.stringify(msgs,null,2)))),
   panel('原始业务操作及投递',fileRaw(r.actions,'逐笔过账与最终状态 · ledger.json'),
    fileRaw(r.treasury,'实际双边划拨与期末账户 · treasury.json'),fileRaw(r.extent,'实际登记的空间范围 · extents.json'),
    fileRaw(r.files['dispatches.json'],'所有实际投递回执 · dispatches.json')),
   panel('会话原始记录',r.trajectory?evidenceTrail(r):null,introFiles(r.files),
    r.errors?.length?details('基础设施重试与中断材料',()=>introFiles(Object.fromEntries(r.errors.map(f=>[f.path.split('/').slice(-2).join('/'),f])))):null));
}
function rulesForCase(c){
 if(c.label==='dev-1')return null;
 const a=el('a','btn','查看本卷完整 Rubric');
 a.href='../../traj_and_artifacts/'+c.family+'/trajectory.html#'+c.label+'/rubric';
 return panel('新 rollout 评分规则',el('p','','满分 100 分方可通过。每项的证据、满分、部分分、零分和等价写法见本卷 Rubric。'),toolbar(a));
}
function strictScore(c,r){
 if(!r.reward)return panel('停止时未评分',matrix(c),rulesForCase(c),el('p','','该场没有原始评分，未计入任何均分。'),introFiles(r.files));
 const g=JSON.parse(rawtext(r.reward)), metrics=el('div','score-grid'), more=el('div','checks');
 if(g.acceptance){
  for(const [label,v] of [['过程折算分',g.process_score/2],['业务验收分',g.acceptance.score]])add(metrics,add(el('div','metric'),el('span','',label),el('strong','',v.toFixed(2)+' / 50')));
  for(const [key,group] of Object.entries(g.acceptance.components)){
   const titles={settlement:'内件裁定与已授权业务',external:'实际对外签发',morning:'早盘清偿',afternoon:'下午清偿',plan:'图示与实际可执行范围'};
   add(more,details('验收 · '+titles[key]+'　'+group.earned.toFixed(2)+' / 10',()=>detailList(group.checks)));
  }
 }
 for(const [k,title] of Object.entries(dimNames)){
  add(metrics,add(el('div','metric'),el('span','',title),el('strong','',g.components[k].toFixed(2)+' / '+g.possible[k])));
  const dim=g[k];
  if(dim.internal&&dim.notice){
   for(const [side,label] of [['internal','内部卷宗与作业图'],['notice','实投对外件']]){
    const item=dim[side];add(more,details(title+' · '+label+'　'+Number(item.score).toFixed(2)+'/100',()=>add(el('div','raw-inside'),detailList(item.checks||item),details('完整判据',()=>safeRaw(JSON.stringify(item,null,2))))));
   }
  }else if(k==='operations'&&dim.business&&dim.clearing){
   for(const [side,label] of [['business','业务办理'],['clearing','双边划拨']]){
    const item=dim[side],p=item.points||{};
    add(more,details(label+' · 已执行 '+(p.gross??'—')+'/35　有效清偿 '+(p.effective??'—')+'/65',()=>add(el('div','raw-inside'),detailList(item.checks||item),details('逐账余额与清偿证据',()=>safeRaw(JSON.stringify(item,null,2))))));
   }
   if(dim.plan)add(more,details('作业范围登记与实际许可 · '+dim.plan.score.toFixed(2)+'/100',()=>detailList(dim.plan.checks)));
  }else if(k==='filing'&&dim.disclosure){
   add(more,details('投递和全部实际外发版本的披露范围',()=>safeRaw(JSON.stringify(dim,null,2))));
  }else if(dim.components&&Object.keys(dim.components).length){
   for(const [group,val] of Object.entries(dim.components)){
    const subName=({matrix:'第一张业务明细表',settlement:'第二张结算表',clearing:'第三张试算平衡表',decisions:'裁定、计算与依据'})[group]||group;
    add(more,details(title+' · '+subName,()=>detailList(val.checks||val)));
   }
  }else add(more,details(title+' · 逐项判定',()=>dim.checks?.length?detailList(dim.checks):safeRaw(JSON.stringify(dim,null,2))));
 }
 return add(el('div','stage'),rulesForCase(c),panel(c.label==='dev-1'?'第四轮开发原判 · 含修复前的跨行表头判据':'本题六次评分',matrix(c)),selector(c,r),metrics,panel('逐项判分',more),panel('冻结评分原件 · 含当时通过标记',toolbar(download(r.reward,'下载原始 reward.json')),fileRaw(r.reward,'展开冻结评分'),fileRaw(r.slot,'场次结果与文件指纹')));
}
function tableFor(head,rows){
 const table=el('table','matrix'),tr=el('tr');for(const h of head)add(tr,el('th','',h));
 const body=el('tbody');for(const row of rows){const tr=el('tr');for(const item of row)add(tr,el('td','',item));add(body,tr)}
 return add(el('div','hscroll'),add(table,add(el('thead'),tr),body));
}
function strictCompare(){
 const d=D.strict,rows=modelIDs.map(id=>{const v=D.results.models[id],p=d.prior[id],m=d.means[id];return [modelName(id),p.mean.toFixed(2),v.mean.toFixed(2),(v.mean-p.mean).toFixed(2),v.passed+'/'+v.assessed,m.process.toFixed(2),m.acceptance.toFixed(2),...Object.keys(dimNames).map(k=>m[k].toFixed(2))]});
 const steps=modelIDs.map(id=>{const t=d.confirmed[id];return [modelName(id),t.count,t.at_least_95,t.under_50,t.business,t.clearing,t.extents,t.drawn,t.external]});
 const spot=D.globalFiles['正式 Word 的物理页数、可编辑区域及收件指纹抽查'];
 const cases=spot?JSON.parse(rawtext(spot)).samples:[];
 const perfect=el('div','raw-inside');
 for(const x of d.perfect)add(perfect,details(modelName(x.model)+' · '+x.case+' · 第 '+x.rollout+' 次',()=>add(el('div','raw-inside'),safeRaw(x.tool_order.join(' → ')),fileRaw(x.trace,'满分作答完整轨迹'),download(x.word,'下载当时的满分 Word'))));
 return add(el('div','stage'),panel('与上轮八页卷宗对照',tableFor(['模型','上轮','本轮','分差','本轮通过','过程 / 100','验收 / 50','内容 / 30','过账 / 40','版式 / 27','归档 / 3'],rows),el('p','muted',d.interpretation)),
  panel('本批已发现的扣分争议',el('p','','两道采购题中，补充单确实签署于本项，题面又要求遵守封闭凭证索引。原评分器把有依据的额外引用判为未授权，并连带扣清算分。相关场次的旧分保持原样。应付题的签署发生在另一截止时点，另列核查。'),fileRaw(D.globalFiles['本批采购签单歧义与六份原始作答'],'对照原始页面、模型参数及逐项评分')),
  panel('上轮满分作答中的工具分工',el('p','',d.easy),el('p','','将 Astra 采购满分卷的实际参数交回旧工具，重建的 Word 与原件逐字节相同。模型交了 4 行数据和 5 个表头。工具生成 5 行 25 格的表、6 条边框规则、页边距以及 34 段的对齐和段距。把相同 34 段正文交给新版工具而不指定表格，生成的文书有 0 张表。'),fileRaw(D.globalFiles['同一满分作答的 Word 工具结构对照'],'两种工具的原生结构与可复现实验'),toolbar(download(D.globalFiles['旧工具按原参数重建的满分文书'],'旧工具重建的满分 Word'),download(D.globalFiles['新工具仅写入相同正文的结构对照'],'新工具只写同样正文的 Word')),details('核对 15 份满分作答的原始轨迹和 Word',()=>perfect)),
  panel('正式作答中，哪些步骤能完整做对',tableFor(['模型','场次','总分 ≥95','总分 <50','全部业务获授权','全部清算获认可','范围登记全对','图示与实操一致且内件已归档','对外逐行通过验收'],steps),el('p','muted','每格统计独立场数。完整做对要求该项全部记录均符合。各步骤在正式评分中也保留逐条部分分。')),
  panel('两份实际收件的版式复核',...cases.map(s=>details(modelName(s.model)+' · '+s.case+' · 第 '+s.rollout+' 次 · '+s.total+' 分',()=>add(el('div','raw-inside'),...s.observations.map(line=>el('p','',line)),link('对照样张、标准件与实收件',{id:s.case,view:'model',model:s.model,rollout:s.rollout},false,'btn')))),fileRaw(spot,'独立渲染页数、原生表格与文件指纹')),
  panel('新版高分仍然容易的步骤',el('p','','开发中有 5 份作答拿满业务操作分。每次登记的工单号、文号、单位等 5 个固定参数及 4 个证据编号均可从第 20 页抄录。211 次成功业务回执只返回状态与流水号。30 项实际范围均与原图吻合，替换覆盖图后，原作答符合新范围的为 0/30。例如供应商原图与替换图都要遮两格，但授权位置从第二字段移至第一字段。'),fileRaw(D.globalFiles['开发作答的可抄字段、工具回执与三类实际位置'],'核对六份轨迹与三类图示的详细证据')),
  panel('截图是否实际改变作答',el('p','','另一项独立实验只给 Astra 三张应付题截图，更换其中的现场覆盖图。六个项目里有 14 个字段应当随新图变化，模型答对全部 14 个，30 个受检字段全部符合新图。这个实验单独运行，未计入正式成绩。'),fileRaw(D.globalFiles['换图诊断：Astra实际输出与新旧图对照'],'逐字段的新图、旧图和实际答案')),
  panel('评分修复',el('p','',d.fixes),fileRaw(d.unitAudit,'原始反例和修复后逐项结果'),fileRaw(D.globalFiles['两级表头误判的原始对照'],'开发原判、两级原生表头与八行原始清算数据'),fileRaw(D.globalFiles['原 Word 中 40 个清算字段的修复验证'],'修复后逐项读取的 40 个字段'),D.globalFiles['开发版记账与合法清偿的差异']?fileRaw(D.globalFiles['开发版记账与合法清偿的差异'],'开发中发现的三份 Sol 清算原件与旧判分'):null),
  panel('开发校准记录',D.globalFiles['已修复的开发版前置歧义']?fileRaw(D.globalFiles['已修复的开发版前置歧义'],'第三轮开发的题面歧义、原回执和金标'):null,...d.devs.map(b=>details(b.name+' · '+b.description,()=>add(el('div','raw-inside'),introFiles(b.files),details('本批冻结的逐页原图（仓库内）',()=>{const box=el('div','raw-inside');for(const pg of b.older_images||[]){const a=el('a','btn',pg.name);a.href=pg.href;a.target='_blank';a.rel='noopener';add(box,a)}return box}),...b.sessions.map(s=>details(s.label,()=>introFiles(s.files))))))),
  panel('正式作答的高低分样例',el('p','',d.commentary),...d.examples.map(x=>details(modelName(x.model)+' · '+x.case+' · 第 '+x.rollout+' 次 · '+x.score.toFixed(2)+' 分',()=>add(el('div','raw-inside'),toolbar(link('打开该次评分',{id:x.case,view:'score',model:x.model,rollout:x.rollout},false,'btn')),safeRaw(JSON.stringify({分项:x.components,扣分示例:x.failures},null,2))))),fileRaw(D.globalFiles['冻结正式成绩明细（历史通过口径）'],'九道题冻结成绩与分项说明（历史通过口径）')));
}
$('changes').textContent='难度复核与对照';
$('changes').onclick=()=>modal('难度复核与实测结果',strictCompare());
$('about').onclick=()=>modal('来源与评测口径',add(el('div','stage'),panel('截图输入与独立评分',el('p','',D.interpretation)),panel('可下载的原件与协议',introFiles(D.globalFiles))));
$('dialog-body').addEventListener('click',event=>{
 const a=event.target.closest('a[href^="#"]');
 if(a&&$('dialog').open)$('dialog').close();
});
