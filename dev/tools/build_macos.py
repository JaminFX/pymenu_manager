"""Build an actual macOS .app / DMG; universal2 is checked, never inferred."""
from project_paths import ROOT,SRC,DEV,SECURITY
from pathlib import Path
import argparse
import hashlib
import json
import os
import plistlib
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from portable_icons import ico_png


def run(args,**kwargs):
    subprocess.run([str(a) for a in args],check=True,cwd=ROOT,**kwargs)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--arch',choices=['universal2','arm64','x86_64'],default='universal2')
    parser.add_argument('--codesign-identity');parser.add_argument('--notary-profile');args=parser.parse_args()
    if sys.platform!='darwin':raise SystemExit('Mac .app / DMG 必须在 macOS 构建；Windows 无法交叉打包。')
    if args.notary_profile and not args.codesign_identity:raise SystemExit('Notarization requires a Developer ID signing identity')
    if args.arch=='universal2':
        arches=subprocess.check_output(['/usr/bin/lipo','-archs',str(Path(sys.executable).resolve())],text=True).split()
        if not {'arm64','x86_64'}<=set(arches):raise SystemExit('请选择 python.org universal2 Python；当前解释器不是双架构。')
    version=re.search(r'VERSION = "v([0-9.]+)"',(SRC/'pymenu_manager.py').read_text(encoding='utf-8')).group(1)
    environment=DEV/'environments/mac-build'
    run([sys.executable,'-m','venv',environment]);python=environment/'bin/python3'
    run([python,'-m','pip','install','--index-url','https://pypi.org/simple','--only-binary=:all:','--require-hashes','-r',DEV/'requirements-macos.lock'])
    run([python,DEV/'tools/build_mac_drop_source.py'])
    run([python,DEV/'run_tests.py'])
    run([python,DEV/'tools/verify_release_assets.py'])
    run([python,DEV/'tools/verify_mac_native.py'])
    stage_root=DEV/'build/macos';stage_root.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix='build-',dir=stage_root))
    # ICNS with a native PNG layer; avoids a third-party image runtime dependency.
    icon=ico_png((SRC/'logo.ico').read_bytes(),256)
    dimension=struct.unpack_from('>I',icon,16)[0]
    icon_type={128:b'ic07',256:b'ic08',512:b'ic09'}[dimension]
    iconfile=stage/'PyMenuManager.icns'
    iconfile.write_bytes(struct.pack('>4sI',b'icns',len(icon)+16)+struct.pack('>4sI',icon_type,len(icon)+8)+icon)
    command=[python,DEV/'tools/freeze_macos.py','--noconfirm','--clean','--windowed','--onedir','--noupx','--log-level','DEBUG',
             '--name','PyMenu Manager','--osx-bundle-identifier','com.jaminfx.pymenu-manager',
             '--target-architecture',args.arch,'--icon',iconfile,'--add-data',str(SRC/'assets')+':assets',
             '--distpath',stage/'app','--workpath',stage/'work','--specpath',stage/'spec']
    if args.codesign_identity:command+=['--codesign-identity',args.codesign_identity]
    run(command+[SRC/'launch.py'])
    bundle=stage/'app/PyMenu Manager.app';infofile=bundle/'Contents/Info.plist'
    run([python,DEV/'tools/verify_release_assets.py','--assets',bundle/'Contents/Resources/assets'])
    for name in ['LUCIDE-LICENSE.txt','PYTHON-LICENSE.txt','TKINTERDND2-LICENSE.txt','TKDND-LICENSE.txt']:
        shutil.copy2(SRC/'assets'/name,bundle/'Contents/Resources'/name)
    info=plistlib.loads(infofile.read_bytes())
    info.update(CFBundleShortVersionString=version,CFBundleVersion=version,LSMinimumSystemVersion='11.0',
                NSHighResolutionCapable=True,CFBundleDocumentTypes=[{'CFBundleTypeName':'Python scripts',
                    'CFBundleTypeRole':'Viewer','LSHandlerRank':'Alternate','CFBundleTypeExtensions':['py','pyw']}])
    infofile.write_bytes(plistlib.dumps(info))
    executable=bundle/'Contents/MacOS/PyMenu Manager'
    arches=subprocess.check_output(['/usr/bin/lipo','-archs',executable],text=True).split()
    required={'arm64','x86_64'} if args.arch=='universal2' else {args.arch}
    if not required<=set(arches):raise RuntimeError('Built executable does not match requested architectures')
    signing=['/usr/bin/codesign','--force','--sign',args.codesign_identity or '-']
    if args.codesign_identity:signing+=['--options','runtime','--timestamp']
    run(signing+[bundle]);run(['/usr/bin/codesign','--verify','--deep','--strict',bundle])
    run([executable,'--smoke-test'],timeout=45)
    image_root=stage/'image';image_root.mkdir();shutil.copytree(bundle,image_root/bundle.name,symlinks=True)
    (image_root/'Applications').symlink_to('/Applications',target_is_directory=True)
    shutil.copy2(ROOT/'docs/Mac使用说明.txt',image_root/'使用说明.txt')
    audit=ROOT/f'docs/安全审核报告-v{version}.txt'
    if audit.exists():shutil.copy2(audit,image_root/'安全审核报告.txt')
    shutil.copytree(ROOT/'docs/兼容脚本',image_root/'兼容脚本')
    filename=f'PyMenuManager-v{version}-{args.arch}.dmg';candidate=stage/filename
    run(['/usr/bin/hdiutil','create','-volname','PyMenu Manager','-srcfolder',image_root,'-format','UDZO',candidate])
    if args.notary_profile:
        run(['/usr/bin/xcrun','notarytool','submit',candidate,'--keychain-profile',args.notary_profile,'--wait'])
        run(['/usr/bin/xcrun','stapler','staple',candidate])
    output=ROOT/'release/macOS';output.mkdir(parents=True,exist_ok=True);target=output/filename
    if target.exists():raise RuntimeError('同名安装包已存在，请先归档旧包后再发布：'+str(target))
    shutil.copy2(candidate,target)
    (output/'SHA256SUMS.txt').write_text(hashlib.sha256(target.read_bytes()).hexdigest()+'  '+filename+'\n',encoding='utf-8')
    report={'version':version,'architectures':arches,'developer_id_signed':bool(args.codesign_identity),
            'notarized':bool(args.notary_profile),'native_tests':True,'path':str(target),
            'app_icon_source':'src/logo.ico','app_icon_sha256':hashlib.sha256((SRC/'logo.ico').read_bytes()).hexdigest()}
    (SECURITY/f'mac-build-{version}.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report))


if __name__=='__main__':main()
