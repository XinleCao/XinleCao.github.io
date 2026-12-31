import copy
import importlib.util
import json
import re
import subprocess
import unittest
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('build_site', ROOT / 'scripts/build_site.py')
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)


class Elements(HTMLParser):
    def __init__(self):
        super().__init__()
        self.elements = []
    def handle_starttag(self, tag, attrs):
        self.elements.append((tag, dict(attrs)))


class SiteTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / 'content/profile.json').read_text())
        self.html = builder.render(self.data)
        parser = Elements()
        parser.feed(self.html)
        self.elements = parser.elements

    def test_generated_page_is_current(self):
        self.assertEqual((ROOT / 'site/index.html').read_text(), self.html)

    def test_search_console_and_sitemap(self):
        head = self.html.split('</head>', 1)[0]
        self.assertEqual(head.count('name="google-site-verification"'), 1)
        root = ET.parse(ROOT / 'site/sitemap.xml').getroot()
        ns = '{http://www.sitemaps.org/schemas/sitemap/0.9}'
        self.assertEqual(root.tag, ns + 'urlset')
        urls = [e.text for e in root.findall(f'{ns}url/{ns}loc')]
        pages = sorted((ROOT / 'site/papers').glob('*.html'))
        expected = [builder.PUBLIC_BASE] + [builder.PUBLIC_BASE + 'papers/' + p.name for p in pages]
        self.assertCountEqual(urls, expected)

    def test_paper_illustrations(self):
        papers = self.data['publications'] + self.data['preprints']
        drawings = set()
        for paper in papers:
            with self.subTest(paper=paper['id']):
                entry = builder.publication(paper, self.data['name'])
                figures = re.findall(r'<svg .*?</svg>', entry, flags=re.S)
                self.assertEqual(len(figures), 1)
                svg = ET.fromstring(figures[0])
                self.assertEqual(svg.get('viewBox'), '0 0 240 144')
                self.assertEqual(svg.get('aria-hidden'), 'true')
                self.assertNotIn(figures[0], drawings)
                drawings.add(figures[0])

    def test_all_selected_work_is_server_rendered(self):
        self.assertEqual(len(self.data['publications']), 8)
        expected = len(self.data['publications']) + len(self.data.get('preprints', []))
        self.assertEqual(sum(t == 'li' and a.get('class') == 'publication' for t, a in self.elements), expected)
        self.assertIn('Accepted', self.html)
        self.assertIn('Database Technical Committee recommendation', self.html)
        self.assertNotIn('Under Submission', self.html)
        self.assertEqual(sum(t == 'h1' for t, a in self.elements), 1)

    def test_recent_updates_show_three_items(self):
        data = copy.deepcopy(self.data)
        data['news'].append({'date': '2020', 'text': 'Earlier announcement'})
        result = builder.render(data)
        parser = Elements()
        parser.feed(result)
        self.assertEqual(sum(t == 'div' and a.get('class') == 'news-row' for t, a in parser.elements), 3)
        self.assertNotIn('Earlier announcement', result)

    def test_preprints_use_unique_ids_and_safe_links(self):
        data = copy.deepcopy(self.data)
        data['preprints'][0]['id'] = data['publications'][0]['id']
        with self.assertRaises(ValueError):
            builder.render(data)
        data = copy.deepcopy(self.data)
        data['preprints'][0]['links'][0]['url'] = 'javascript:alert(1)'
        with self.assertRaises(ValueError):
            builder.render(data)
        data['preprints'] = []
        self.assertNotIn('id="preprints"', builder.render(data))

    def test_links_and_local_assets(self):
        ids = [a['id'] for t, a in self.elements if 'id' in a]
        self.assertEqual(len(ids), len(set(ids)))
        for tag, attrs in self.elements:
            for key in ('href', 'src'):
                if key not in attrs:
                    continue
                value = attrs[key]
                if value.startswith('#'):
                    self.assertIn(value[1:], ids)
                elif value.startswith(('https://', 'mailto:')):
                    continue
                else:
                    self.assertFalse(value.startswith('/'), 'Must work at a project URL prefix')
                    self.assertTrue((ROOT / 'site' / value).is_file(), value)

    def test_accessible_and_no_embedded_forms_or_dashboards(self):
        self.assertIn(('html', {'lang': 'en'}), self.elements)
        self.assertIn('width=device-width', self.html)
        for tag, attrs in self.elements:
            self.assertNotIn(tag, ('iframe', 'form'))
            if tag == 'img':
                self.assertTrue(attrs.get('alt'))
                self.assertTrue(attrs.get('width'))
                self.assertTrue(attrs.get('height'))
        self.assertIn('Skip to content', self.html)
        self.assertIn('prefers-reduced-motion', (ROOT / 'site/assets/style.css').read_text())

    def test_only_authorized_analytics_with_privacy_options(self):
        scripts = [a for tag, a in self.elements if tag == 'script']
        self.assertEqual(scripts, [{
            'defer': None,
            'src': 'https://cloud.umami.is/script.js',
            'data-website-id': '553f7ed7-708c-45b0-8aff-ea6aa9646c4f',
            'data-domains': 'xinlecao.github.io',
            'data-exclude-search': 'true',
            'data-exclude-hash': 'true',
            'data-do-not-track': 'true',
        }])
        self.assertNotIn('data-distinct-id', self.html)
        self.assertNotIn('umami.identify', self.html)
        self.assertNotIn('cloud.umami.is/share/', self.html)

    def test_public_file_allowlist(self):
        actual = {str(p.relative_to(ROOT / 'site')) for p in (ROOT / 'site').rglob('*') if p.is_file()}
        self.assertEqual(actual, {
            'index.html', '.nojekyll', 'sitemap.xml',
            'assets/style.css', 'assets/portrait.png', 'assets/favicon.svg', 'assets/lakeside.svg',
            'papers/path-oram-expansion.pdf', 'papers/path-oram-expansion.html',
            'papers/ndope.pdf', 'papers/ndope.html',
            'papers/sylva.pdf', 'papers/sylva.html',
            'papers/tieredomap.pdf', 'papers/tieredomap.html',
        })

    def test_public_repository_file_allowlist(self):
        if not (ROOT / '.git').exists():
            self.skipTest('Repository has not been initialized')
        paths = subprocess.check_output(['git', '-C', str(ROOT), 'ls-files', '--cached', '--others', '--exclude-standard', '-z']).decode().split('\0')
        self.assertEqual(set(filter(None, paths)), {
            '.gitignore', '.github/workflows/pages.yml', 'README.md',
            'content/profile.json', 'scripts/build_site.py', 'tests/test_site.py',
            'site/index.html', 'site/.nojekyll', 'site/sitemap.xml', 'site/assets/style.css',
            'site/assets/portrait.png', 'site/assets/favicon.svg', 'site/assets/lakeside.svg',
            'site/papers/path-oram-expansion.pdf', 'site/papers/path-oram-expansion.html',
            'site/papers/ndope.pdf', 'site/papers/ndope.html',
            'site/papers/sylva.pdf', 'site/papers/sylva.html',
            'site/papers/tieredomap.pdf', 'site/papers/tieredomap.html',
        })

    def test_scholar_citation_pages_and_local_pdfs(self):
        hosted = [p for p in self.data.get('preprints', []) if p.get('pdf')]
        self.assertEqual([p['id'] for p in hosted], ['path-oram-expansion', 'ndope', 'sylva', 'tieredomap'])
        for p in hosted:
            with self.subTest(paper=p['id']):
                pdf_path = ROOT / 'site' / p['pdf']
                page_path = ROOT / 'site' / p['page']
                self.assertTrue(pdf_path.is_file())
                self.assertTrue(page_path.is_file())
                self.assertEqual(pdf_path.parent, page_path.parent)
                self.assertLessEqual(pdf_path.stat().st_size, builder.MAX_SCHOLAR_PDF_BYTES)
                self.assertTrue(pdf_path.read_bytes().startswith(b'%PDF-1.'))
                page_html = page_path.read_text()
                self.assertEqual(page_html, builder.render_paper_page(p, self.data))
                parser = Elements()
                parser.feed(page_html)
                metas = [(a.get('name'), a.get('content')) for t, a in parser.elements if t == 'meta' and 'name' in a]
                self.assertIn(('citation_title', p['title']), metas)
                self.assertEqual([c for n, c in metas if n == 'citation_author'], p['authors'])
                self.assertIn(('citation_publication_date', p['date']), metas)
                self.assertIn(('citation_pdf_url', f"https://xinlecao.github.io/{p['pdf']}"), metas)
                self.assertNotIn('<script', page_html)
                self.assertNotIn('file://', page_html)
                self.assertNotIn('http://', page_html)

    def test_public_readme_is_minimal(self):
        self.assertEqual((ROOT / 'README.md').read_text(),
                         '# Xinle Cao\n\n[Homepage](https://xinlecao.github.io/)\n')

    def test_navigation_link_schemes(self):
        links = [attrs['href'] for tag, attrs in self.elements if tag == 'a' and 'href' in attrs]
        self.assertTrue(links)
        for value in links:
            self.assertTrue(value.startswith(('https://', 'mailto:', '#')), value)

    def test_injection_is_escaped(self):
        data = copy.deepcopy(self.data)
        data['bio'][0] = '<img src=x onerror=alert(1)>'
        result = builder.render(data)
        self.assertIn('&lt;img src=x onerror=alert(1)&gt;', result)
        self.assertNotIn('<img src=x', result)

    def test_unsafe_links_rejected(self):
        for value in ('javascript:alert(1)', 'file:///private/document', 'https://github.com@evil.invalid/x', 'https://localhost/x', 'https://github.com/x\ny', 'https://github.com:8080/x'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                builder.safe_url(value)

    def test_bad_authorship_and_duplicate_ids_rejected(self):
        data = copy.deepcopy(self.data)
        data['publications'][0]['corresponding'] = ['Unknown author']
        with self.assertRaises(ValueError):
            builder.render(data)
        data = copy.deepcopy(self.data)
        data['publications'][1]['id'] = data['publications'][0]['id']
        with self.assertRaises(ValueError):
            builder.render(data)

    def test_empty_email_rejected(self):
        data = copy.deepcopy(self.data)
        data['email'] = ''
        with self.assertRaises(ValueError):
            builder.render(data)

    def test_advisor_links_and_email_unchanged(self):
        advisor_links = [a for t, a in self.elements if t == 'a' and a.get('href') == 'https://jianliu.phd/']
        self.assertEqual(len(advisor_links), 2)
        self.assertIn('advised by <a href="https://jianliu.phd/"', self.html)
        email_links = [a for t, a in self.elements if t == 'a' and a.get('href', '').startswith('mailto:')]
        self.assertEqual([a['href'] for a in email_links], ['mailto:xinle@zju.edu.cn'] * 2)

    def test_advisor_content_is_validated_and_escaped(self):
        data = copy.deepcopy(self.data)
        data['advisor']['url'] = 'javascript:alert(1)'
        with self.assertRaises(ValueError):
            builder.render(data)
        data['advisor'] = {'label': '', 'url': 'https://jianliu.phd/'}
        with self.assertRaises(ValueError):
            builder.render(data)
        result = builder.advisor_text('<b>Jian Liu</b>', self.data['advisor'])
        self.assertTrue(result.startswith('&lt;b&gt;<a '))
        self.assertTrue(result.endswith('</a>&lt;/b&gt;'))


if __name__ == '__main__':
    unittest.main()
