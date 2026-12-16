"""Package explicit build outputs, preserving personal data beside the app."""
from pathlib import Path
import argparse
import hashlib
import shutil
import tempfile
import uuid
import sys

from project_paths import ROOT,SRC,DEV,ENV,BUILD,SECURITY,VERSION
NAME='PyMenuManager-v'+VERSION


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--staging',default='dev/build/packages')
    staging=(ROOT/parser.parse_args().staging).resolve()
    if not staging.is_relative_to(ROOT):raise ValueError('Staging must be inside the project')
    runtime=staging/NAME
    assert (runtime/'_internal/assets/startup.png').is_file()
    dist=ROOT/'dist';dist.mkdir(exist_ok=True)
    package_dir=ROOT/'dev/build/installer';package_dir.mkdir(parents=True,exist_ok=True)
    payload=Path(tempfile.mkdtemp(prefix='payload-',dir=package_dir))
    # Do not merge new runtime libraries with stale files from an older build.
    previous=dist/'_internal'
    if previous.exists():
        if previous.is_symlink() or previous.is_junction():raise ValueError('Linked runtime directory')
        archived=BUILD/('previous-runtime-'+uuid.uuid4().hex)
        if not previous.resolve().is_relative_to(ROOT.resolve()) or not archived.resolve().is_relative_to(BUILD.resolve()):
            raise ValueError('Runtime archive must stay inside project')
        previous.rename(archived)
    shutil.copytree(runtime/'_internal',previous)
    shutil.copy2(runtime/(NAME+'.exe'),dist/'PyMenuManager.exe')
    members={'PyMenuManager.exe':runtime/(NAME+'.exe'),
             '使用说明.txt':ROOT/'docs/使用说明.txt',
             '更新说明.txt':ROOT/'docs/更新记录'/('更新说明-v'+VERSION+'.txt'),
             'LUCIDE-LICENSE.txt':ROOT/'src/assets/LUCIDE-LICENSE.txt',
             'PYTHON-LICENSE.txt':Path(sys.base_prefix)/'LICENSE.txt'}
    for p in sorted((runtime/'_internal').rglob('*')):
        if p.is_file():members[p.relative_to(runtime).as_posix()]=p
    checksums=''.join(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+n+'\n' for n,p in sorted(members.items()))
    (dist/'SHA256SUMS.txt').write_text(checksums,encoding='utf-8')
    members['SHA256SUMS.txt']=dist/'SHA256SUMS.txt'
    assert not any(name.endswith(('pymenu_config.json','pymenu_settings.json')) or 'pymenu_scripts/' in name for name in members)
    for name,p in members.items():
        destination=payload/name;destination.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(p,destination)
    (package_dir/'payload-location.txt').write_text(str(payload),encoding='utf-8')
    shutil.copy2(ROOT/'docs/使用说明.txt',dist/'使用说明.txt')
    print('Clean installer payload: '+str(payload))


if __name__=='__main__':main()
