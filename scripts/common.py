"""Shared, PDF-independent public catalog validation."""
from pathlib import Path
from urllib.parse import urlsplit
import ipaddress
import json
import re
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
REVIEW_SECTIONS = {
    '研究问题与动机': 'motivation',
    '核心方法与架构': 'method',
    '实验设计与主要结论': 'result',
    '局限性与适用边界': 'limitations',
    '研究启发': 'takeaways',
}
SECTION_LABELS = REVIEW_SECTIONS
METADATA_LABELS = {
    '阅读优先级': 'priority',
    '专题': 'group',
    '一句话总结': 'tldr',
    '模型与底座': 'models',
    '数据集与基准': 'datasets',
    '关键词': 'keywords',
}
PUBLIC_FIELDS = {'id','title','authors','year','venue','source_url','project_url','category','arxiv_id','review','advisor_related'}
PRIVATE_PATH = re.compile(
    r'(?:file://|/Users/[^/\s]+|/home[23]?/|(?<![A-Za-z0-9])[A-Za-z]:[\\/]|'
    r'100\.(?:75|116)\.|research/plan\.md)',
    re.IGNORECASE,
)

PRIORITIES = ('核心', '优先', '参考', '背景', '按需')
LINK_LABELS = {'source_url': '论文原文', 'project_url': '代码或项目'}
INLINE_LABELS = METADATA_LABELS
REQUIRED_FIELDS = set(METADATA_LABELS.values()) | set(REVIEW_SECTIONS.values())


def public_url(value):
    if value:
        parsed = urlsplit(value)
        host = (parsed.hostname or '').rstrip('.').lower()
        try:
            private = not ipaddress.ip_address(host).is_global
        except ValueError:
            private = '.' not in host or host.endswith(('.localhost', '.local', '.internal'))
        if (parsed.scheme != 'https' or private or parsed.username is not None
                or any(c.isspace() or c == chr(92) for c in value)):
            raise ValueError('Only public HTTPS source/project URLs are supported')
    return value


def parse_review(text, number):
    fields = {}
    section = None
    body = []

    def save(label, key, value):
        if key in fields or not value.strip():
            raise ValueError(f'{number}: expected one nonempty {label} field')
        fields[key] = value.strip()

    for line in text.splitlines():
        inline = re.fullmatch(r'\*\*([^*]+)\*\*(?:[ \t]+(.*))?', line)
        heading = re.fullmatch(r'#{1,2}[ \t]+(.+)', line)
        is_field = inline and inline[1] in INLINE_LABELS
        if is_field or heading:
            if section:
                save(section, SECTION_LABELS[section], '\n'.join(body))
                section, body = None, []
            if is_field:
                save(inline[1], INLINE_LABELS[inline[1]], inline[2] or '')
            elif line.startswith('## ') or line.startswith('##\t'):
                label = heading[1].strip()
                if label in SECTION_LABELS:
                    section = label
        elif section:
            body.append(line)
    if section:
        save(section, SECTION_LABELS[section], '\n'.join(body))

    for label, key in (METADATA_LABELS | REVIEW_SECTIONS).items():
        if key in REQUIRED_FIELDS and key not in fields:
            raise ValueError(f'{number}: expected one {label} field')
        fields.setdefault(key, '')
    if fields['priority'] not in PRIORITIES:
        raise ValueError(f'{number}: invalid reading priority')
    return fields


def read_review(record):
    number = record['id']
    relative = f'reviews/{number}.md'
    if record['review'] != relative:
        raise ValueError(f'{number}: review must be {relative}')
    path = ROOT / relative
    if path.is_symlink() or path.parent.is_symlink():
        raise ValueError(f'{number}: review must be a regular source file')
    text = path.read_text(encoding='utf-8')
    if not text.startswith(f'# {number} · {record["title"]}\n'):
        raise ValueError(f'{number}: review title differs from metadata')
    validate_markup(text, number)
    for key, label in LINK_LABELS.items():
        links = re.findall(r'\[' + label + r'\]\(([^)]+)\)', text)
        expected = [record[key]] if record[key] else []
        if links != expected:
            raise ValueError(f'{number}: {label} must match catalog field {key}')
    return parse_review(text, number)


def load_catalog():
    catalog = ROOT / 'data/papers.json'
    if catalog.is_symlink() or catalog.parent.is_symlink():
        raise ValueError('The catalog must be a regular source file')
    text = catalog.read_text(encoding='utf-8')
    records = json.loads(text)
    if not isinstance(records, list) or not records:
        raise ValueError('The catalog must be a nonempty list')
    if PRIVATE_PATH.search(text):
        raise ValueError('Local information found in catalog')

    ids, titles, entries = set(), set(), []
    for item in records:
        if not isinstance(item, dict) or set(item) != PUBLIC_FIELDS:
            raise ValueError(f'Unexpected metadata fields: {item!r}')
        if not all(isinstance(item[key], str) for key in PUBLIC_FIELDS - {'authors', 'advisor_related'}):
            raise ValueError(f'{item["id"]}: expected string metadata fields')
        if not isinstance(item['authors'], list) or not all(isinstance(a, str) for a in item['authors']):
            raise ValueError(f'{item["id"]}: authors must be a list of names')
        number, title = item['id'], item['title']
        normalized = re.sub(r'\W+', '', unicodedata.normalize('NFKC', title).casefold())
        if not re.fullmatch(r'Q[0-9]{2}', number) or number in ids:
            raise ValueError(f'Duplicate or invalid paper ID: {number}')
        if not normalized or normalized in titles:
            raise ValueError(f'Duplicate or invalid title: {title}')
        ids.add(number)
        titles.add(normalized)
        if (type(item['advisor_related']) is not bool or item['category'] not in TOPICS
                or not re.fullmatch(r'[0-9]{4}', item['year']) or not item['venue'].strip()
                or not item['source_url'] or not item['authors'] or not all(a.strip() for a in item['authors'])):
            raise ValueError(f'{number}: invalid catalog metadata')
        review = read_review(item)
        if review['group'] != TOPICS[item['category']]:
            raise ValueError(f'{number}: topic differs from category')
        entries.append({
            'id': number, 'title': title, 'year': item['year'], 'venue': item['venue'],
            **review,
            'source': public_url(item['source_url']),
            'project': public_url(item['project_url']),
            'authors': item['authors'],
            'arxiv_id': item['arxiv_id'],
            'category': item['category'],
            'advisor_related': item['advisor_related'],
        })
    expected_ids = {f'Q{i:02d}' for i in range(1, len(records) + 1)}
    if ids != expected_ids or {p.stem for p in (ROOT / 'reviews').glob('*.md')} != ids:
        raise ValueError('Reviews and catalog IDs differ')
    return records, entries

TOPICS = {
    'Alpha_Mining_And_Decay': '因子挖掘与抗衰减',
    'E2E_Temporal_CrossStock': '端到端时序与跨股预测',
    'E2E_Portfolio_Optimization': '端到端决策与组合优化',
    'LLM_Multimodal_Fundamental': '大模型与基本面信息定价',
    'HFT_Microstructure_LOB': '高频微观结构与跨频建模',
}
SYNTHESIS_IDS = {f'S{i:02d}' for i in range(1, 7)}
SYNTHESIS_FIELDS = {'id', 'title', 'kind', 'topic', 'tldr', 'papers', 'file'}
MARKDOWN_LINK = re.compile(r'\[([^\[\]\n]+)\]\(([^()\s]+)\)')


def current_paper_ids():
    catalog = ROOT / 'data/papers.json'
    if not catalog.is_file():
        return PAPER_IDS
    records = json.loads(catalog.read_text(encoding='utf-8'))
    return {f'Q{i:02d}' for i in range(1, len(records) + 1)}


PAPER_IDS = current_paper_ids()


def validate_markup(text, source, paper_ids=None):
    valid_papers = current_paper_ids() if paper_ids is None else paper_ids
    if PRIVATE_PATH.search(text):
        raise ValueError(f'{source}: local information found')
    for match in MARKDOWN_LINK.finditer(text):
        target = match[2]
        if target.startswith('#'):
            if target[1:] not in valid_papers and target not in {f'#synthesis/{i}' for i in SYNTHESIS_IDS}:
                raise ValueError(f'{source}: invalid internal link {target}')
        else:
            public_url(target)


def load_syntheses(paper_ids=None):
    valid_papers = current_paper_ids() if paper_ids is None else paper_ids
    path = ROOT / 'data/syntheses.json'
    if path.is_symlink() or path.parent.is_symlink():
        raise ValueError('Synthesis index must be a regular source file')
    text = path.read_text(encoding='utf-8')
    validate_markup(text, 'Synthesis index', valid_papers)
    records = json.loads(text)
    if not isinstance(records, list):
        raise ValueError('Synthesis index must be a list')

    ids, titles, entries = set(), set(), []
    for item in records:
        if not isinstance(item, dict) or set(item) != SYNTHESIS_FIELDS:
            raise ValueError('Unexpected synthesis metadata fields')
        if not all(isinstance(item[key], str) and item[key].strip() for key in SYNTHESIS_FIELDS - {'papers'}):
            raise ValueError('Expected nonempty synthesis metadata')
        number, title = item['id'], item['title']
        if number not in SYNTHESIS_IDS or number in ids or title in titles:
            raise ValueError(f'{number}: invalid or duplicated synthesis')
        if item['kind'] not in {'专题综述', '跨战场研判'}:
            raise ValueError(f'{number}: invalid synthesis kind')
        papers = item['papers']
        if (not isinstance(papers, list) or not papers
                or not all(isinstance(p, str) and p in valid_papers for p in papers)
                or len(set(papers)) != len(papers)):
            raise ValueError(f'{number}: invalid related paper IDs')
        relative = f'synthesis/{number}.md'
        if item['file'] != relative:
            raise ValueError(f'{number}: synthesis must be {relative}')
        essay = ROOT / relative
        if essay.is_symlink() or essay.parent.is_symlink():
            raise ValueError(f'{number}: synthesis must be a regular source file')
        heading, _, body = essay.read_text(encoding='utf-8').partition('\n')
        if heading != f'# {number} · {title}' or not body.strip():
            raise ValueError(f'{number}: synthesis title differs from metadata or body is empty')
        validate_markup(body, number, valid_papers)
        ids.add(number)
        titles.add(title)
        entries.append({**item, 'body': body.strip()})
    if ids != SYNTHESIS_IDS or {p.stem for p in (ROOT / 'synthesis').glob('*.md')} != ids:
        raise ValueError('Synthesis essays and index IDs differ')
    return records, entries
