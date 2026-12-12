"""Fill upstream's missing Intel/Tcl9 TkDnD folder from its official release."""
from pathlib import Path
import hashlib
import io
import json
import sys
import tarfile
import urllib.request

URL='https://github.com/petasis/tkdnd/releases/download/tkdnd-release-test-v2.9.5/tkdnd-2.9.5-macOS-tcl9.0-x86_64-x64-14.2.1.tgz'
SHA256='156491344752f9f91601fc873a0f5803f866f17decb86c62fb65af0a6bd8a0dc'
FILES={'tkdnd_macosx.tcl','libtcl9tkdnd2.9.5.dylib','tkdnd_utils.tcl','pkgIndex.tcl',
       'tkdnd_windows.tcl','tkdnd.tcl','tkdnd_unix.tcl','tkdnd_compat.tcl','tkdnd_generic.tcl'}


def main():
    if sys.platform!='darwin':raise SystemExit('macOS only')
    import tkinterdnd2
    destination=Path(tkinterdnd2.__file__).parent/'tkdnd/osx-x64-tcl9'
    with urllib.request.urlopen(URL,timeout=60) as response:data=response.read(2*1024*1024+1)
    if len(data)>2*1024*1024 or hashlib.sha256(data).hexdigest()!=SHA256:raise ValueError('TkDnD digest mismatch')
    contents={}
    with tarfile.open(fileobj=io.BytesIO(data),mode='r:gz') as archive:
        for member in archive.getmembers():
            if member.isdir() and member.name=='tkdnd2.9.5':continue
            path=Path(member.name)
            if not member.isfile() or len(path.parts)!=2 or path.parts[0]!='tkdnd2.9.5' or path.name not in FILES or member.size>1024*1024:
                raise ValueError('Unexpected TkDnD archive member')
            if path.name in contents:raise ValueError('Duplicate TkDnD archive member')
            contents[path.name]=archive.extractfile(member).read()
    if set(contents)!=FILES:raise ValueError('Incomplete TkDnD release archive')
    if destination.exists():
        if destination.is_symlink() or set(p.name for p in destination.iterdir())!=FILES or any(
                (destination/name).is_symlink() or (destination/name).read_bytes()!=body for name,body in contents.items()):
            raise RuntimeError('Refusing to overwrite a modified Tcl9 extension folder')
    else:
        destination.mkdir()
        for name,body in contents.items():(destination/name).write_bytes(body)
    print(json.dumps({'intel_tcl9_drop_component':'2.9.5','minimum_macos':'14.0','source':URL,'sha256':SHA256}))


if __name__=='__main__':main()
