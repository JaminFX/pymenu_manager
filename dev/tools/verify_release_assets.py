"""Fail a build if an application logo, catalog image or license is absent."""
from project_paths import ROOT,SRC,SECURITY,VERSION
from pathlib import Path
import argparse
import base64
import hashlib
import json
import zlib
import struct
from icon_catalog import ICON_CHOICES
from app_identity import LOGO_SIZES


def verify(assets):
    required=['app.ico','app.png','icon-masks.json','lucide-source.json',
              'LUCIDE-LICENSE.txt','PYTHON-LICENSE.txt','TKINTERDND2-LICENSE.txt','TKDND-LICENSE.txt']
    required += [f'app-{size}.png' for size in LOGO_SIZES]
    if (assets/'startup.png').exists():raise ValueError('Retired startup image remains in package')
    for name in required:
        if not (assets/name).is_file():raise ValueError('Missing packaged asset: '+name)
    for size in LOGO_SIZES:
        image=(assets/f'app-{size}.png').read_bytes()
        if image[:8]!=b'\x89PNG\r\n\x1a\n' or struct.unpack_from('>II',image,16)!=(size,size):
            raise ValueError('Invalid native-size logo asset: '+str(size))
    if (assets/'app.ico').read_bytes()!=(SRC/'logo.ico').read_bytes():raise ValueError('Application logo differs from canonical logo.ico')
    masks=json.loads((assets/'icon-masks.json').read_text(encoding='utf-8'))
    sources=json.loads((assets/'lucide-source.json').read_text(encoding='utf-8'))
    for name,label in ICON_CHOICES:
        for size in (16,24,28,32,48,64):
            if len(zlib.decompress(base64.b64decode(masks[name][str(size)])))!=size*size:
                raise ValueError('Invalid mask: '+name)
        for file in [assets/'lucide'/(name+'.svg'),assets/'menu-icons'/(name+'.ico')]:
            if not file.is_file():raise ValueError('Missing catalog asset: '+str(file))
        if hashlib.sha256((assets/'lucide'/(name+'.svg')).read_bytes()).hexdigest()!=sources['svg_sha256'][name]:
            raise ValueError('SVG source hash mismatch: '+name)
    return {'catalog_count':len(ICON_CHOICES),'mask_count':len(masks),'logo_sha256':hashlib.sha256((assets/'app.ico').read_bytes()).hexdigest(),
            'logo_and_licenses_present':True,'all_catalog_assets_present':True,'svg_hashes_verified':True}


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--assets',type=Path,default=SRC/'assets');args=parser.parse_args()
    result=verify(args.assets)
    (SECURITY/f'asset-verification-{VERSION}.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result))
