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
