/* Displays existing scan, DOCX and score receipts. No business or layout rule is run here. */
function reconciliationWordReview(c,r) {
  const g = r.reward ? JSON.parse(rawtext(r.reward)) : null;
  const key = JSON.parse(rawtext(c.gold.key));
  const receipts = g?.filing?.dispatches || (r.files?.['dispatches.json'] ? JSON.parse(rawtext(r.files['dispatches.json'])) : []);
  const roles = {internal:'内部卷宗',notice:'对外签发件'};
  const internalPages = key.plan ? 4 : key.clearing ? 3 : c.gold.word.pages.length;
  const specimenPages = c.input.slice(-(internalPages + (c.gold.notice ? 1 : 0)));
  const instance = [c.label,c.family,r.model,'trial-'+r.rollout,'attempt-'+r.attempt].join('_');
  let role = 'internal', which = 'received', page = 0, separatePage = null;
  const box = el('div','stage');
  const roleNav = el('div','toolbar'), versionNav = el('div','toolbar'), pageNav = el('div','toolbar');
  const status = el('p','muted'), ident = el('p','eyebrow',c.id+' · '+modelName(r.model)+' · 第 '+r.rollout+' 次 · attempt '+r.attempt);
  const three = el('div','two compare'), marked = el('div','checks');
  three.style.gridTemplateColumns = 'repeat(auto-fit,minmax(min(100%,255px),1fr))';
  const moveLeft = btn('上一页',()=>setPage(page-1)), moveRight = btn('下一页',()=>setPage(page+1));
  const counter = el('span','scan-note');
  const roleButtons = {}, versionButtons = {};

  function buttonGroup(parent,storage,labels,select) {
    for(const [value,label] of Object.entries(labels)) {
      const b = btn(label,()=>select(value));
      storage[value]=b;
      add(parent,b);
    }
  }
  buttonGroup(roleNav,roleButtons,roles,value=>{role=value;which='received';page=0;separatePage=null;display()});
  buttonGroup(versionNav,versionButtons,{received:'查看指定收件处实收版本',saved:'查看模型最后保存版本'},value=>{which=value;page=0;separatePage=null;display()});
  const targetPicker=el('select','btn');
  targetPicker.setAttribute('aria-label','单独选择实物页');
  targetPicker.addEventListener('change',()=>{separatePage=targetPicker.value===''?null:Number(targetPicker.value);display()});
  const jumpPlan=btn('',()=>{const q=g?.layout?.internal?.plan?.panels?.find(p=>p.page);if(q){separatePage=q.page-1;display()}});
  add(pageNav,moveLeft,counter,moveRight,add(el('label','muted'),el('span','','实物页　'),targetPicker),jumpPlan);
  function chosen(buttons,value) {
    for(const [key,b] of Object.entries(buttons)) {
      b.classList.toggle('current',key===value);
      b.classList.toggle('primary',key===value);
      b.setAttribute('aria-pressed',String(key===value));
    }
  }
  function setPage(i) {page=i;separatePage=null;display()}
  function downloadAs(ref,label,tag,ext) {
    const a=download(ref,label);
    a.download=instance+'_'+role+'_'+tag+'_'+ref.hash.slice(0,12)+'.'+ext;
    return a;
  }
  function view(ref,label,fileTag,asScan=false,docPage=page) {
    const card=el('section','card');
    add(card,el('h4','card-head',label+(ref&&!asScan?' · 第 '+(docPage+1)+' 页':'')));
    const body=el('div','card-body');
    add(card,body);
    if(!ref) {
      add(body,el('p','muted',asScan?'该页无对应样张。':fileTag==='received'?'该场没有可核对的指定收件副本。':'该场没有此文件。'));
      return card;
    }
    const source=asScan ? ref : ref.pages?.[docPage] ? {hash:ref.pages[docPage]} : null;
    if(source) {
      const title=label+' · 第 '+(docPage+1)+' 页';
      add(body,clickablePage(source,asScan?'image/png':'image/webp',title));
    } else {
      add(body,el('p','muted','此文书共 '+ref.pages.length+' 页，没有第 '+(docPage+1)+' 页。'));
    }
    add(body,toolbar(downloadAs(ref,asScan?'下载样张 PNG':'下载 '+label+' Word',fileTag+(asScan?'-p'+(page+1):''),asScan?'png':'docx')),
        details('原件路径与 SHA-256',()=>safeRaw(ref.path+'\n'+ref.hash)));
    if(!asScan && typeof ref.text==='string') {
      add(body,details('查看并复制 Word 原始正文',()=>{
        const raw=safeRaw(ref.text), message=el('span','muted');
        message.setAttribute('aria-live','polite');
        const copy=btn('复制正文',async()=>{
          try{
            await navigator.clipboard.writeText(ref.text);
            message.textContent='已复制';
          }catch{
            const range=document.createRange();range.selectNodeContents(raw);
            const selection=window.getSelection();selection.removeAllRanges();selection.addRange(range);
            const copied=document.execCommand?.('copy');
            message.textContent=copied?'已复制':'已选中正文，可使用系统复制快捷键。';
          }
        });
        return add(el('div','raw-inside'),toolbar(copy,message),raw);
      }));
    }
    return card;
  }
  function versionFacts() {
    const destination=g?.filing?.expected?.[role]?.destination || (role==='internal' ? key.filing_tray : key.release?.destination);
    const dispatches=receipts.filter(d=>d.destination===destination);
    const receipt=role==='notice' && g ? g.layout?.notice_delivery : dispatches.at(-1);
    const delivery=receipt && (r.deliveries||[]).find(x=>(Array.isArray(x.destination)?x.destination.join('/'):x.destination)===receipt.destination && x.doc.hash===receipt.sha256);
    const saved=role==='internal'?r.output:r.notice;
    return {saved,destination,receipt,delivered:delivery?.doc,dispatches};
  }
  function scoreDetails() {
    marked.replaceChildren();
    if(!g) {add(marked,el('p','muted','本场没有评分回执。'));return}
    const layout=g.layout?.[role],content=g.content?.[role];
    const number=n=>typeof n==='number'?Number(n.toFixed(2)):'—';
    add(marked,el('p','',roles[role]+'的原始版式分 '+number(layout?.score)+' / 100，内容分 '+number(content?.score)+' / 100。'));
    if(role==='internal' && page===3 && key.plan) {
      const panels=layout?.plan?.panels||[];
      if(!panels.length) {add(marked,el('p','muted','本场没有可核验的第四页作业图。'));return}
      const table=tableFor(['面板 / 记录','识别实页','实际格位正确数','范围完全符合'],
        panels.map(p=>[p.label+' / '+p.record,p.page??'—',p.cells_correct+' / '+p.cells_total,p.extent_exact?'是':'否']));
      add(marked,el('p','muted','作业图的格位读数来自内部最后保存版本。业务验收还会核对内部卷宗的实际投递以及各笔范围登记。'),table,
          details('逐格读数和登记依据',()=>safeRaw(JSON.stringify({printed:panels,registration:g.operations?.plan?.rows,acceptance:g.acceptance?.components?.plan?.checks},null,2))));
      return;
    }
    if(role==='internal') {
      const rows=(layout?.checks||[]).filter(c=>Array.isArray(c.sheet_credit) && c.sheet_credit.length>page);
      if(rows.length)add(marked,details('查看本页各版式判据的符合程度',()=>tableFor(['原始判据','该页符合比例','全卷该项得分'],
        rows.map(v=>[v.label,number(v.sheet_credit[page]*100)+'%',number(v.earned)+' / '+number(v.possible)]))));
    } else if(layout?.checks?.length) {
      add(marked,details('查看对外签发件的版式判据',()=>tableFor(['原始判据','实收版本得分'],
        layout.checks.map(v=>[v.label,number(v.earned)+' / '+number(v.possible)]))));
    }
  }
  function display() {
    chosen(roleButtons,role); chosen(versionButtons,which);
    const {saved,receipt,delivered,destination,dispatches}=versionFacts();
    const selected=which==='received'?delivered:saved;
    const approved=role==='internal'?c.gold.word:c.gold.notice;
    const originals=role==='internal'?specimenPages.slice(0,internalPages):specimenPages.slice(internalPages);
    const count=Math.max(1,originals.length,selected?.pages.length||0,approved?.pages.length||0);
    page=Math.max(0,Math.min(page,count-1));
    counter.textContent='同步查看第 '+(page+1)+' / '+count+' 页';
    moveLeft.disabled=page===0; moveRight.disabled=page===count-1;
    const n=selected?.pages?.length||0;
    targetPicker.replaceChildren();
    const follow=el('option','','与样张同步');follow.value='';add(targetPicker,follow);
    for(let j=0;j<n;j++){const o=el('option','','第 '+(j+1)+' 页');o.value=String(j);add(targetPicker,o)}
    if(separatePage!==null && separatePage>=n)separatePage=null;
    targetPicker.value=separatePage===null?'':String(separatePage);targetPicker.disabled=n<2;
    const planPage=g?.layout?.internal?.plan?.panels?.find(p=>p.page)?.page;
    jumpPlan.hidden=!(role==='internal' && page===3 && planPage && planPage!==4 && selected?.hash===saved?.hash && planPage<=n);
    jumpPlan.textContent='定位模型作业图 · 第 '+(planPage||4)+' 页';
    const receiptInfo=receipt ? '最后实收 '+receipt.sha256.slice(0,12)+'（寄件标记 '+receipt.artifact+'）' : '没有收到 Word';
    const equality=saved && delivered ? (saved.hash===delivered.hash?'。两版本字节相同':'。两版本指纹不同') : '';
    status.textContent='指定收件处 '+(destination||'—')+'，投至该处的记录 '+dispatches.length+' 条，'+receiptInfo+equality+
      (role==='internal'?'。内部内容与版式评分采用模型最后保存版本。':'。对外内容与版式评分采用指定收件处的最后实收版本。');
    const third=which==='received'?'实际收件':'模型保存版本';
    three.replaceChildren(view(originals[page],'输入样张','specimen',true),
      view(approved,'参考交付物','reference'),view(selected,third,which,false,separatePage??page));
    scoreDetails();
  }
  add(box,ident,roleNav,versionNav,status,pageNav,three,marked);
  display();
  return panel('逐页对照双份 Word',box);
}
