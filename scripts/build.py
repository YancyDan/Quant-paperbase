"""Build the public website from the catalog and reviews."""
import csv
import html
import io
import json
import os
import re
import tempfile
from common import METADATA_LABELS, PRIORITIES, ROOT, REVIEW_SECTIONS, MARKDOWN_LINK, load_catalog, load_syntheses, public_url

DIST = ROOT / 'dist'



INLINE = re.compile(r'(?P<code>\x60[^\x60\n]+\x60)|(?P<math>\$[^$\n]+\$)|'
                    r'(?P<link>\[[^\[\]\n]+\]\([^()\s]+\))|'
                    r'(?P<strong>\*\*.+?\*\*)|(?P<em>\*[^*\n]+\*)')
LIST = re.compile(r'( *)([-*+] |\d+[.)] )(.*)')
SYMBOLS = dict(alpha='α', beta='β', theta='θ', mu='μ', Sigma='Σ', Delta='Δ',
               epsilon='ε', partial='∂', propto='∝', cdot='·', times='×',
               ll='≪', to='→', leq='≤', geq='≥', sum='∑', approx='≈', top='⊤', text='',
               mathbb='', mathbf='')
SYMBOLS['in'] = '∈'


def math_markup(value):
    value = re.sub(r'\\(hat|bar)\{(\S+?)\}', lambda m: m[2] + ('̂' if m[1] == 'hat' else '̄'), value)
    value = re.sub(r'\\([a-zA-Z]+)', lambda m: SYMBOLS.get(m[1], m[0]), value)
    value = re.sub(r'\\frac\{([^{}]+)\}\{([^{}]+)\}', r'(\1)/(\2)', value)
    parts = re.split(r'([_^](?:\{[^{}]+\}|[\w*]))', value)
    for index, part in enumerate(parts):
        if index % 2:
            tag = 'sub' if part[0] == '_' else 'sup'
            parts[index] = f'<{tag}>{html.escape(part[1:].strip("{}"))}</{tag}>'
        else:
            parts[index] = html.escape(part.replace('{', '').replace('}', ''))
    return '<span class="math">' + ''.join(parts) + '</span>'


def inline_markup(text, link_prefix=''):
    parts = []
    cursor = 0
    for match in INLINE.finditer(text):
        parts.append(html.escape(text[cursor:match.start()]))
        value = match[0]
        if match.lastgroup == 'math':
            parts.append(math_markup(value[1:-1]))
        elif match.lastgroup == 'link':
            label, target = MARKDOWN_LINK.fullmatch(value).groups()
            target = link_prefix + target if target.startswith('#') else public_url(target)
            parts.append(f'<a href="{html.escape(target, quote=True)}">{inline_markup(label)}</a>')
        elif match.lastgroup == 'code':
            parts.append(f'<code>{html.escape(value[1:-1])}</code>')
        else:
            tag, size = ('strong', 2) if match.lastgroup == 'strong' else ('em', 1)
            parts.append(f'<{tag}>{inline_markup(value[size:-size], link_prefix)}</{tag}>')
        cursor = match.end()
    return ''.join(parts) + html.escape(text[cursor:])


def cells(line):
    return [cell.strip().replace(r'\|', '|') for cell in re.split(r'(?<!\\)\|', line.strip('|'))]


def render_list(lines, cursor, inline):
    first = LIST.fullmatch(lines[cursor])
    indent = len(first[1])
    ordered = first[2][0].isdigit()
    tag = 'ol' if ordered else 'ul'
    start = f' start="{re.match(r"[0-9]+", first[2])[0]}"' if ordered else ''
    items = []
    while cursor < len(lines):
        item = LIST.fullmatch(lines[cursor])
        if not item or len(item[1]) != indent or item[2][0].isdigit() != ordered:
            break
        body = inline(item[3])
        cursor += 1
        while cursor < len(lines):
            nested = LIST.fullmatch(lines[cursor])
            if not nested or len(nested[1]) <= indent:
                break
            children, cursor = render_list(lines, cursor, inline)
            body += children
        items.append(f'<li>{body}</li>')
    return f'<{tag}{start}>{"".join(items)}</{tag}>', cursor


def review_markup(text, link_prefix=''):
    blocks = []
    lines = [raw.rstrip() for raw in text.splitlines()]
    cursor = 0

    def inline(value):
        return inline_markup(value, link_prefix)

    while cursor < len(lines):
        line = lines[cursor]
        cursor += 1
        if not line:
            continue
        if line.startswith(('## ', '### ')):
            heading, _, label = line.partition(' ')
            tag = 'h' + str(len(heading) + bool(link_prefix))
            blocks.append(f'<{tag}>{inline(label)}</{tag}>')
            continue
        if line.startswith('|') and cursor < len(lines) and lines[cursor].startswith('|'):
            headers, delimiters = cells(line), cells(lines[cursor])
            if len(headers) == len(delimiters) and all(re.fullmatch(r':?-{3,}:?', c) for c in delimiters):
                cursor += 1
                head = ''.join(f'<th scope="col">{inline(c)}</th>' for c in headers)
                rows = []
                while cursor < len(lines) and lines[cursor].startswith('|'):
                    row = cells(lines[cursor])
                    if len(row) != len(headers):
                        raise ValueError(f'Markdown table expects {len(headers)} columns: {lines[cursor]}')
                    rows.append('<tr>' + ''.join(f'<td>{inline(c)}</td>' for c in row) + '</tr>')
                    cursor += 1
                blocks.append('<div class="table-scroll" tabindex="0" role="region" aria-label="论文对比表">'
                              f'<table><thead><tr>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>')
                continue
        if LIST.fullmatch(line):
            rendered, cursor = render_list(lines, cursor - 1, inline)
            blocks.append(rendered)
            continue
        paragraph = [line]
        while (cursor < len(lines) and lines[cursor] and not lines[cursor].startswith(('#', '|'))
               and not LIST.fullmatch(lines[cursor])):
            paragraph.append(lines[cursor])
            cursor += 1
        blocks.append(f'<p>{inline(" ".join(paragraph))}</p>')
    return ''.join(blocks)


def render_site(records, entries, synthesis_records, syntheses):
    template = (ROOT / 'web/index.html').read_text(encoding='utf-8')
    def json_payload(value):
        return json.dumps(value, ensure_ascii=False, indent=2).replace('<', r'\u003c')

    paper_payload = [
        {**entry, 'markup': {key: review_markup(entry[key]) for key in REVIEW_SECTIONS.values()},
         'summary': review_markup(entry['tldr']), 'preview': inline_markup(entry['tldr']),
         'specs': {key: inline_markup(entry[key]) for key in ('models', 'datasets', 'keywords')}}
        for entry in entries
    ]
    synthesis_payload = [
        {key: value for key, value in entry.items() if key != 'body'}
        | {'markup': review_markup(entry['body']), 'summary': review_markup(entry['tldr']),
           'preview': inline_markup(entry['tldr'])}
        for entry in syntheses
    ]
    sections = '\n      '.join(
        f'<section class="chapter" data-field="{key}"><h3>{html.escape(label)}</h3><div></div></section>'
        for label, key in REVIEW_SECTIONS.items()
    )
    slots = {
        '{{PRIORITIES}}': html.escape(json.dumps(PRIORITIES, ensure_ascii=False), quote=True),
        '{{REVIEW_SECTIONS}}': sections,
        '{{PAPER_DATA}}': json_payload(paper_payload),
        '{{SYNTHESIS_DATA}}': json_payload(synthesis_payload),
    }
    for slot in slots:
        if template.count(slot) != 1:
            raise ValueError(f'Reader template requires exactly one {slot}')
    page = re.sub(r'\{\{[A-Z_]+\}\}', lambda match: slots[match[0]], template)
    files = {
        'index.html': page.encode(),
        'assets/style.css': (ROOT / 'web/assets/style.css').read_bytes(),
        'assets/app.js': (ROOT / 'web/assets/app.js').read_bytes(),
        'data/syntheses.json': (json.dumps(synthesis_records, ensure_ascii=False, indent=2) + '\n').encode(),
        'data/papers.json': (json.dumps(records, ensure_ascii=False, indent=2) + '\n').encode(),
    }
    table = io.StringIO(newline='')
    columns = ['id','title','authors','year','venue','category','topic','priority','advisor_related','source_url','project_url']
    writer = csv.DictWriter(table,fieldnames=columns); writer.writeheader()
    by_id = {r['id']:r for r in records}
    for entry in entries:
        record = by_id[entry['id']]
        writer.writerow({'id':entry['id'],'title':entry['title'],'authors':'; '.join(record['authors']),'year':entry['year'],'venue':entry['venue'],'category':record['category'],'topic':entry['group'],'priority':entry['priority'],'advisor_related':record['advisor_related'],'source_url':entry['source'],'project_url':entry['project']})
    files['master_table.csv'] = ('\ufeff' + table.getvalue()).encode()
    def document(title,body):
        return '<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>'+html.escape(title)+' · Quant PaperBase</title><link rel="stylesheet" href="assets/style.css"><body><main class="shell document"><p><a href="index.html">返回文献库</a></p><h1>'+html.escape(title)+'</h1>'+body+'</main></body></html>'
    sections=[]
    for e in entries:
        title = html.escape(e['id'] + ' · ' + e['title'])
        meta = html.escape(' · '.join((e['year'], e['venue'], e['priority'])))
        section = f'<article id="{e["id"]}"><h2>{title}</h2><p>{meta}</p>'
        if e['source']:
            source = html.escape(e['source'], quote=True)
            section += f'<p><a href="{source}" target="_blank" rel="noopener">论文原文</a></p>'
        for label, key in (METADATA_LABELS | REVIEW_SECTIONS).items():
            if key not in {'priority', 'group'} and e[key]:
                section += f'<h3>{html.escape(label)}</h3>{review_markup(e[key], 'index.html')}'
        sections.append(section+'</article>')
    files['reading-guide.html'] = document('逐篇总览', ''.join(sections)).encode()
    essays = []
    for entry in syntheses:
        number = entry['id']
        title = html.escape(entry['title'])
        related = ' · '.join(f'<a href="index.html#{paper}">{paper}</a>' for paper in entry['papers'])
        body = review_markup(entry['body'], 'index.html')
        essays.append(f'<article id="{number}"><h2>{number} · {title}</h2>'
                      f'<p>{html.escape(entry["kind"])} · {html.escape(entry["topic"])}</p>'
                      f'<p>{related}</p>{review_markup(entry["tldr"])}{body}</article>')
    files['synthesis.html'] = document('跨篇综述', ''.join(essays)).encode()
    about = (
        f'<p>Quant PaperBase 收录 {len(records)} 篇量化投资文献及 {len(syntheses)} 篇跨篇综述。</p>'
        '<h2>阅读方式</h2><p>按专题、年份或阅读优先级查找论文，也可从跨篇综述跳转到逐篇解读。</p>'
        '<p><a href="https://github.com/YancyDan/Quant-paperbase">GitHub 仓库</a>'
        ' · <a href="master_table.csv">下载文献总表</a></p>'
    )
    files['about.html'] = document('关于文献库', about).encode()
    files['.nojekyll'] = b''
    return files


def write_site(output, files):
    if output.is_symlink():
        raise ValueError(f'Refusing a linked output directory: {output}')
    for name in files:
        path = output / name
        if path.is_symlink() or any(parent.is_symlink() for parent in path.parents
                                    if parent.is_relative_to(output)):
            raise ValueError(f'Refusing a linked output path: {path}')
    for name, data in files.items():
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
            tmp_path = path.parent / os.path.basename(tmp.name)
            try:
                tmp.write(data)
                tmp.close()
                tmp_path.chmod(0o644)
                tmp_path.replace(path)
            finally:
                tmp_path.unlink(missing_ok=True)


def build():
    records, entries = load_catalog()
    synthesis_records, syntheses = load_syntheses()
    files = render_site(records, entries, synthesis_records, syntheses)
    unexpected = [p for p in DIST.rglob('*')
                  if p.is_symlink() or (p.is_file() and
                     p.name != '.DS_Store' and p.relative_to(DIST).as_posix() not in files)]
    if unexpected:
        raise ValueError(f'Unexpected deployment files: {unexpected}')
    write_site(DIST, files)
    for metadata in DIST.rglob('.DS_Store'):
        metadata.unlink()
    print(f'Built {len(entries)} public reviews, {len(syntheses)} syntheses and {len(files)} deployment files.')


if __name__ == '__main__':
    build()
