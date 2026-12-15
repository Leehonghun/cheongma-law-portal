import importlib.util
import json
import re
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('pack', ROOT / 'scripts/build_public_site.py')
pack = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pack)
html = (ROOT / ('portal-shell.html' if (ROOT / 'portal-shell.html').is_file() else 'index.html')).read_text(encoding='utf-8')
assert 'width: 90px' in html and '.module-btn { white-space: nowrap;' in html
assert '정상 수집 기관 비율' in html and '전체 법규 검증 아님' not in html
scripts = re.findall(r'<script>(.*?)</script>', html, re.S)
assert len(scripts) == 1
check = Path(tempfile.gettempdir()) / 'cheongma-portal-check.js'
check.write_text(scripts[0], encoding='utf-8')
policy = scripts[0][scripts[0].index('function normalizeArchiveRow'):scripts[0].index('async function loadPortalData')]
policy += '''
const assert = require('node:assert/strict');
const base={original:'guide.pdf',url:'./archive-files/guide.pdf',size_bytes:95*1024*1024};
assert.equal(normalizeArchiveRow(base,false).url,base.url);
for(const row of [{...base,original:'[대외비]guide.pdf'},{...base,size_bytes:base.size_bytes+1},{...base,access:'PC_ONLY'}]) {
 const r=normalizeArchiveRow(row,false);assert.equal(r.url,'');assert.equal(r.isConfidential,true);
}
for(const url of ['./local-files/aaaaaaaaaaaaaaaaaaaaaaaa','file:///D:/private.pdf','http://127.0.0.1/a','./archive-files/../secret']) {
 assert.equal(normalizeArchiveRow({...base,url},false).url,'');
}
assert.equal(new URL(base.url,'https://example.github.io/repository/').pathname,'/repository/archive-files/guide.pdf');
console.log('UI path and restriction checks passed');
'''
import subprocess
subprocess.run(['node', '-e', policy], check=True)
subprocess.run(['node', '--check', str(check)], check=True)
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    (root / 'archive-files').mkdir()
    (root / 'archive-files/guide.pdf').write_bytes(b'%PDF-test')
    base = dict(public_approved=True, original='guide.pdf', url='./archive-files/guide.pdf')
    assert pack.public_row(base, root)[1].is_file()
    for overrides in [dict(original='[대외비]guide.pdf'), dict(size_bytes=pack.LIMIT+1), dict(access='PC_ONLY')]:
        row, file = pack.public_row(dict(base, **overrides), root)
        assert file is None and row['url'] == '' and row['access'] == 'PC_ONLY'
    for overrides in [dict(public_approved=False), dict(url='./local-files/secret'), dict(url='./archive-files/../secret')]:
        try:
            pack.public_row(dict(base, **overrides), root)
        except ValueError:
            pass
        else:
            raise AssertionError('Unsafe public row accepted')
    (root / 'data').mkdir()
    (root / 'index.html').write_text(html, encoding='utf-8')
    (root / 'data/radar.json').write_text('{}', encoding='utf-8')
    (root / 'data/archive.local.json').write_text('PRIVATE PC PATH', encoding='utf-8')
    (root / 'data/archive.json').write_text(json.dumps({'rows':[base,dict(base,original='[대외비]guide.pdf')]}), encoding='utf-8')
    pack.build(root)
    assert not (root / 'public/data/archive.local.json').exists()
    assert (root / 'public/archive-files/guide.pdf').is_file()
    assert len(list((root / 'public/archive-files').iterdir())) == 1
    # A repository subdirectory matches GitHub Pages relative URL resolution.
    from functools import partial
    from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
    from threading import Thread
    from urllib.request import urlopen
    class QuietHandler(SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass
    server = ThreadingHTTPServer(('127.0.0.1', 0), partial(QuietHandler, directory=str(root)))
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        prefix = f'http://127.0.0.1:{server.server_port}/public/'
        with urlopen(prefix + 'index.html') as response:
            assert response.status == 200
        with urlopen(prefix + 'data/archive.json') as response:
            registry = json.load(response)
        with urlopen(prefix + registry['rows'][0]['url'][2:]) as response:
            assert response.read() == b'%PDF-test'
        assert registry['rows'][1]['url'] == ''
    finally:
        server.shutdown()
        server.server_close()
print('Pages packaging and exclusion checks passed')

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    (root / 'data').mkdir()
    (root / 'data/archive.json').write_text('{"rows": []}', encoding='utf-8')
    (root / 'portal-shell.html').write_text(html, encoding='utf-8')
    new_snapshot = {'records': [{'key': str(i)} for i in range(101)]}
    incoming = '<script id="radar-data" type="application/json">' + json.dumps(new_snapshot) + '</script>'
    (root / 'index.html').write_text(incoming, encoding='utf-8')
    pack.build(root)
    assert (root / 'public/index.html').read_text(encoding='utf-8') == html
    assert json.loads((root / 'public/data/radar.json').read_text(encoding='utf-8')) == new_snapshot
    assert (root / 'public/radar-classic.html').read_text(encoding='utf-8') == incoming
print('Collector refresh preserved editorial shell and updated only public snapshot')
