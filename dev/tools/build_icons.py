"""Vendor Lucide SVG and alpha masks. Build-only: resvg-py==0.5.0, Pillow==13.0.0."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen
import base64
import hashlib
import io
import json
import zlib

import resvg_py
from PIL import Image

from project_paths import SRC
from icon_catalog import ICON_CHOICES
ROOT = SRC / 'assets'
REVISION = 'c1a02a04d4f3f7049d44567d62b8b06cff0b9103'
BASE = f'https://raw.githubusercontent.com/lucide-icons/lucide/{REVISION}'
NAMES = ('play', 'pause', 'ban', 'pencil', 'refresh-cw', 'wrench', 'file-code-2',
         'shield-check', 'zap', 'link', 'folder', 'folder-open', 'folder-input',
         'folder-output', 'download', 'upload', 'search', 'info', 'settings-2',
         'package', 'layout-grid', 'monitor', 'file-text', 'arrow-up', 'arrow-down',
         'plus', 'check', 'list-checks', 'square-dashed', 'trash-2', 'copy', 'x', 'image')
NAMES=tuple(dict.fromkeys((*NAMES,*(name for name,label in ICON_CHOICES))))


def download(name):
    source_name = {'file-code-2':'file-code-corner','trash-2':'trash','archive-restore':'archive-arrow-up',
                   'music':'file-music','music-2':'list-music','file-json':'file-braces',
                   'shield-alert':'shield-exclamation-point'}.get(name, name)
    with urlopen(f'{BASE}/icons/{source_name}.svg', timeout=40) as response:data=response.read(256*1024+1)
    if len(data)>256*1024:raise ValueError('SVG source too large: '+name)
    (ROOT / 'lucide' / (name+'.svg')).write_bytes(data)
    svg = data.decode().replace('currentColor', '#ffffff')
    rendered = resvg_py.svg_to_bytes(svg_string=svg, width=192, height=192)
    image = Image.open(io.BytesIO(rendered)).convert('RGBA')
    menu = Image.new('RGBA', image.size, '#7564ed')
    menu.putalpha(image.getchannel('A'))
    (ROOT / 'menu-icons').mkdir(exist_ok=True)
    menu.save(ROOT / 'menu-icons' / (name+'.ico'), format='ICO', sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128)])
    sizes = {}
    for size in (*range(12, 49), 64):
        alpha = image.getchannel('A').resize((size, size), Image.Resampling.LANCZOS).tobytes()
        sizes[str(size)] = base64.b64encode(zlib.compress(alpha, 9)).decode()
    return name, sizes, hashlib.sha256(data).hexdigest()


def main():
    (ROOT / 'lucide').mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(download, NAMES))
    (ROOT / 'icon-masks.json').write_text(json.dumps({n:s for n,s,h in results}, separators=(',', ':')), encoding='utf-8')
    (ROOT / 'LUCIDE-LICENSE.txt').write_bytes(urlopen(BASE+'/LICENSE', timeout=40).read())
    (ROOT / 'lucide-source.json').write_text(json.dumps({'repository':'https://github.com/lucide-icons/lucide',
        'revision':REVISION,'svg_sha256':{n:h for n,s,h in results}}, indent=2), encoding='utf-8')
    print(f'Vendored {len(results)} Lucide icons; no runtime downloads or SVG dependencies')


if __name__ == '__main__':
    main()
