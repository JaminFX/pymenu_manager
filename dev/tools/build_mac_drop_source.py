"""Rebuild both Mac TkDnD slices from pinned upstream source, never wheel binaries."""
from project_paths import ROOT,DEV,SECURITY,VERSION
from pathlib import Path
import hashlib
import io
import json
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import shlex

REV='6efca37a22b93b2336dc973f2b4a9ba1e3feceaf'
SHA='9e205f544d8f298c7faf2cd11be5e366e99e949134688c83b3887cc8a05b10ee'


def run(args):
    subprocess.run([str(a) for a in args],check=True,timeout=600)


def main():
    if sys.platform!='darwin':raise SystemExit('macOS only')
    import tkinterdnd2
    base=Path(sys.base_prefix).resolve()
    found={name:[str(p) for p in base.rglob(name)] for name in ['tcl.h','tk.h','tclConfig.sh','tkConfig.sh','libtclstub*.a','libtkstub*.a','libtcl*.dylib','libtk*.dylib','tclsh*','wish*']}
    print('Tcl/Tk development files:',json.dumps(found),flush=True)
    if not all(found[k] for k in ['tcl.h','tk.h','libtclstub*.a','libtkstub*.a']):
        raise RuntimeError('Python installation lacks Tcl/Tk development headers or stub libraries')
    work=DEV/'build/tkdnd-source';work.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix='build-',dir=work))
    with urllib.request.urlopen('https://codeload.github.com/petasis/tkdnd/tar.gz/'+REV,timeout=60) as response:data=response.read(32*1024*1024+1)
    if len(data)>32*1024*1024 or hashlib.sha256(data).hexdigest()!=SHA:raise ValueError('Upstream source digest mismatch')
    source=stage/'source';source.mkdir()
    with tarfile.open(fileobj=io.BytesIO(data),mode='r:gz') as archive:
        total=0
        for item in archive.getmembers():
            parts=Path(item.name).parts
            if len(parts)==1 and item.isdir():continue
            if not parts or parts[0]!='tkdnd-'+REV or '..' in parts or item.issym() or item.islnk():raise ValueError('Unsafe source archive')
            target=source.joinpath(*parts[1:])
            if item.isdir():target.mkdir(parents=True,exist_ok=True);continue
            total+=item.size
            if not item.isfile() or item.size>8*1024*1024 or total>64*1024*1024:raise ValueError('Oversized source archive')
            target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(archive.extractfile(item).read())
    cmake=['cmake','-S',source,'-B',stage/'build','-DCMAKE_POLICY_VERSION_MINIMUM=3.5',
           '-DCMAKE_BUILD_TYPE=Release','-DCMAKE_OSX_ARCHITECTURES=arm64;x86_64',
           '-DCMAKE_OSX_DEPLOYMENT_TARGET=11.0','-DCMAKE_INSTALL_PREFIX='+str(stage/'install'),
           '-DTCL_INCLUDE_PATH='+str(Path(found['tcl.h'][0]).parent),
           '-DTK_INCLUDE_PATH='+str(Path(found['tk.h'][0]).parent),
           '-DTCL_STUB_LIBRARY='+found['libtclstub*.a'][0],'-DTK_STUB_LIBRARY='+found['libtkstub*.a'][0]]
    # Python ships public headers and universal stubs, but not Tk private
    # headers. Supply matching 9.0.5 headers from pinned upstream source.
    headers=[]
    sdk_sources=[('tk','f786c008833e5594ecdb6c7c6645315acadc84e3','419f133d15d42907dc529e4e8c7aacb17e72c3e52adc5dcd408cc9b39d0fee82'),
                 ('tcl','a7588d4ee47426fd2720fd76f3da38f91114b75f','8e913aa02dae53b815192121e2022ab40af38799f78bdd46647f4b69c82fb35c')]
    for project,revision,digest in sdk_sources:
        with urllib.request.urlopen('https://codeload.github.com/tcltk/'+project+'/tar.gz/'+revision,timeout=60) as response:payload=response.read(16*1024*1024+1)
        if len(payload)>16*1024*1024 or hashlib.sha256(payload).hexdigest()!=digest:raise ValueError('Header source digest mismatch')
        header_root=stage/'headers'/project
        with tarfile.open(fileobj=io.BytesIO(payload),mode='r:gz') as archive:
            for item in archive.getmembers():
                parts=Path(item.name).parts
                if len(parts)<3 or parts[0]!=project+'-'+revision or '..' in parts:continue
                if parts[1] not in ('generic','macosx','unix','xlib') or not item.name.endswith('.h'):continue
                if not item.isfile() or item.size>2*1024*1024:raise ValueError('Unsafe header member')
                target=header_root.joinpath(*parts[1:]);target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(archive.extractfile(item).read())
        headers.extend(header_root/name for name in ('generic','macosx','unix','xlib') if (header_root/name).exists())
    cmake+=['-DCMAKE_C_FLAGS='+' '.join('-I'+shlex.quote(str(path)) for path in headers)]
    if found['libtcl*.dylib']:cmake+=['-DTCL_LIBRARY='+found['libtcl*.dylib'][0]]
    if found['libtk*.dylib']:cmake+=['-DTK_LIBRARY='+found['libtk*.dylib'][0]]
    if found['tclsh*']:cmake+=['-DTCL_TCLSH='+next((p for p in found['tclsh*'] if Path(p).is_file()),found['tclsh*'][0])]
    if found['wish*']:cmake+=['-DTK_WISH='+next((p for p in found['wish*'] if Path(p).is_file()),found['wish*'][0])]
    run(cmake);run(['cmake','--build',stage/'build','--parallel','3']);run(['cmake','--install',stage/'build'])
    libraries=list((stage/'install').rglob('*.dylib'))
    if len(libraries)!=1:raise RuntimeError('Unexpected native build outputs')
    library=libraries[0]
    arches=subprocess.check_output(['/usr/bin/lipo','-archs',library],text=True).split()
    if not {'arm64','x86_64'}<=set(arches):raise RuntimeError('TkDnD source build is not universal2')
    package=Path(tkinterdnd2.__file__).parent.resolve();environment=Path(sys.prefix).resolve()
    if not package.is_relative_to(environment):raise RuntimeError('Only isolated build environments may be modified')
    native=package/'tkdnd'
    if native.is_symlink():raise ValueError('Refusing a linked native directory')
    native.rename(stage/'unused-wheel-binaries')
    for name in ['osx-arm64-tcl9','osx-x64-tcl9']:
        shutil.copytree(library.parent,native/name)
    report={'source_repository':'https://github.com/petasis/tkdnd','source_commit':REV,'source_sha256':SHA,
            'architectures':arches,'binary_sha256':hashlib.sha256(library.read_bytes()).hexdigest(),
            'wheel_native_binaries_included':False,'license':'src/assets/TKDND-LICENSE.txt'}
    report['header_sources']=[{'project':p,'commit':r,'sha256':h} for p,r,h in sdk_sources]
    SECURITY.mkdir(parents=True,exist_ok=True)
    (SECURITY/f'mac-drop-source-build-{VERSION}.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report),flush=True)


if __name__=='__main__':main()
