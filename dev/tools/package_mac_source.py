"""Package only public source, never local environments or personal script data."""
from project_paths import ROOT, SRC, DEV
import hashlib
import json
import stat
import re
from pathlib import Path
import zipfile


def main():
    version = re.search(r'VERSION = "v([0-9.]+)"',(SRC/'pymenu_manager.py').read_text(encoding='utf-8')).group(1)
    output = ROOT / 'release/macOS'
    output.mkdir(parents=True, exist_ok=True)
    archive = output / f'PyMenuManager-v{version}-Mac-source.zip'
    files = [ROOT/'.gitignore', ROOT/'.gitattributes', ROOT/'README.md', ROOT/'.github/workflows/macos.yml']
    for directory in [SRC, DEV/'tools', DEV/'tests', DEV/'installer']:
        files.extend(p for p in directory.rglob('*') if p.is_file()
                     and '__pycache__' not in p.parts and p.suffix != '.pyc')
    files.extend(p for p in DEV.iterdir() if p.is_file())
    files.extend([ROOT/'docs/Mac使用说明.txt', ROOT/f'docs/Mac实现与验证状态-v{version}.txt',
                  ROOT/f'docs/更新记录/更新说明-v{version}.txt'])
    files.extend((ROOT/'docs/兼容脚本').glob('*.py'))
    report=ROOT/f'docs/安全审核报告-v{version}.txt'
    if report.exists():files.append(report)
    prefix = f'PyMenuManager-v{version}-Mac-source/'
    manifest = []
    with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_DEFLATED) as bundle:
        for path in sorted(set(files)):
            relative = path.relative_to(ROOT).as_posix()
            data = path.read_bytes()
            if path.suffix == '.command':
                data = data.replace(b'\r\n', b'\n')
            info = zipfile.ZipInfo(prefix + relative)
            info.create_system = 3
            mode = 0o755 if path.suffix == '.command' else 0o644
            info.external_attr = (stat.S_IFREG | mode) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            bundle.writestr(info, data)
            manifest.append({'path': relative, 'sha256': hashlib.sha256(data).hexdigest()})
        bundle.writestr(prefix+'开始这里.txt',
            '这是 Mac 开发预览源码，不是 .app 或 DMG。\n'
            'Mac 安装 python.org Python 3.14（含 Tk）后，双击 dev/启动Mac.command。\n'
            '详细说明：docs/Mac使用说明.txt；真实 Mac 验证仍待完成。\n'
            '构建安装包：bash dev/build_macos.command\n')
        bundle.writestr(prefix+'SOURCE-MANIFEST.json', json.dumps(manifest, ensure_ascii=False, indent=2))
    with zipfile.ZipFile(archive) as bundle:
        assert bundle.testzip() is None
        assert all('/data/' not in n and '/environments/' not in n and '/dist/' not in n
                   for n in bundle.namelist())
        launcher = bundle.getinfo(prefix+'dev/启动Mac.command')
        assert (launcher.external_attr >> 16) & stat.S_IXUSR
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    (output/'SHA256SUMS-source.txt').write_text(f'{digest}  {archive.name}\n', encoding='utf-8')
    print(json.dumps({'path': str(archive), 'source_files': len(manifest), 'sha256': digest}, ensure_ascii=False))


if __name__ == '__main__':
    main()
