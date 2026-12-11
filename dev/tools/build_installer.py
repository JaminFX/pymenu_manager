"""Compile the clean runtime payload into the sole public installer artifact."""
from pathlib import Path
import argparse
import hashlib
import os
import shutil
import subprocess

from project_paths import ROOT,SRC,DEV,ENV,BUILD,SECURITY
VERSION='4.4.0'


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--compiler');args=parser.parse_args()
    candidates=[args.compiler,shutil.which('ISCC.exe')]
    for base in ('ProgramFiles(x86)','ProgramFiles'):
        candidates.append(str(Path(os.environ.get(base,'C:/Program Files'))/'Inno Setup 6/ISCC.exe'))
    compiler=next((Path(p) for p in candidates if p and Path(p).is_file()),None)
    if compiler is None:raise SystemExit('Install Inno Setup 6.5+ or pass --compiler <ISCC.exe>')
    payload=Path((ROOT/'dev/build/installer/payload-location.txt').read_text(encoding='utf-8')).resolve()
    if not payload.is_relative_to((ROOT/'dev/build/installer').resolve()):raise ValueError('Unexpected payload path')
    release=ROOT/'release';release.mkdir(exist_ok=True)
    assert (payload/'PyMenuManager.exe').is_file()
    assert not any(p.name in ('pymenu_config.json','pymenu_settings.json','pymenu_scripts','pymenu_icons') for p in payload.rglob('*'))
    subprocess.run([str(compiler),'/Qp',f'/DAppVersion={VERSION}',f'/DPayloadDir={payload}',f'/DReleaseDir={release}',str(ROOT/'dev/installer/pymenu_manager.iss')],check=True,cwd=ROOT)
    installer=release/f'PyMenuManager-Setup-v{VERSION}-x64.exe'
    assert installer.is_file()
    (release/'SHA256SUMS.txt').write_text(hashlib.sha256(installer.read_bytes()).hexdigest()+'  '+installer.name+'\n',encoding='ascii')
    print('Installer built: '+str(installer))


if __name__=='__main__':main()
