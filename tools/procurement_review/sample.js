'use strict';
const sample = JSON.parse(document.getElementById('sample-data').textContent);
const content = document.getElementById('taskContent');
const tabs = document.getElementById('sampleTabs');
const statusStyles = {full: ['green', 'Full'], partial: ['yellow', 'Partial'], zero: ['red', 'Zero'],
                      unavailable: ['neutral', '未记录']};
const eventNames = {tool_call: '工具调用', tool_response: '工具回执', agent_message: '模型作答',
                    model_end: '运行结束', turn_acknowledged: '收到任务'};
function node(tag, css, text) {
  const n = document.createElement(tag);
  if (css) n.className = css;
  if (text != null) n.textContent = text;
  return n;
}
function add(parent, ...children) {
  parent.append(...children.filter(c => c != null));
  return parent;
}
function pretty(value) {
  return typeof value === 'string' ? value : JSON.stringify(value, null, 2);
}
function points(value) {
  return typeof value === 'number' ? value.toLocaleString('en-US', {useGrouping: false, maximumFractionDigits: 6}) : value;
}
function link(file, name) {
  const a = node('a', '', name || file.name);
  a.href = file.href;
  return a;
}
function fileLinks(files) {
  return add(node('div', 'files'), ...files.map(f => link(f)));
}
function title(label, control = null) {
  return add(node('div', 'section-title'), node('h2', 'section-title-text', label),
             node('span', 'section-title-line'), control);
}
function disclosure(label, makeBody, open = false) {
  const container = node('section');
  const button = add(node('button', 'section-title section-title-collapsible'), node('span', 'section-title-text', label),
                     node('span', 'section-title-line'), node('span', 'section-toggle', '▼'));
  const body = node('div', 'section-collapse-content');
  let initialized = false;
  function setOpen(value) {
    if (value && !initialized) { body.append(makeBody()); initialized = true; }
    body.hidden = !value;
    button.classList.toggle('collapsed', !value);
    button.setAttribute('aria-expanded', String(value));
  }
  button.addEventListener('click', () => setOpen(body.hidden));
  setOpen(open);
  return add(container, button, body);
}
function details(label, makeBody) {
  const box = add(node('details'), node('summary', '', label));
  box.addEventListener('toggle', () => {
    if (box.open && box.children.length === 1) box.append(makeBody());
  });
  return box;
}
function fileBrowser(files, image = false) {
  if (!files.length) return node('p', '', '本场无已保存文件。');
  const pane = node('div', 'file-preview'), select = node('select'), view = node('div');
  select.setAttribute('aria-label', image ? '选择输入页' : '选择证据文件');
  files.forEach((f, i) => select.add(new Option(f.name, String(i))));
  function choose() {
    const f = files[Number(select.value)];
    const preview = image ? node('img') : null;
    if (preview) { preview.src = f.href; preview.alt = f.name; }
    view.replaceChildren(link(f, '打开原始文件'), ...(preview ? [preview] : []));
    if (f.preview != null) {
      if (f.name.endsWith('.docx')) view.append(node('p', '', 'Word 文本摘录'));
      view.append(node('pre', 'audit-evidence', pretty(f.preview)));
    }
    if (f.preview_error) view.append(node('p', '', f.preview_error));
  }
  select.addEventListener('change', choose);
  add(pane, select, view); choose();
  return pane;
}
function renderInputs() {
  return add(node('div'), fileLinks([sample.instruction, sample.opening]),
             fileBrowser(sample.scans, true),
             details('期初业务账本', () => node('pre', 'audit-evidence', pretty(sample.opening.preview))));
}
function renderEvents(run) {
  const list = node('ol', 'events-list');
  run.steps.forEach(e => {
    const kind = typeof e.event === 'string' ? (Object.hasOwn(eventNames, e.event) ? eventNames[e.event] : e.event) : '未标注事件';
    const tool = e.event === 'tool_call' && typeof e.data?.tool === 'string' ? ' · ' + e.data.tool : '';
    list.append(add(node('li'), details(kind + tool, () =>
      add(node('div'), node('time', '', e.time), node('pre', 'event-body', pretty(Object.hasOwn(e, 'data') ? e.data : e))))));
  });
  return list;
}
function response(run) {
  const card = node('article', 'response-card');
  card.id = 'trial-' + run.trial;
  const head = add(node('div', 'response-header'), node('span', '', sample.model + ' · ' + sample.effort + ' / ' + run.trial),
                   node('span', 'pass-fraction', run.status));
  const body = node('div', 'response-body');
  body.append(node('strong', '', '正式得分 ' + (run.score == null ? '—' : run.score.toFixed(2) + ' / 100')),
              node('h3', '', 'Final response'), node('div', 'final-text', run.final_message || '没有归档的最终消息。'));
  body.append(fileLinks(run.sources), details('本场产物及账本（' + run.artifacts.length + ' 件）', () => fileBrowser(run.artifacts)),
              details('Trajectory（' + run.steps.length + ' 条）', () => renderEvents(run)));
  const chips = node('span', 'tool-chips');
  for (const [tool, count] of Object.entries(run.tool_calls)) {
    chips.append(add(node('span', 'tool-chip', tool + ' '), node('b', '', '×' + count)));
  }
  return add(card, head, chips.children.length ? add(node('div', 'tool-calls-line'),
    node('span', 'tool-calls-label', 'Agent tools'), chips) : null, body);
}
function pip(score, gate = false) {
  const [color, label] = statusStyles[score?.status] || statusStyles.unavailable;
  const display = gate && score?.status === 'full' ? 'Pass' : gate && score?.status === 'zero' ? 'Fail' : label;
  return node('span', 'rating-pip pip-' + color, display);
}
function sourceLink(base, path) {
  return link({href: base + '/' + path, name: path});
}
function fields(rule) {
  const dl = node('dl');
  const names = {evidence: '判定证据', full_credit: '满分条件', partial_credit: '部分得分', zero_credit: '零分条件',
                 equivalence: '等价与边界', credit_mode: '计分方式', expected: '本题期望值'};
  for (const [key, label] of Object.entries(names)) {
    if (rule[key] == null) continue;
    dl.append(node('dt', '', label), add(node('dd'), typeof rule[key] === 'string'
      ? node('span', '', rule[key]) : node('pre', 'audit-evidence', pretty(rule[key]))));
  }
  if (rule.rule_source) {
    const code = node('dd', '', rule.rule_source);
    const paths = new Set(rule.rule_source.match(/tests\/(?:runtime\/)?[\w-]+\.py/g) || []);
    for (const path of paths) code.append(' ', sourceLink(sample.task_root, path));
    dl.append(node('dt', '', '判定实现'), code);
  }
  if (rule.expected_source?.length) {
    const dd = node('dd');
    for (const path of rule.expected_source) dd.append(add(node('p'), sourceLink(sample.tests_root, path)));
    dl.append(node('dt', '', '期望值出处'), dd);
  }
  return dl;
}
function recordedScore(run, result) {
  const cell = add(node('div', 'rubric-meta-cell'), node('span', 'rubric-meta-label', 'Trial ' + run.trial),
                   pip(result, result?.possible == null));
  if (!result) return cell;
  if (result.earned != null && result.possible != null) {
    cell.append(node('strong', 'rubric-meta-value', '评分器原始得分 ' + points(result.earned) + ' / ' + points(result.possible)));
  }
  if (result.note) cell.append(node('p', '', String(result.note)));
  if (result.observed != null) cell.append(node('pre', 'audit-evidence', pretty(result.observed)));
  for (const path of [result.source].flat().filter(s => typeof s === 'string' && s)) {
    cell.append(add(node('p'), sourceLink(run.root, path)));
  }
  return cell;
}
function scorePair(scores) {
  return add(node('div', 'rubric-meta-row'), ...sample.runs.map((run, i) => recordedScore(run, scores[i])));
}
function ruleDetails(rule, scores) {
  const panel = node('div', 'rule-block');
  const weight = rule.weight == null ? '门槛项，无独立权重'
    : '名义总分权重 ' + points(rule.weight) + ' 分' + (rule.source_weight == null ? '' : ' · 原始权重 ' + points(rule.source_weight));
  const cell = (label, value) => add(node('div', 'rubric-meta-cell'), node('span', 'rubric-meta-label', label),
                                      node('span', 'rubric-meta-value', value));
  const modes = {binary: '二元判定', proportional: '按完成度计分', gate: '门槛判定'};
  panel.append(add(node('div', 'rubric-meta-row'), cell('Type', modes[rule.credit_mode] || '评分项'),
                   cell('Weight', weight)), node('code', '', rule.id),
    fields(rule), scorePair(scores));
  return panel;
}
function criterionDetails(c, scores) {
  const panel = node('div');
  panel.append(ruleDetails(c, scores));
  for (const check of c.checks || []) {
    const record = details(check.name || check.id, () => ruleDetails(check, scores.map(s => s?.checks?.[check.id])));
    record.className = 'rule-block rubric-rule';
    panel.append(record);
  }
  sample.runs.forEach((run, i) => {
    const more = scores[i]?.additional_checks;
    if (more?.length) panel.append(details('Trial ' + run.trial + ' · 附加评分记录（' + more.length + ' 项）',
      () => add(node('div', 'rule-block'), ...more.map(item => add(node('div'),
        node('strong', '', item.name), recordedScore(run, item))))));
  });
  return panel;
}
function rubric() {
  const r = sample.rubric;
  const head = add(node('div', 'rubric-col-headers'), node('span', 'rubric-col-spacer'),
    add(node('div', 'rubric-col-labels'), ...sample.runs.map(run => node('span', 'rubric-col-label', 'Trial ' + run.trial))));
  const list = node('div', 'rubric-list'); list.id = 'rubricList';
  for (const [i, c] of r.criteria.entries()) {
    const scores = sample.runs.map(run => run.scores[c.id]);
    const item = node('article', 'rubric-item');
    const desc = add(node('span', 'rubric-desc', c.name), node('span', 'rubric-weight',
      c.weight == null ? 'Gate' : 'Weight ' + points(c.weight) + ' / 100'));
    const button = node('button', 'rubric-details-toggle', 'Details');
    const detail = node('div', 'rubric-details'); detail.id = 'rubric-details-' + i;
    button.setAttribute('aria-expanded', 'false'); button.setAttribute('aria-controls', detail.id);
    button.addEventListener('click', () => {
      const open = detail.classList.toggle('open');
      if (open && !detail.children.length) detail.append(criterionDetails(c, scores));
      button.classList.toggle('open', open);
      button.setAttribute('aria-expanded', String(open));
    });
    const ratings = add(node('span', 'rubric-ratings'), ...scores.map(s => pip(s, c.weight == null)));
    list.append(add(item, add(node('div', 'rubric-head'), node('span', 'rubric-num', i + 1), desc, button, ratings), detail));
  }
  const scoring = details('计分公式与通过门槛', () => {
    const box = node('div', 'rule-block');
    for (const [k, v] of Object.entries(r.scoring || {})) box.append(node('p', '', k + ' · ' + pretty(v)));
    return add(box, node('pre', 'audit-evidence', pretty(r.gates)), r.process_gates ? node('pre', 'audit-evidence', pretty(r.process_gates)) : null,
               fileLinks([sample.rubric_file]));
  });
  return add(node('section'), title('Rubric'), scoring, head, list);
}
function selectedTrial() {
  const match = location.hash.match(/^#trial-([12])$/);
  return match ? Number(match[1]) : 0;
}
function render() {
  const selected = selectedTrial();
  tabs.replaceChildren();
  for (const [id, name] of [[0, '两场对照'], ...sample.runs.map(r => [r.trial, 'Trial ' + r.trial])]) {
    const button = node('button', 'sample-tab', name);
    button.classList.toggle('active', id === selected);
    button.setAttribute('aria-pressed', String(id === selected));
    button.addEventListener('click', () => {
      const target = id ? '#trial-' + id : '#overview';
      if (location.hash !== target) location.hash = target;
    });
    tabs.append(button);
  }
  const chips = node('div', 'sample-chips');
  for (const run of sample.runs) chips.append(add(node('span', 'stat-chip'), node('span', 'stat-chip-label', '第' + run.trial + '轮 正式得分'),
                                                document.createTextNode(run.score == null ? '—' : run.score.toFixed(2) + ' / 100')));
  const filesButton = node('button', 'rubric-details-toggle', '实际输入 · ' + sample.scans.length + ' 页');
  const inputs = node('div'); inputs.hidden = true;
  filesButton.setAttribute('aria-expanded', 'false');
  filesButton.addEventListener('click', () => {
    inputs.hidden = !inputs.hidden;
    filesButton.setAttribute('aria-expanded', String(!inputs.hidden));
    if (!inputs.hidden && !inputs.children.length) inputs.append(renderInputs());
  });
  const failed = sample.runs.filter(r => r.passed === false);
  const failures = failed.map(r => '第' + r.trial + '轮' + (r.status.includes('时限') ? '达到运行时限，' : ' · ') + (r.shortfalls.join('、') || r.status)).join('。');
  const prompt = add(node('div', 'prompt-box'), node('div', 'prompt-text', sample.prompt));
  content.replaceChildren(node('h1', 'sample-title', sample.title), chips,
    add(node('div', 'meta-badges'), add(node('span','meta-badge'),node('span', 'meta-badge-label', 'Domain'), document.createTextNode(sample.category))),
    title('Prompt', filesButton), inputs, prompt,
    disclosure('Model Response', () => add(node('div', 'response-grid'), ...sample.runs.filter(r => !selected || r.trial === selected).map(response)), true));
  if (failed.length) content.append(title('Failure Explanation'), add(node('div', 'failure-block'), node('div', 'failure-text', failures + '。')));
  content.append(rubric(), disclosure('Golden Reference', () => add(node('div'), fileBrowser(sample.reference), fileLinks(sample.reference_files))));
}
window.addEventListener('hashchange', () => { render(); window.scrollTo(0, 0); });
render();
