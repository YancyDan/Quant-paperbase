"""Contracts for the Quant PaperBase corpus, reader and Pages artifact."""
import csv
import io
import json
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch

import common
from build import inline_markup, render_site, review_markup, write_site
from check import Links, check_dist


class CorpusTests(unittest.TestCase):
    def test_full_catalog(self):
        records, entries = common.load_catalog()
        self.assertEqual({record['id'] for record in records}, common.PAPER_IDS)
        self.assertEqual({entry['group'] for entry in entries}, set(common.TOPICS.values()))
        self.assertTrue(any(entry['advisor_related'] for entry in entries))
        for entry in entries:
            with self.subTest(paper=entry['id']):
                self.assertIs(type(entry['advisor_related']), bool)
                self.assertTrue(all(entry[field] for field in common.REQUIRED_FIELDS))

    def test_synthesis_manifest(self):
        records, essays = common.load_syntheses()
        self.assertEqual({essay['id'] for essay in essays}, common.SYNTHESIS_IDS)
        self.assertEqual({r['kind'] for r in records}, {'专题综述', '跨战场研判'})
        for essay in essays:
            self.assertTrue(set(essay['papers']) <= common.PAPER_IDS)
            common.validate_markup(essay['body'], essay['id'])

    def test_review_rejects_mismatched_title_and_link(self):
        record = common.load_catalog()[0][0]
        for change in ({'title': 'Different title'}, {'source_url': 'https://example.org/other'}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                common.read_review(record | change)

    def test_review_rejects_missing_chapter(self):
        raw = (common.ROOT / 'reviews/Q01.md').read_text(encoding='utf-8')
        with self.assertRaisesRegex(ValueError, '研究启发'):
            common.parse_review(raw.split('## 研究启发')[0], 'Q01')

    def test_manifest_rejects_unknown_related_paper(self):
        records, _ = common.load_syntheses()
        records[0]['papers'] = ['Q99']
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'data').mkdir()
            (root / 'data/syntheses.json').write_text(json.dumps(records), encoding='utf-8')
            with patch.object(common, 'ROOT', root), self.assertRaisesRegex(ValueError, 'related paper'):
                common.load_syntheses()

    def test_private_and_invalid_targets(self):
        for target in (
            '#Q99', '#synthesis/S99', 'http://example.org', 'https://localhost/x',
            'https://127.0.0.2/x', 'https://[::1]/x', 'https://192.168.1.4/x',
            'file:///private/note', 'https://example.org@127.0.0.1/x',
        ):
            with self.subTest(target=target), self.assertRaises(ValueError):
                common.validate_markup(f'[test]({target})', 'fixture')
        with self.assertRaises(ValueError):
            common.validate_markup('Local directory /Users/example/private', 'fixture')
        common.validate_markup('[paper](#Q01) [synthesis](#synthesis/S03)', 'fixture')


class MarkupTests(unittest.TestCase):
    def test_inline_syntax_and_escaping(self):
        rendered = inline_markup('**strong** *italic* ' + chr(96) + '<code>' + chr(96)
                                 + r' $\beta_i$ [Q01](#Q01) <img src=x>')
        self.assertIn('<strong>strong</strong> <em>italic</em>', rendered)
        self.assertIn('<code>&lt;code&gt;</code>', rendered)
        self.assertIn('β<sub>i</sub>', rendered)
        self.assertIn('<a href="#Q01">Q01</a>', rendered)
        self.assertNotIn('<img', rendered)
        self.assertNotIn('$', rendered)
        with self.assertRaises(ValueError):
            inline_markup('[bad](javascript:evil)')

    def test_table_lists_and_standalone_route(self):
        rendered = review_markup(
            '## Comparison\n\n1. First\n2. Second\n\n- Item\n\n'
            '| Paper | Finding |\n| --- | --- |\n| [S03](#synthesis/S03) | **Result** |\n',
            'index.html',
        )
        self.assertIn('<h3>Comparison</h3>', rendered)
        self.assertIn('<ol start="1"><li>First</li><li>Second</li></ol>', rendered)
        self.assertIn('<ul><li>Item</li></ul>', rendered)
        self.assertIn('class="table-scroll" tabindex="0"', rendered)
        self.assertIn('<th scope="col">Paper</th>', rendered)
        self.assertIn('<td><strong>Result</strong></td>', rendered)
        self.assertIn('href="index.html#synthesis/S03"', rendered)
        with self.assertRaisesRegex(ValueError, 'expects 2 columns'):
            review_markup('| A | B |\n| --- | --- |\n| A | B | C |')

    def test_indented_lists_keep_parent_items(self):
        self.assertEqual(
            review_markup('1. Parent\n   - Child\n2. Next'),
            '<ol start="1"><li>Parent<ul><li>Child</li></ul></li><li>Next</li></ol>',
        )


class PublicationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.artifact = render_site(*common.load_catalog(), *common.load_syntheses())

    def test_exact_publication_files_and_csv(self):
        expected = {
            'index.html', 'assets/style.css', 'assets/app.js', 'data/papers.json',
            'data/syntheses.json', 'master_table.csv', 'reading-guide.html',
            'synthesis.html', 'about.html', '.nojekyll',
        }
        self.assertEqual(set(self.artifact), expected)
        rows = list(csv.DictReader(io.StringIO(self.artifact['master_table.csv'].decode('utf-8-sig'))))
        self.assertEqual({row['id'] for row in rows}, common.PAPER_IDS)
        self.assertIn('advisor_related', rows[0])

    def test_reader_payloads_and_public_links(self):
        page = self.artifact['index.html'].decode()
        for key, expected in [('paper', common.PAPER_IDS), ('synthesis', common.SYNTHESIS_IDS)]:
            with self.subTest(key=key):
                payload = re.search(fr'<script type="application/json" id="{key}-data">([\s\S]+?)</script>', page)[1]
                self.assertNotIn('<', payload)
                entries = json.loads(payload)
                self.assertEqual({entry['id'] for entry in entries}, expected)
                self.assertTrue(all(entry['markup'] for entry in entries))
        self.assertIn('href="#synthesis"', page)
        self.assertIn('https://github.com/YancyDan/Quant-paperbase', page)
        essay = self.artifact['synthesis.html'].decode()
        self.assertIn('href="index.html#Q01"', essay)
        self.assertIn('<table>', essay)

    def test_artifact_validation_rejects_modified_and_extra_files(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            write_site(output, self.artifact)
            check_dist(output, self.artifact)
            (output / 'about.html').write_text('stale', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'Stale or modified'):
                check_dist(output, self.artifact)
            write_site(output, self.artifact)
            (output / 'private.pdf').touch()
            with self.assertRaisesRegex(ValueError, 'Wrong deployment files'):
                check_dist(output, self.artifact)

    def test_link_checker_rejects_missing_path_and_fragment(self):
        with self.assertRaisesRegex(ValueError, 'Invalid relative link'):
            Links('index.html', self.artifact).feed('<a href="missing.html">missing</a>')
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            files = self.artifact | {'about.html': b'<a href="index.html#Q99">missing</a>'}
            write_site(output, files)
            with self.assertRaisesRegex(ValueError, 'Invalid fragment'):
                check_dist(output, files)


if __name__ == '__main__':
    unittest.main()
