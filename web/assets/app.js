'use strict';

const $ = id => document.getElementById(id);
const papers = JSON.parse($('paper-data').textContent);
const priorities = JSON.parse(document.body.dataset.priorities);
const syntheses = JSON.parse($('synthesis-data').textContent);
const groups = [...new Set(papers.map(paper => paper.group))];
const narrow = matchMedia('(max-width: 860px)');
const colorPreference = matchMedia('(prefers-color-scheme: dark)');
const catalog = document.querySelector('.catalog');
const query = $('query');
const year = $('year');
const priority = $('priority');
const order = $('sort');
const codeOnly = $('code-only');
const advisorOnly = $('advisor-only');
const toggles = [codeOnly, advisorOnly];
const pressed = button => button.getAttribute('aria-pressed') === 'true';
const results = $('results');
const reader = $('reader');
const detail = $('paper-detail');
const reset = $('clear-filters');
const back = $('back');
const topicButtons = new Map();

let synthesis = false;
let selectedId = '';
let topic = '';
let filtered = [];
let terms = [];
let highlighter = null;
let paperLinks = new Map();
let renderedPaper = '';

const specs = [
  ['模型与底座', 'models'],
  ['数据集与基准', 'datasets'],
  ['关键词', 'keywords'],
];
const searchFields = [
  'id', 'title', 'authors', 'year', 'venue', 'group', 'category', 'arxiv_id', 'priority',
  'tldr', 'models', 'datasets', 'keywords', 'motivation', 'method', 'result', 'limitations', 'takeaways',
];
const byId = (a, b) => a.id.localeCompare(b.id, undefined, {numeric: true});
const byYear = (a, b) => Number(b.year) - Number(a.year) || byId(a, b);
const comparators = {
  priority: (a, b) => priorities.indexOf(a.priority) - priorities.indexOf(b.priority) || byYear(a, b),
  recent: byYear,
  number: byId,
};

function element(tag, className = '', value = '') {
  const node = document.createElement(tag);
  if (className) node.className = className;
  node.textContent = value;
  return node;
}

function highlight(parent, value) {
  if (!highlighter) {
    parent.append(value);
    return;
  }
  let start = 0;
  for (const match of value.matchAll(highlighter)) {
    parent.append(value.slice(start, match.index), element('mark', '', match[0]));
    start = match.index + match[0].length;
  }
  parent.append(value.slice(start));
}

function renderMarkup(parent, markup) {
  // The build escapes corpus text and validates every link before emitting HTML.
  const template = document.createElement('template');
  template.innerHTML = markup;
  if (highlighter) {
    const walker = document.createTreeWalker(template.content, NodeFilter.SHOW_TEXT);
    const nodes = [];
    while (walker.nextNode()) nodes.push(walker.currentNode);
    for (const node of nodes) {
      const fragment = document.createDocumentFragment();
      highlight(fragment, node.textContent);
      node.replaceWith(fragment);
    }
  }
  parent.append(template.content);
}

function route(id = '') {
  if (id.startsWith('S') || (!id && synthesis)) return id ? '#synthesis/' + id : '#synthesis';
  return id ? '#' + id : '#catalog';
}

function paperMeta(paper, isReader) {
  const meta = element('div', 'meta');
  if (synthesis) {
    meta.append(element('span', 'mono', paper.id), element('span', '', paper.kind));
    if (isReader) meta.append(element('span', '', paper.topic));
    return meta;
  }
  meta.append(element('span', 'mono', paper.id), element('span', 'mono', paper.year));
  meta.append(element('span', '', paper.venue));
  if (isReader) meta.append(element('span', '', paper.group));
  meta.append(element('span', '', paper.priority));
  if (paper.advisor_related) meta.append(element('span', 'code-label', '导师团队'));
  if (!isReader && paper.project) meta.append(element('span', 'code-label', 'Code'));
  return meta;
}

function paperRow(paper) {
  const row = element('li');
  const link = element('a', 'record');
  link.href = route(paper.id);
  const title = element('span', 'record-title');
  highlight(title, paper.title);
  const teaser = element('span', 'preview');
  renderMarkup(teaser, paper.preview);
  const topicLabel = synthesis ? paper.topic + ' · ' + paper.papers.length + ' 篇关联文献' : paper.group;
  link.append(paperMeta(paper, false), title, teaser, element('span', 'record-topic', topicLabel));
  link.addEventListener('click', event => {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    selectPaper(paper.id, {focusTitle: narrow.matches});
  });
  paperLinks.set(paper.id, link);
  row.append(link);
  return row;
}

function actionLink(label, url, newTab = true) {
  const link = element('a', '', label);
  link.href = url;
  if (newTab) {
    link.target = '_blank';
    link.rel = 'noopener';
  }
  return link;
}

function bibtexValue(value) {
  const escapes = {
    '\\': '\\textbackslash{}', '{': '\\{', '}': '\\}', '&': '\\&', '%': '\\%',
    '#': '\\#', '$': '\\$', '_': '\\_', '~': '\\textasciitilde{}', '^': '\\textasciicircum{}',
  };
  return value.replace(/[\\{}&%#$_~^]/g, char => escapes[char]).replace(/\s+/g, ' ');
}

function bibtex(paper) {
  const article = /review of financial studies|econometrica|journal|transactions/i.test(paper.venue);
  const preprint = /arxiv|technical report|openreview/i.test(paper.venue);
  const type = article ? 'article' : preprint || !paper.venue ? 'misc' : 'inproceedings';
  const fields = [
    ['title', bibtexValue(paper.title)],
    ['author', paper.authors.map(bibtexValue).join(' and ')],
    ['year', bibtexValue(paper.year)],
  ];
  if (type !== 'misc') fields.push([article ? 'journal' : 'booktitle', bibtexValue(paper.venue)]);
  if (paper.source) fields.push(['url', paper.source]);
  if (paper.arxiv_id) fields.push(['eprint', paper.arxiv_id], ['archivePrefix', 'arXiv']);
  return '@' + type + '{' + paper.id + ',\n' +
    fields.map(([key, value]) => '  ' + key + ' = {' + value + '}').join(',\n') + '\n}';
}

async function copyText(value) {
  try {
    await navigator.clipboard.writeText(value);
    return true;
  } catch {
    // File URLs and browsers without clipboard permission can use native selection.
    const previous = document.activeElement;
    const input = element('textarea', 'sr-only');
    input.value = value;
    input.readOnly = true;
    document.body.append(input);
    input.select();
    try {
      return document.execCommand('copy');
    } catch {
      return false;
    } finally {
      input.remove();
      previous?.focus({preventScroll: true});
    }
  }
}

function copyButton(label, value, feedback) {
  const button = element('button', '', label);
  button.type = 'button';
  let timer;
  button.addEventListener('click', async () => {
    const copied = await copyText(value);
    feedback.textContent = copied ? label + ' · 已复制' : '复制失败';
    clearTimeout(timer);
    timer = setTimeout(() => { feedback.textContent = ''; }, 2400);
  });
  return button;
}

function summaryStrip(paper) {
  const summary = element('div', 'tldr');
  summary.append(element('strong', 'tldr-label', '一句话总结'));
  renderMarkup(summary, paper.summary);
  return summary;
}

function buildReader(paper) {
  const fragment = document.createDocumentFragment();
  const title = element('h2');
  title.tabIndex = -1;
  highlight(title, paper.title);
  fragment.append(paperMeta(paper, true), title);

  if (synthesis) {
    const related = element('nav', 'related');
    related.setAttribute('aria-label', '关联文献');
    for (const id of paper.papers) {
      const link = actionLink(id, route(id), false);
      link.className = 'chip mono';
      related.append(link);
    }
    const body = element('div', 'chapter synthesis-body');
    renderMarkup(body, paper.markup);
    fragment.append(related, summaryStrip(paper), body);
    detail.replaceChildren(fragment);
    return;
  }

  fragment.append(element('p', 'authors', paper.authors.join('、')));

  const actions = element('div', 'actions');
  if (paper.source) actions.append(actionLink('原文 ↗', paper.source));
  if (paper.project) actions.append(actionLink('代码 ↗', paper.project));
  const pdf = new URL('../papers/' + paper.id + '.pdf', location.href);
  if (location.protocol === 'file:') actions.append(actionLink('本地 PDF ↗', pdf.href));
  if (['localhost', '127.0.0.1', '[::1]'].includes(location.hostname)) {
    fetch(pdf, {method: 'HEAD'}).then(response => {
      if (response.ok && response.headers.get('content-type')?.includes('application/pdf')) {
        actions.insertBefore(actionLink('本地 PDF ↗', pdf.href), feedback);
      }
    }).catch(() => {});
  }
  const feedback = element('span', 'copy-feedback');
  feedback.setAttribute('role', 'status');
  const share = new URL(route(paper.id), location.href).href;
  actions.append(copyButton('复制 BibTeX', bibtex(paper), feedback), copyButton('复制链接', share, feedback), feedback);
  fragment.append(actions);

  fragment.append(summaryStrip(paper));

  const details = element('dl', 'specs');
  for (const [label, field] of specs) {
    if (!paper[field]) continue;
    const pair = element('div');
    const value = element('dd');
    renderMarkup(value, paper.specs[field]);
    pair.append(element('dt', '', label), value);
    details.append(pair);
  }
  if (details.childElementCount) fragment.append(details);

  const chapters = $('chapters').content.cloneNode(true);
  for (const chapter of chapters.querySelectorAll('[data-field]')) {
    renderMarkup(chapter.lastElementChild, paper.markup[chapter.dataset.field]);
  }
  fragment.append(chapters);
  detail.replaceChildren(fragment);
}

function updateSelection({focusTitle = false, force = false} = {}) {
  const paper = filtered.find(item => item.id === selectedId) || (!narrow.matches ? filtered[0] : null);
  const active = paper?.id || '';
  for (const [id, link] of paperLinks) {
    if (id === active) link.setAttribute('aria-current', 'true');
    else link.removeAttribute('aria-current');
  }
  catalog.dataset.reading = String(Boolean(paper && narrow.matches));
  reader.hidden = !paper;
  if (!paper) {
    detail.replaceChildren();
  } else if (force || active !== renderedPaper) {
    buildReader(paper);
    if (active !== renderedPaper) reader.scrollTop = 0;
  }
  renderedPaper = active;
  if (focusTitle && paper) {
    window.scrollTo(0, 0);
    detail.querySelector('h2').focus({preventScroll: true});
  }
}

function renderFilters() {
  if (synthesis) {
    highlighter = null;
    filtered = [...syntheses].sort(byId);
    paperLinks = new Map();
    results.replaceChildren(...filtered.map(paperRow));
    updateSelection({force: true});
    return;
  }
  terms = [...new Set(query.value.toLowerCase().trim().split(/\s+/).filter(Boolean))];
  const escaped = terms.sort((a, b) => b.length - a.length)
    .map(term => term.replace(/[.*+?$^{}()|[\]\\]/g, '\\$&'));
  highlighter = escaped.length ? new RegExp(escaped.join('|'), 'giu') : null;

  const available = papers.filter(paper => {
    if ((year.value && paper.year !== year.value) ||
        (priority.value && paper.priority !== priority.value) ||
        (pressed(codeOnly) && !paper.project) ||
        (pressed(advisorOnly) && !paper.advisor_related)) return false;
    const searchable = searchFields.map(field => paper[field]).join(' ');
    return terms.every(term => searchable.toLowerCase().includes(term));
  });
  const counts = new Map();
  for (const paper of available) counts.set(paper.group, (counts.get(paper.group) || 0) + 1);
  for (const [group, button] of topicButtons) {
    button.lastElementChild.textContent = group ? counts.get(group) || 0 : available.length;
    button.setAttribute('aria-pressed', String(group === topic));
  }

  filtered = (topic ? available.filter(paper => paper.group === topic) : available).sort(comparators[order.value]);
  $('status').textContent = '匹配 ' + filtered.length + ' / ' + papers.length + ' 篇';
  reset.hidden = !(query.value || year.value || priority.value || topic || order.value !== 'priority' ||
    toggles.some(pressed));
  paperLinks = new Map();
  results.replaceChildren(...(filtered.length ? filtered.map(paperRow) :
    [element('li', 'empty', '没有匹配的论文。试试其他关键词或清除筛选。')]));
  updateSelection({force: true});
}

function clearFilters() {
  $('controls').reset();
  for (const toggle of toggles) toggle.setAttribute('aria-pressed', 'false');
  topic = '';
}

function selectPaper(id, {focusTitle = false} = {}) {
  const hash = route(id);
  if (location.hash !== hash) history.pushState(null, '', hash);
  selectedId = id;
  updateSelection({focusTitle});
}

function showList() {
  const previous = selectedId;
  selectPaper('');
  paperLinks.get(previous)?.focus();
}

function syncRoute() {
  const hash = location.hash;
  const wasSynthesis = synthesis;
  synthesis = hash === '#synthesis' || hash.startsWith('#synthesis/');
  const scope = synthesis ? syntheses : papers;
  const requested = hash.slice(synthesis ? '#synthesis/'.length : 1);
  selectedId = scope.some(item => item.id === requested) ? requested : '';
  if (!synthesis && selectedId && (wasSynthesis || !filtered.some(item => item.id === selectedId))) clearFilters();
  for (const [tab, current] of [[$('all-tab'), !synthesis], [$('synthesis-tab'), synthesis]]) {
    if (current) tab.setAttribute('aria-current', 'page');
    else tab.removeAttribute('aria-current');
  }
  $('filters').hidden = synthesis;
  results.setAttribute('aria-label', synthesis ? '综述清单' : '论文清单');
  reader.setAttribute('aria-label', synthesis ? '跨篇综述' : '论文解读');
  back.href = route();
  renderFilters();
  if (selectedId && narrow.matches) {
    window.scrollTo(0, 0);
    detail.querySelector('h2')?.focus({preventScroll: true});
  }
}

$('all-tab').querySelector('.count').textContent = papers.length;
$('synthesis-tab').querySelector('.count').textContent = syntheses.length;
for (const value of [...new Set(papers.map(paper => paper.year))].filter(Boolean).sort((a, b) => b - a)) {
  year.add(new Option(value, value));
}
for (const value of priorities) priority.add(new Option(value, value));
for (const group of ['', ...groups]) {
  const button = element('button', 'chip', group || '全部专题');
  button.type = 'button';
  button.append(element('span', 'count'));
  button.addEventListener('click', () => {
    topic = topic === group ? '' : group;
    renderFilters();
  });
  topicButtons.set(group, button);
  $('topics').append(button);
}

$('controls').addEventListener('submit', event => event.preventDefault());
query.addEventListener('input', renderFilters);
for (const control of [year, priority, order]) control.addEventListener('change', renderFilters);
for (const toggle of toggles) {
  toggle.addEventListener('click', () => {
    toggle.setAttribute('aria-pressed', String(!pressed(toggle)));
    renderFilters();
  });
}
reset.addEventListener('click', () => {
  clearFilters();
  renderFilters();
  query.focus();
});
back.addEventListener('click', event => {
  if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
  event.preventDefault();
  showList();
});

document.addEventListener('keydown', event => {
  const editable = event.target.closest('input, select, textarea, [contenteditable]');
  if (event.isComposing || event.ctrlKey || event.metaKey || event.altKey) return;
  if (event.key === 'Escape' && narrow.matches && selectedId && !editable) {
    showList();
    return;
  }
  if (!synthesis && event.key === 'Escape' && (event.target === query || (!editable && query.value))) {
    query.value = '';
    renderFilters();
    query.blur();
    return;
  }
  if (editable) return;
  if (event.key === '/') {
    if (synthesis) {
      history.pushState(null, '', '#catalog');
      syncRoute();
    }
    event.preventDefault();
    if (narrow.matches && selectedId) showList();
    query.focus();
    return;
  }
  const direction = {j: 1, k: -1}[event.key];
  if (!direction || !filtered.length) return;
  event.preventDefault();
  const current = filtered.findIndex(paper => paper.id === renderedPaper);
  const next = current < 0 ? (direction > 0 ? 0 : filtered.length - 1) :
    Math.max(0, Math.min(filtered.length - 1, current + direction));
  const id = filtered[next].id;
  const rowHadFocus = results.contains(document.activeElement);
  selectPaper(id, {focusTitle: narrow.matches});
  if (!narrow.matches) {
    if (rowHadFocus) paperLinks.get(id)?.focus({preventScroll: true});
    paperLinks.get(id)?.scrollIntoView({block: 'nearest'});
  }
});

const themeToggle = $('theme-toggle');
let manualTheme;
try { manualTheme = localStorage.getItem('quant-paperbase-theme'); } catch {}
function updateTheme() {
  const active = ['dark', 'light'].includes(manualTheme) ? manualTheme : colorPreference.matches ? 'dark' : 'light';
  document.documentElement.dataset.theme = active;
  themeToggle.textContent = active === 'dark' ? '浅色' : '深色';
  themeToggle.setAttribute('aria-pressed', String(active === 'dark'));
}
themeToggle.addEventListener('click', () => {
  manualTheme = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
  try { localStorage.setItem('quant-paperbase-theme', manualTheme); } catch {}
  updateTheme();
});
colorPreference.addEventListener('change', updateTheme);
narrow.addEventListener('change', () => updateSelection());
window.addEventListener('hashchange', syncRoute);
updateTheme();
syncRoute();
