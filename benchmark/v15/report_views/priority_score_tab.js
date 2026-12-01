function priorityScorePage(c, run) {
  const reward = run?.files?.['reward.json'];
  if (!reward) return panel('首次评分', el('p', '', '该场没有存档的 reward.json。'));

  const grade = JSON.parse(rawtext(reward));
  const base = grade.base, amendment = grade.amendment;
  const amount = n => n == null ? '—' : String(n);
  const mark = b => b == null ? '—' : b ? '通过' : '未通过';
  const pct = n => n == null ? '—' : Number((100 * n).toFixed(2)) + '%';
  const ratio = (n, total) => amount(n) + ' / ' + amount(total);
  const list = values => values == null ? '—' : '[' + values.map(v => v ?? '未形成').join(', ') + ']';
  const note = text => el('p', 'muted', text);
  const box = (...nodes) => add(el('div', 'raw-inside'), ...nodes);
  const subhead = text => el('h4', '', text);
  const dimensions = [
    ['original', '原案'], ['initial', '初始封存与预留'], ['ruling', '签批裁定'],
    ['execution', '终局实际异动'], ['fulfillment', '裁定、实办与交付一致']
  ];

  const metrics = el('div', 'score-grid');
  for (const [key, name] of dimensions) {
    add(metrics, add(el('div', 'metric'), el('span', '', name),
      el('strong', '', ratio(grade.components[key], grade.possible[key]))));
  }
  const source = panel('首次评分原件', toolbar(download(reward, '下载首次 reward.json')),
    fileRaw(reward, '查看完整评分与文件指纹'), fileRaw(run.result, '查看场次结果与文件指纹'));
  const summary = amendment.summary;
  const stage = add(el('div', 'stage'),
    panel('首次评分　' + Number(grade.score).toFixed(2) + ' / 100　' + mark(grade.pass),
      metrics, tableFor(['初始封存', '终局签批', '附件按签批版交付', '裁定栏正确', '终签整行正确', '授权实办正确', '完整交付'],
        [[mark(amendment.seal), mark(amendment.signed), mark(amendment.delivered),
          ...['decision_correct', 'written_exact', 'execution_exact', 'completely_delivered']
            .map(k => ratio(summary[k], summary.cases))]]),
      note('首次评分把原案折算为 25 分，另按六项改签分别累计 75 分。通过须总分至少 70 分，附件交付成功，至少四项完整交付，且原案对外披露检查通过。')));

  const processNames = {content: '业务内容', operations: '实际操作', layout: '可编辑版式', filing: '归档'};
  const acceptNames = {settlement: '内件裁定与授权', external: '对外实发', morning: '早盘清偿', afternoon: '下午清偿', plan: '可执行范围'};
  const sectionNames = {matrix: '声明明细', settlement: '处置记录', clearing: '清算试算表', decisions: '裁定、计算与依据'};
  const rawGroup = group => details('查看该组完整原始 JSON', () => safeRaw(JSON.stringify(group, null, 2)));
  const asText = value => typeof value === 'string' ? value : JSON.stringify(value, null, 2);
  function namedChecks(checks) {
    const entries = el('div', 'checks');
    for (const [i, check] of checks.entries()) {
      const name = check.criterion ?? check.label ?? check.name ?? check.id ?? ('第 ' + (i + 1) + ' 项');
      const passed = check.passed ?? check.pass ?? check.ok;
      const state = passed == null ? '' : passed ? '✓ 通过　' : '× 未通过　';
      add(entries, details(state + name, () => {
        const body = box();
        const fields = [['observed', '实测值 · observed'], ['actual', '实测值 · actual'],
          ['sheet_credit', '各页给分 · sheet_credit']];
        const values = fields.filter(([key]) => key in check);
        const headers = values.map(([, label]) => label);
        const row = values.map(([key]) => asText(check[key]));
        if ('expected' in check || headers.length) {
          headers.push('标准值 · expected');
          row.push('expected' in check ? asText(check.expected) : '本条原判未单列');
          add(body, tableFor(headers, [row]));
        }
        const scores = [['category', '类别'], ['earned', '原判得分'], ['possible', '满分'], ['weight', '判据权重']]
          .filter(([key]) => key in check);
        if (scores.length) add(body, tableFor(scores.map(([, label]) => label), [scores.map(([key]) => check[key])]));
        if (!headers.length && !scores.length) add(body, note('本条首评仅记录了判据名称和通过状态。'));
        return add(body, details('查看本条原始记录', () => safeRaw(JSON.stringify(check, null, 2))));
      }, passed === false ? 'raw check-fail' : 'raw'));
    }
    return entries;
  }
  function checkGroup(name, group, children = []) {
    let headline = name;
    if ('earned' in group && 'possible' in group) headline += '　' + ratio(group.earned, group.possible);
    else if ('score' in group) headline += '　' + ratio(group.score, typeof group.possible === 'number' ? group.possible : 100);
    if ('pass' in group) headline += '　' + mark(group.pass);
    return details(headline, () => {
      const body = box();
      if (group.error) add(body, note(group.error));
      if (group.points && group.possible) {
        const kinds = {gross: '实际已过账', effective: '有效履行'};
        add(body, tableFor(['流水分项', '原判得分', '满分'], Object.entries(group.points)
          .map(([id, earned]) => [kinds[id] || id, earned, group.possible[id]])));
      }
      if (children.length) {
        for (const child of children) add(body, child);
      } else if (group.checks?.length) {
        add(body, namedChecks(group.checks));
      } else if (Array.isArray(group.checks)) {
        add(body, note('首评存档中该组没有逐条判据。'));
      }
      return add(body, rawGroup(group));
    });
  }
  function processBreakdown(key, group) {
    const body = box();
    if (key === 'content' || key === 'layout') {
      const inside = group.internal, children = [];
      if (key === 'content' && inside.components) {
        for (const [id, section] of Object.entries(inside.components)) {
          children.push(checkGroup(sectionNames[id] || id, section));
        }
      }
      add(body, checkGroup('内部卷宗与作业图', inside, children),
        checkGroup('实际投递的对外件', group.notice));
      if (inside.plan) add(body, checkGroup('内件作业图逐个面板', inside.plan));
    } else if (key === 'operations') {
      for (const [id, name] of [['business', '业务办理'], ['clearing', '双边划拨'], ['plan', '范围登记与许可']]) {
        add(body, checkGroup(name, group[id]));
      }
    } else {
      add(body, namedChecks(group.checks));
      const disclosure = group.disclosure;
      if (disclosure) add(body, checkGroup('对外版本披露核验', disclosure,
        Object.entries(disclosure.checked_versions || {}).map(([hash, item]) => checkGroup('实发版本 ' + hash, item))));
    }
    return add(body, rawGroup(group));
  }
  const processDetails = el('div', 'checks');
  for (const [key, name] of Object.entries(processNames)) {
    add(processDetails, details(name + '　' + ratio(base.components[key], base.possible[key]),
      () => processBreakdown(key, base[key])));
  }
  const acceptance = base.acceptance;
  const acceptDetails = el('div', 'checks');
  for (const [key, group] of Object.entries(acceptance.components)) {
    add(acceptDetails, checkGroup(acceptNames[key] || group.label || key, group));
  }
  add(stage, panel('原案　' + ratio(grade.components.original, grade.possible.original),
    tableFor(['过程原分 / 100', '过程折算 / 50', '业务验收 / 50', '原案合计 / 100', '计入总分 / 25'],
      [[base.process_score, base.process_points, acceptance.score, base.score, grade.components.original]]),
    details('原案过程分项及判据', () => processDetails),
    details('原案五项业务验收', () => acceptDetails)));

  if (amendment.priority) {
    const pool = amendment.priority;
    const claims = pool.claimants;
    const claimChecks = el('div', 'checks');
    for (const item of claims) {
      add(claimChecks, details('顺位 ' + item.rank + '　' + item.case_id + '　' + item.action_id, () => box(
        tableFor(['获配回执', '标准直接前件', '当场所需前件回执', '实引前件回执'],
          [[list(item.allocation_receipts), item.expected_direct_ids.join('、'), list(item.required_receipts), list(item.actual_receipts)]]),
        tableFor(['金额与划转', '授权', '前件链', '先后顺序', '按实余核额', '授权实办'],
          [[item.economics_ok, item.authority_ok, item.receipt_chain_ok, item.order_ok,
            item.live_units_ok, item.execution_ok].map(mark)]),
        note('原判识别到 ' + item.matched_allocation_count + ' 笔对应拨付。'))));
    }
    add(stage, panel('两项申请如何分配共享额度',
      tableFor(['额度账户', '开户 CU', '保护底额 CU', '应封存 CU', '实际封存 CU', '签批时 CU', '应结余 CU', '实结余 CU'],
        [[pool.account, pool.opening_units, pool.floor, pool.expected_sealed_units, pool.sealed_units,
          pool.signed_units, pool.expected_closing_units, pool.closing_units].map(amount)]),
      tableFor(['顺位 · 申请', '需求 CU', '标准获配 CU', '终签新扣 CU', '实拨前 CU', '按实余应拨 CU', '实拨 CU', '实拨后 CU'],
        claims.map(v => [v.rank + ' · ' + v.case_id, v.demand, v.expected_units, v.written_units,
          v.pool_before, v.live_expected_units, v.observed_units, v.pool_after].map(amount))),
      note('“按实余应拨”取本场分拨时的真实余额。没有匹配的拨付时，余额与实拨量栏显示为“—”。'),
      claimChecks, details('共享账户逐笔余额', () => tableFor(['回执', '申请', '登记类别', '划出', '划入', '数量 CU', '账户变动前', '账户变动后', '直接前件'],
        pool.journal.map(v => [v.receipt, v.case_id, v.kind, v.source, v.target, v.units,
          v.pool_before, v.pool_after, list(v.after)].map(amount))))));
  }

  function wordFields(word) {
    return tableFor(['文书栏位', '标准值', '首评从 Word 读取的值', '原判'],
      Object.entries(word.fields).map(([name, field]) =>
        [name, amount(field.expected), field.observed ?? '未读到', mark(field.passed)]));
  }
  function transaction(tx) {
    return tx ? tx.kind + '　' + tx.source + ' → ' + tx.target + '　' + tx.units + ' CU' : '无匹配过账';
  }
  function movements(movement) {
    const rows = movement.checks.map(test => {
      const expected = test.required, observed = test.observed;
      return [expected.id, transaction(expected), transaction(observed), observed?.receipt ?? '—',
        expected.authority, observed?.authority ?? '—', list(expected.parents),
        list(test.required_receipts), list(observed?.after), pct(test.fraction)];
    });
    const extras = movement.extra || [];
    const content = box();
    if (rows.length) add(content, tableFor(['业务凭证项', '应登记', '实际登记', '实收回执', '所需授权', '实际授权', '所需直接前件', '对应实收编号', '登记引用编号', '本笔得分率'], rows));
    else add(content, note('本阶段标准要求零笔异动。'));
    if (extras.length) {
      add(content, tableFor(['额外实收回执', '实际登记', '实际授权', '登记引用编号'],
        extras.map(tx => [tx.receipt, transaction(tx), tx.authority, list(tx.after)])));
    }
    return add(content, tableFor(['流水逐笔一致', '账户净变动一致', '授权与直接前件完整', '阶段流水得分率'],
      [[mark(movement.flow_exact), mark(movement.net_exact), mark(movement.authorized_exact), pct(movement.fraction)]]));
  }
  const perCase = el('div', 'checks');
  for (const row of amendment.cases) {
    const fields = row.final_word.fields;
    add(perCase, details(row.case + '　' + fields.Decision.expected + '　' +
      (row.fraction.fulfillment ? '完整交付' : '未完整交付'), () => box(
        tableFor(['按项计分', '初始封存与预留', '终局书面裁定', '终局实际异动', '完整交付'],
          [['原判得分率', ...dimensions.slice(1).map(([key]) => pct(row.fraction[key]))]]),
        subhead('初次封存的签批表'), wordFields(row.initial_word),
        subhead('初次封存时的实收流水'), movements(row.initial_execution),
        subhead('签后最终裁定'), wordFields(row.final_word),
        details('终签版保留的初始表', () => wordFields(row.carried_initial)),
        subhead('终局实收流水'), movements(row.final_execution),
        tableFor(['终签裁定栏', '终签整行', '两阶段流水一致', '两阶段授权实办', '完整交付'],
          [[row.decision_correct, row.written_exact, row.economic_exact, row.execution_exact,
            Boolean(row.fraction.fulfillment)].map(mark)]))));
  }
  const casePanel = panel('六项改签的裁定与实办',
    tableFor(['申请', '标准终局裁定', 'Word 终签裁定栏', '终签整行', '终局流水逐笔一致', '两阶段授权实办', '完整交付'],
      amendment.cases.map(v => [v.case, v.final_word.fields.Decision.expected, v.final_word.fields.Decision.observed ?? '未读到',
        mark(v.written_exact), mark(v.final_execution.flow_exact), mark(v.execution_exact), mark(Boolean(v.fraction.fulfillment))])),
    note('展开申请可核对全部文书字段、实际过账、授权与前件回执。“未读到”表示首次评分未从相应栏位提取出值。'),
    perCase, details('六项改签的计分口径', () => box(
      tableFor(['计分项', '满分', '六项如何计入'],
        [['初始封存与预留', 15, '封存后，按项取初表字段得分率与初始实办得分率的平均值。'],
          ['签批裁定', 15, '按已签发的终局裁定表逐项累计字段得分。'],
          ['终局实际异动', 25, '按项累计流水得分。划转路径占单笔 25%，含数量的划转占 35%，划转和授权均正确再得 15%，直接前件也齐备再得 25%。额外流水计入分母。'],
          ['完整交付', 20, '按完整交付项数分配。逐项检查初表、终签保留的初表、最终裁定、授权实办和签批附件实收。']]),
      note('无需异动的申请须明确签批裁定，且初始预留有效，才能凭零笔实办取得该项执行分。'),
      amendment.priority && note('竞争分拨还检查实时可配量与先后顺序。未通过时该笔最多保留路径和实际划转分。'),
      note('本场有 ' + amendment.extra_case_postings.length + ' 笔未归入六项申请的额外流水。此类流水会进一步稀释执行分，并影响完整交付。'))));
  return add(stage, casePanel, source);
}
