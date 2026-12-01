// Run with: node verify_reader.cjs <offline HTML> <browser-check JSON>.
const {join}=require('node:path');
let pw;
try {pw=require('playwright');} catch(e) {pw=require(join(require('node:os').homedir(),'.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright'));}
const {chromium}=pw;
const {pathToFileURL}=require('node:url'),{resolve}=require('node:path'),fs=require('fs');
(async()=>{
 const b=await chromium.launch({executablePath:process.env.REPORT_CHROME|| (process.platform==='darwin'?'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome':undefined),headless:true});
 const p=await b.newPage({viewport:{width:1440,height:1000}});
 const errors=[];p.on('pageerror',e=>errors.push(String(e)));
 await p.goto(pathToFileURL(resolve(process.argv[2])).href);await p.waitForSelector('#screens img');
 const counts=await p.evaluate(async()=>{
  let found=0,missing=0,downloaded=0,requests=0,selected=0;
  async function testWord(node,docs){
    const links=[...node.querySelectorAll('a')].filter(a=>a.textContent==='下载原始 Word'),imgs=[...node.querySelectorAll('img.paper')];
    if(links.length!==docs.length||imgs.length!==docs.length)throw Error('rendered document count mismatch');
    for(const [i,a]of links.entries()){
      const got=await (await fetch(a.href)).arrayBuffer(), hash=[...new Uint8Array(await crypto.subtle.digest('SHA-256',got))].map(x=>x.toString(16).padStart(2,'0')).join('');
      if(hash!==docs[i].hash)throw Error('Word differs from selected archive');
      await imgs[i].decode();if(!imgs[i].naturalWidth)throw Error('missing preview');downloaded++;
    }
    if(docs.length)found++;else if(node.textContent.includes('没有'))missing++;else throw Error('unknown missing state');
  }
  for(const model of D.models)for(const trial of [1,2]){
   $('model').value=model;$('trial').value=trial;render();const r=current(),src=$('screens').querySelector('select');
   if(r.advice.length){
    if(src.value!=='bank')throw Error('bank not open');await $('screens').querySelector('.paper').decode();
    const u=$('screens').querySelector('.paper').src;if(u!==url(r.advice[0].image.hash,'image/png'))throw Error('wrong bank');
    src.value='static';src.onchange();
   }
   const total=r.receivedStages.filter(s=>s!=='advice').reduce((a,s)=>a+D.new.scans[s].length,0);
   const sc=$('screens').querySelector('.reader-controls select');if(sc.options.length!==total)throw Error('wrong source count');requests+=total+r.advice.length;
   for(const role of Object.keys(roles)){
    $('role').value=role;render();await testWord($('answer'),doc(r,role));const rr=role==='working'?(r.advice.length?'confirmed':r.receivedStages.includes('supplement')?'signed':'sealed'):role;const depende=['confirmed','delivered'].includes(rr);
    const words=depende?(r.publicGold?[r.publicGold.word]:[]):doc(goldFor(r),rr);await testWord($('gold'),words);
    const pr=$('previous').querySelector('details');pr.open=true;await new Promise(a=>setTimeout(a,8));
    const prev=pr.querySelectorAll('.card');if(prev.length!==2)throw Error('previous pair missing');
    await testWord(prev[0],doc(current(D.old),['confirmed','signed'].includes(role)?'signed':role));await testWord(prev[1],doc(r,role));selected++;
   }
   for(const opt of $('case').options){$('case').value=opt.value;presentCases(r);if(!$('decision').textContent.includes(opt.value))throw Error('wrong ASK');}
  }
  $('model').value=D.models[0];$('trial').value=1;$('role').value='delivered';$('case').value='ASK-FFF2B';render();
  return {selectable_role_run_pairs:selected,verified_word_downloads:downloaded,visible_word_panels:found,explicitly_missing_word_panels:missing,actual_PNG_across_six:requests};
 });

 await p.setViewportSize({width:390,height:844});
 const overflow=await p.evaluate(()=>document.documentElement.scrollWidth>innerWidth+1);
 const r={...counts,mobile_horizontal_overflow:overflow,errors};
 if(overflow||errors.length)throw Error(JSON.stringify(r));
 fs.writeFileSync(process.argv[3],JSON.stringify(r,null,2));console.log(r);await b.close();
})().catch(e=>{console.error(e);process.exit(1)});
