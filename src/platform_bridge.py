"""Desktop operations selected at runtime; no Win32 import on macOS."""
from pathlib import Path
import os
import re
import shutil
import subprocess
import sys

IS_MAC=sys.platform=='darwin'
IS_WINDOWS=sys.platform=='win32'
UI_FONT='PingFang SC' if IS_MAC else 'Microsoft YaHei UI'
EMOJI_FONT='Apple Color Emoji' if IS_MAC else 'Segoe UI Emoji'


def data_directory():
    if IS_MAC:return Path.home()/'Library/Application Support/PyMenu Manager'
    return Path(sys.executable).resolve().parent if getattr(sys,'frozen',False) else Path(__file__).resolve().parents[1]/'data'


def valid_python(path):
    p=Path(path)
    return (p.is_absolute() and p.is_file() and
            re.fullmatch(r'python(?:w|[0-9.]*)?(?:\.exe)?',p.name,re.I) is not None and
            (not IS_MAC or (os.access(p,os.X_OK) and str(p)!='/usr/bin/python3')))


def find_mac_python():
    if not getattr(sys,'frozen',False) and valid_python(sys.executable):return sys.executable
    candidates=['/Library/Frameworks/Python.framework/Versions/Current/bin/python3',
                '/opt/homebrew/bin/python3','/usr/local/bin/python3',shutil.which('python3')]
    return next((str(Path(p).resolve()) for p in candidates if p and valid_python(p)),'')


def refresh_services():
    if IS_MAC:
        import ctypes
        appkit=ctypes.CDLL('/System/Library/Frameworks/AppKit.framework/AppKit')
        appkit.NSUpdateDynamicServices.argtypes=[];appkit.NSUpdateDynamicServices.restype=None
        appkit.NSUpdateDynamicServices()


def open_folder(path,reveal=False):
    if IS_MAC:
        subprocess.Popen(['/usr/bin/open',*(['-R'] if reveal else []),str(Path(path).absolute())])
    else:
        from security_core import system_exe
        subprocess.Popen([system_exe('explorer.exe'),*(['/select,'] if reveal else []),str(Path(path).absolute())])


def recycle_folder(path):
    if not IS_MAC:
        from windows_files import recycle_folder as native
        return native(path)
    from security_core import plain_path
    path=plain_path(path)
    if not path.is_dir():raise ValueError('回收站操作需要现存文件夹')
    script='on run argv\n tell application "Finder" to delete (POSIX file (item 1 of argv))\nend run'
    result=subprocess.run(['/usr/bin/osascript','-e',script,str(path)],capture_output=True,text=True,timeout=120)
    if result.returncode or path.exists():raise OSError('移到废纸篓失败或已取消：'+result.stderr.strip())


class FileDrop:
    def __new__(cls,window,on_drop,on_error):
        if not IS_MAC:
            from windows_files import FileDrop as native
            return native(window,on_drop,on_error)
        return super().__new__(cls)

    def __init__(self,window,on_drop,on_error):
        # Native Aqua OpenDocument events: drop files on app/Dock icon.
        command='::tk::mac::OpenDocument'
        window.tk.call('namespace','eval','::tk::mac','')
        def received(*paths):
            if len(paths)>100:window.after(0,lambda:on_error('一次最多拖入 100 个脚本'));return
            window.after(0,lambda:on_drop(list(paths)))
        window.tk.createcommand(command,received)
        if window._tclCommands is None:window._tclCommands=[]
        window._tclCommands.append(command)
