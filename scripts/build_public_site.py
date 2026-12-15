"""Build a Pages artifact from an explicit public registry, never the PC index."""
import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIMIT = 95 * 1024 * 1024
FIELDS = ('id', 'service', 'title', 'original', 'ext', 'category', 'kind',
          'edition', 'usage', 'date', 'status', 'basis', 'source')


def public_row(row, root):
    if row.get('public_approved') is not True:
        raise ValueError('Explicit public approval required')
    clean = {k: row[k] for k in FIELDS if k in row}
    restricted = row.get('access') == 'PC_ONLY' or '대외비' in str(row.get('original', '')) + str(row.get('title', ''))
    restricted |= int(row.get('size_bytes', 0)) > LIMIT
    if restricted:
        return dict(clean, url='', access='PC_ONLY'), None
    url = row.get('url', '')
    if not re.fullmatch(r'\./archive-files/[a-zA-Z0-9_-]+(?:\.[a-zA-Z0-9]+)?', url):
        raise ValueError('Expected ./archive-files/<safe filename>')
    path = root / url[2:]
    if path.is_symlink() or not path.resolve().is_relative_to((root / 'archive-files').resolve()):
        raise ValueError('Unsafe public file path')
    if not path.is_file():
        raise FileNotFoundError(url)
    if path.stat().st_size > LIMIT:
        return dict(clean, url='', access='PC_ONLY'), None
    return dict(clean, url=url, access='PUBLIC', size_bytes=path.stat().st_size), path


def build(root=ROOT):
    registry = json.loads((root / 'data/archive.json').read_text(encoding='utf-8'))
    validated = [public_row(r, root) for r in registry.get('rows', [])]
    out = root / 'public'
    # Only replace files in our dedicated output; no recursive deletion.
    if out.exists() and any(out.iterdir()):
        raise ValueError('Public output must be empty; use a fresh build directory')
    (out / 'data').mkdir(parents=True, exist_ok=True)
    (out / 'archive-files').mkdir(exist_ok=True)
    incoming = (root / 'index.html').read_text(encoding='utf-8')
    shell = root / 'portal-shell.html'
    shutil.copyfile(shell if shell.is_file() else root / 'index.html', out / 'index.html')
    snapshot = re.search(r'<script id="radar-data" type="application/json">(.*?)</script>', incoming, re.S)
    if snapshot:
        data = json.loads(snapshot[1])
        if not isinstance(data.get('records'), list) or len(data['records']) < 100:
            raise ValueError('Incoming collector snapshot incomplete')
        (out / 'data/radar.json').write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
        (out / 'radar-classic.html').write_text(incoming, encoding='utf-8')
    if not snapshot and (root / 'radar-classic.html').is_file():
        shutil.copyfile(root / 'radar-classic.html', out / 'radar-classic.html')
    if not snapshot:
        shutil.copyfile(root / 'data/radar.json', out / 'data/radar.json')
    data = dict(mode='public', services=registry.get('services', []), rows=[r for r, _ in validated])
    (out / 'data/archive.json').write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
    for row, path in validated:
        if path:
            shutil.copyfile(path, out / row['url'][2:])
    if (root / 'assets/pc-library.js').is_file():
        (out / 'assets').mkdir(exist_ok=True)
        shutil.copyfile(root / 'assets/pc-library.js', out / 'assets/pc-library.js')
    (out / '.nojekyll').touch()
    print(f'Public rows: {len(validated)}; private PC index excluded')


if __name__ == '__main__':
    build()
