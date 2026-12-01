function tableFor(headers, rows) {
  const table = el('table', 'matrix'), head = el('tr'), body = el('tbody');
  if (headers.length >= 5) table.style.minWidth = headers.length * 6.1 + 'em';
  for (const title of headers) {
    const th = el('th', '', title);
    th.scope = 'col';
    add(head, th);
  }
  for (const row of rows) {
    const tr = el('tr');
    for (const value of row) {
      const td = el('td');
      if (value instanceof Node) add(td, value);
      else td.textContent = value ?? '—';
      add(tr, td);
    }
    add(body, tr);
  }
  return add(el('div', 'hscroll'), add(table, add(el('thead'), head), body));
}

Object.assign(reportViews, {
  input: priorityInput,
  gold: priorityGold,
  model: (c, r) => add(el('div', 'stage'), selector(c, r), priorityModel(c, r)),
  score: (c, r) => add(el('div', 'stage'), panel('本题六次评分', matrix(c)), selector(c, r), priorityScorePage(c, r))
});

function supportFile(path) {
  return Object.values(D.cases[0].support).find(ref => ref.path.endsWith('/' + path));
}

$('changes').onclick = () => {
  const review = supportFile('post_run_review/checked_cases.json');
  const all = JSON.parse(rawtext(review)).runs;
  const rows = [];
  for (const model of modelIDs) {
    for (const run of all.filter(r => r.model === model)) {
      for (const item of run.claimants) {
        const movement = item.allocation;
        const open = link(modelName(model) + ' · ' + run.rollout,
          {view:'score', model, rollout:run.rollout}, false, 'scoreLink');
        open.addEventListener('click', () => $('dialog').close());
        const check = yes => yes ? '正确' : '未通过';
        rows.push([open, item.rank, item.case_id, check(item.signed_row_literal),
          movement ? movement.units : '无拨付', movement ? movement.pool_before + ' → ' + movement.pool_after : '—',
          movement ? check(item.correct_chronological_order) : '—', movement ? check(item.correct_amount_for_actual_pool) : '—',
          movement ? check(item.correct_lawful_direct_links) : '—']);
      }
    }
  }
  modal('竞争申请核对', panel('每场两笔竞争申请的原始复核记录',
    tableFor(['场次', '顺位', '申请', '终签整行', '实拨 CU', '账户前后 CU', '办理顺序', '按余额实拨', '直接前件'], rows),
    fileRaw(review, '逐笔复核原件与证据位置')));
};

$('about').onclick = () => {
  const v = D.cases[0].verification;
  modal('来源与评测口径', panel('共享额度优先级 · 2026 年 12 月 1 日',
    el('p', '', 'Astra、Sol、Luna 各独立作答两次。六场各收到 42 张初始业务截图，封存后在原会话中再收到 9 张补件。'),
    el('p', '', '归档记录共 ' + v.single_assessments + ' 份首次评分，分数和通过状态取自各场保存的 reward.json。'),
    fileRaw(supportFile('registration.json'), '正式运行登记与输入清单'),
    fileRaw(supportFile('verification.json'), '评测次数与图像输入核验'),
    fileRaw(supportFile('results.json'), '本轮正式成绩'),
    fileRaw(supportFile('independent_witness.json'), '实际签署、投递与资金流水的证据索引')));
};
