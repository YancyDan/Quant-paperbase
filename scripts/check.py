"""Validate the public catalog and the exact Pages artifact."""
import argparse
import subprocess
from html.parser import HTMLParser
from urllib.parse import unquote, urlsplit

from build import DIST, render_site
from common import PAPER_IDS, SYNTHESIS_IDS, PRIVATE_PATH, ROOT, load_catalog, load_syntheses, public_url


class Links(HTMLParser):
    def __init__(self, page, files):
        super().__init__()
        self.page = page
        self.files = files
        self.ids = set()
        self.references = []

    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if key == 'id':
                self.ids.add(value)
            if key not in {'href', 'src'} or not value:
                continue
            url = urlsplit(value)
            if url.scheme == 'https' and url.hostname:
                public_url(value)
                continue
            if url.scheme or url.netloc:
                raise ValueError(f'Non-public URL in {self.page}: {value}')
            if url.path and unquote(url.path) not in self.files:
                raise ValueError(f'Invalid relative link in {self.page}: {value}')
            if url.fragment:
                self.references.append((unquote(url.path) or self.page, unquote(url.fragment)))


def check_dist(output, expected):
    if output.is_symlink():
        raise ValueError('Deployment root is a symlink')
    actual = {}
    for path in output.rglob('*'):
        if path.is_symlink():
            raise ValueError(f'Symlink in deployment: {path}')
        if path.is_file():
            actual[path.relative_to(output).as_posix()] = path
    if actual.keys() != expected.keys():
        raise ValueError(f'Wrong deployment files: {actual.keys() ^ expected.keys()}')
    pages = {}
    for name, path in actual.items():
        data = path.read_bytes()
        if data != expected[name]:
            raise ValueError(f'Stale or modified deployment file: {name}')
        text = data.decode('utf-8-sig')
        if PRIVATE_PATH.search(text):
            raise ValueError(f'Local information in deployment: {name}')
        if name.endswith('.html'):
            pages[name] = Links(name, expected)
            pages[name].feed(text)
    pages['index.html'].ids.update({'catalog', 'synthesis', *PAPER_IDS,
                                    *(f'synthesis/{i}' for i in SYNTHESIS_IDS)})
    for page, parser in pages.items():
        for target, fragment in parser.references:
            if target not in pages or fragment not in pages[target].ids:
                raise ValueError(f'Invalid fragment in {page}: {target}#{fragment}')


def check(dist=False):
    records, entries = load_catalog()
    synthesis_records, syntheses = load_syntheses()
    expected = render_site(records, entries, synthesis_records, syntheses)
    for folder in ('data', 'reviews', 'synthesis', 'web'):
        for path in (ROOT / folder).rglob('*'):
            if path.is_symlink():
                raise ValueError(f'Symlink in public source: {path.relative_to(ROOT)}')
            if not path.is_file() or path.name == '.DS_Store':
                continue
            if path.suffix.lower() == '.pdf':
                raise ValueError('PDF found in public source')
            if PRIVATE_PATH.search(path.read_text(encoding='utf-8')):
                raise ValueError(f'Private path found: {path.relative_to(ROOT)}')
    if (ROOT / '.git').exists():
        tracked = subprocess.check_output(['git', 'ls-files', '--cached', '-z'], cwd=ROOT)
        for name in tracked.decode().split('\0'):
            if (name.startswith(('papers/', 'research/', 'archive/', '.preview/', 'dist/')) or
                    name.lower().endswith(('.pdf', '.pem', '.key', '.zip', '.tar')) or
                    '/.env' in '/' + name):
                raise ValueError(f'Forbidden tracked file: {name}')
    if dist:
        check_dist(DIST, expected)
        print('Deployment files, public data and relative links verified')
    print(f'Public catalog valid: {len(entries)} reviews; '
          f'{len(syntheses)} syntheses')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dist', action='store_true')
    check(dist=parser.parse_args().dist)
