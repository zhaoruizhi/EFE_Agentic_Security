'use strict';
const data = JSON.parse(document.getElementById('evidence').textContent);
const variants = Object.keys(data.variants);
const tabs = {input: '题目输入', rubric: '评分规则', gold: '参考答案', trials: '模型作答与评分'};
const eventNames = {
  turn_acknowledged: '发起请求', tool_call: '工具调用', tool_response: '工具回执',
  agent_message: '公开作答', model_end: '运行结束', reference_action: '参考操作',
};
const scoringNames = {final_formula: '正式总分', process_formula: '过程分', word_formula: '文书分',
  operations_formula: '业务过账', acceptance_formula: '验收分', current_pass: '现行通过口径',
  historical_pass: '冻结原判口径', weights_note: '权重说明'};
const dimensions = {content: '文档内容', operations: '实际过账', layout: '可编辑版式', filing: '归档', acceptance: '业务验收'};
const section = document.getElementById('section');

function element(tag, value, css) {
  const node = document.createElement(tag);
  if (value !== undefined && value !== null) node.textContent = value;
  if (css) node.className = css;
  return node;
}
function append(node, ...items) {
  for (const item of items) if (item) node.append(item);
  return node;
}
function card(title, ...items) {
  return append(element('article', null, 'card'), element('h2', title), ...items);
}
function link(item) {
  const anchor = element('a', item.name);
  anchor.href = item.href;
  if (!item.href.startsWith('#')) { anchor.target = '_blank'; anchor.rel = 'noopener'; }
  return anchor;
}
function linkList(items, css = 'links') {
  return append(element('div', null, css), ...items.map(link));
}
function json(value) {
  return typeof value === 'string' ? value : JSON.stringify(value, null, 2);
}
function collapsible(label, contents, css) {
  return append(element('details', null, css), element('summary', label), contents);
}
function score(value) {
  return value == null ? '—' : Number(value).toFixed(2);
}
function weight(value) {
  return Number(value).toLocaleString('en-US', {maximumFractionDigits: 4});
}
function originalStatus(run) {
  return run.original_passed == null ? '—' : run.original_passed ? '通过' : '未通过';
}
function status(run) {
  if (run.oracle) return '确定性参考';
  if (run.score == null) return '停止时未评分';
  return run.passed ? '通过' : '未通过';
}
function locationFor(blind, tab, item) {
  return `#${blind}/${tab}${item ? `/${item.model}/${item.rollout}` : ''}`;
}
function table(headings, rows) {
  const pane = element('div', null, 'table-wrap');
  const result = element('table');
  const header = element('tr');
  for (const heading of headings) header.append(element('th', heading));
  return append(pane, append(result, append(element('thead'), header), append(element('tbody'), ...rows)));
}
function line(cells) {
  return append(element('tr'), ...cells.map(cell => cell instanceof Node ? append(element('td'), cell) : element('td', cell)));
}
function inputPanel(current) {
  const scans = linkList(current.scans, 'scans');
  return [card('当前任务提示词', element('pre', data.instruction), linkList(data.sources)),
          card('V15 历史评测输入', element('p', `模型当时收到以下英文指令及 ${current.scans.length} 页卷宗，截图按投递顺序排列。`, 'muted'),
               element('pre', data.issued_instructions.join('\n\n')), scans, linkList([current.inventory]))];
}
function rules(item) {
  const fields = {evidence: '评估证据', full_credit: '满分', partial_credit: '部分得分', zero_credit: '零分', equivalence: '等价判定'};
  const body = element('div');
  const list = element('dl', null, 'rules');
  for (const [key, name] of Object.entries(fields)) {
    if (item[key]) append(list, element('dt', name), element('dd', json(item[key])));
  }
  if (list.childNodes.length) body.append(list);
  if ('expected' in item) body.append(collapsible('本卷参考值', element('pre', json(item.expected)), 'artifact'));
  if (item.reward_path) body.append(element('p', `评分字段 ${item.reward_path}`, 'source'));
  if (item.source_weight != null) body.append(element('p', `评分器原始权重 ${weight(item.source_weight)}`, 'source'));
  if (item.rule_source) {
    body.append(element('p', `实现 ${item.rule_source}`, 'source'));
    const sources = new Set(item.rule_source.match(/tests\/runtime\/[a-z_]+\.py/g) || []);
    if (sources.size) body.append(linkList([...sources].map(path => ({href: `${data.task_root}/${path}`, name: path}))));
  }
  if (item.expected_source?.length) {
    body.append(linkList(item.expected_source.map(path => ({href: `${data.tests_root}/${path}`, name: path})), 'links source'));
  }
  return body;
}
function rubricPanel(current) {
  const list = element('div');
  for (const criterion of current.criteria) {
    const content = rules(criterion);
    for (const check of criterion.checks || []) {
      const label = `${check.name || check.id}${check.weight == null ? '' : ` · ${weight(check.weight)} 分`}`;
      content.append(collapsible(label, rules(check), 'atom'));
    }
    list.append(collapsible(`${criterion.name} · ${weight(criterion.weight)} 分`, content, 'criterion'));
  }
  const wording = element('p', '正式总分 = 0.5 × 过程分 + 业务验收分。下列规则按本卷冻结证据展开。', 'note');
  const formulas = append(element('dl', null, 'rules'), ...Object.entries(data.scoring).flatMap(([key, text]) =>
    [element('dt', scoringNames[key] || key), element('dd', text)]));
  return [card('计分与通过', formulas, collapsible('现行通过门槛', append(element('ul'),
    ...data.gates.map(rule => element('li', rule))), 'artifact')), card('逐项评分规则', wording, linkList([data.rubric]), list)];
}
function goldPanel(blind, current) {
  const reference = data.episodes.find(item => item.oracle && item.blind === blind);
  const files = [current.answer, current.opening, data.reference_index, ...current.controls];
  const keys = element('div');
  for (const entry of current.criteria) {
    const items = [entry, ...(entry.checks || [])].filter(check => 'expected' in check);
    if (items.length) {
      keys.append(collapsible(entry.name, append(element('div'), ...items.map(check =>
        collapsible(check.name || check.id, element('pre', json(check.expected)), 'atom'))), 'criterion'));
    }
  }
  return [card('本卷参考答案', linkList(files), linkList(current.reference),
               linkList([{href: locationFor(blind, 'trials', reference), name: '查看参考轨迹及原始评分'}])),
          card('逐项参考值', keys)];
}
function matchRows(trials, blind, selected) {
  return trials.map(run => {
    const label = run.oracle ? 'Oracle' : run.model;
    const display = run.oracle ? (run.archive_trial <= 3 ? '参考解' : '稳定性复核') : `第 ${run.rollout} 次`;
    const target = link({href: locationFor(blind, 'trials', run), name: display});
    const row = line([label, target, `trial-${run.archive_trial}`, status(run), originalStatus(run), score(run.score), run.metrics?.tool_calls ?? '—']);
    if (run === selected) row.setAttribute('aria-current', 'true');
    return row;
  });
}
function timeline(run) {
  const query = element('input');
  query.type = 'search'; query.placeholder = '搜索轨迹步骤'; query.setAttribute('aria-label', '搜索轨迹步骤');
  const type = element('select');
  type.setAttribute('aria-label', '按事件类型筛选');
  type.add(new Option('全部事件', ''));
  for (const event of new Set(run.events.map(item => item.kind))) type.add(new Option(eventNames[event] || event, event));
  const results = element('div');
  const count = element('p', '', 'muted');
  function renderEvents() {
    const value = query.value.trim().toLowerCase();
    const rows = run.events.map((event, index) => [event, index]).filter(([event]) => {
      return (!type.value || event.kind === type.value)
        && (!value || [event.kind, eventNames[event.kind], event.name, event.body].join(' ').toLowerCase().includes(value));
    });
    count.textContent = `${rows.length} / ${run.events.length} 步`;
    results.replaceChildren(...rows.map(([event, index]) => {
      const name = `${index + 1}. ${eventNames[event.kind] || event.kind}${event.name ? ` · ${event.name}` : ''}`;
      const row = collapsible(name, element('pre', event.body), 'event');
      if (event.time) row.querySelector('summary').append(element('time', event.time));
      return row;
    }));
  }
  query.addEventListener('input', renderEvents);
  type.addEventListener('change', renderEvents);
  renderEvents();
  return card('执行轨迹', append(element('div', null, 'filters'), query, type), count, results);
}
function rewardCard(run) {
  if (!run.reward) return card('评分输出', element('p', '本场在停止时尚未评分。', 'muted'));
  const reward = run.reward;
  const progress = append(element('ul', null, 'score-bits'), ...Object.entries(reward.components).map(([key, value]) =>
    element('li', `${dimensions[key] || key} ${score(value)}`)));
  progress.append(element('li', `业务验收 ${score(reward.acceptance)} / 50`));
  const checks = [];
  for (const [key, items] of Object.entries(reward.checks)) {
    const body = element('div');
    for (const item of items) {
      const label = item.criterion || item.label || item.id || item.name || item.check || '评分明细';
      const value = item.earned != null ? `${score(item.earned)}${item.possible != null ? ` / ${score(item.possible)}` : ''}` : null;
      const suffix = value ? ` · ${value}` : (item.pass ?? item.passed) === false ? ' · 未通过' : '';
      body.append(collapsible(`${label}${suffix}`, element('pre', json(item)), 'atom'));
    }
    if (items.length) checks.push(collapsible(`${dimensions[key] || key} · ${items.length} 项`, body, 'criterion'));
  }
  const original = run.original_passed == null ? null : element('p', `冻结原判 ${originalStatus(run)}`, 'muted');
  return card('评分输出', element('p', `${score(reward.score)} / 100 · ${run.passed ? '通过' : '未通过'}`, 'score'),
              original, element('p', `过程分 ${score(reward.process_score)} / 100`, 'muted'), progress, ...checks);
}
function trialPanel(blind, model, rollout) {
  const trials = data.episodes.filter(item => item.blind === blind);
  const official = trials.filter(item => !item.oracle);
  const references = trials.filter(item => item.oracle);
  const run = trials.find(item => item.model === model && item.rollout === Number(rollout)) || official[0];
  const heading = ['模型', '场次', '档案编号', '现行状态', '冻结原判', '评分', '工具调用'];
  const mode = card('本卷模型作答', table(heading, matchRows(official, blind, run)),
                    collapsible('参考解与稳定性复核', table(heading, matchRows(references, blind, run)), 'artifact'));
  const provenance = run.oracle ? '确定性参考，未计入模型成绩。'
    : `${blind} · 原第 ${run.rollout} 次 · 档案 trial-${run.archive_trial}${run.attempt ? ` · attempt-${run.attempt}` : ''}`;
  const label = run.oracle ? `Oracle · trial-${run.archive_trial}` : run.model;
  const retries = run.retries.map(retry => collapsible(`技术重试 · ${retry.attempt}`,
    append(element('div'), linkList(retry.sources), linkList(retry.artifacts)), 'artifact'));
  const docs = card(label, element('p', provenance, 'muted'), linkList(run.sources), linkList(run.artifacts), ...retries);
  return [mode, docs, append(element('div', null, 'columns'), timeline(run), rewardCard(run))];
}
function render() {
  const [requested, active, model, rollout] = location.hash.slice(1).split('/');
  const blind = variants.includes(requested) ? requested : variants[0];
  const tab = Object.hasOwn(tabs, active) ? active : 'input';
  const current = data.variants[blind];
  const cases = variants.map(key => {
    const anchor = link({href: locationFor(key, tab), name: ''});
    anchor.append(element('span', key), document.createTextNode(data.variants[key].name));
    if (key === blind) anchor.setAttribute('aria-current', 'page');
    return anchor;
  });
  const switches = Object.entries(tabs).map(([key, name]) => {
    const anchor = link({href: locationFor(blind, key), name});
    if (key === tab) anchor.setAttribute('aria-current', 'page');
    return anchor;
  });
  document.getElementById('cases').replaceChildren(...cases);
  document.getElementById('tabs').replaceChildren(...switches);
  const panels = {input: () => inputPanel(current), rubric: () => rubricPanel(current), gold: () => goldPanel(blind, current),
                  trials: () => trialPanel(blind, model, rollout)};
  section.replaceChildren(...panels[tab]());
}
for (const model of data.model_rows) {
  const metric = element('span', null, 'metric');
  append(metric, element('strong', score(model.mean_score)), link(model.source),
         document.createTextNode(` · ${model.scored}/${model.registered} 已评分`));
  document.getElementById('overview').append(metric);
}
window.addEventListener('hashchange', render);
render();
