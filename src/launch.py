"""Check elevation before importing Tk and the application modules."""
import ctypes
import os
import subprocess
import sys
from startup_feedback import close_native
from platform_bridge import IS_WINDOWS,data_directory


def main():
    smoke_test=sys.argv[1:] in (['--smoke-test'],['--smoke-test-slow'])
    if IS_WINDOWS and not smoke_test and not ctypes.windll.shell32.IsUserAnAdmin():
        frozen=getattr(sys,'frozen',False)
        args=[] if frozen else [os.path.abspath(__file__)]
        close_native()  # Never leave an unelevated splash behind the UAC prompt.
        directory=os.path.dirname(sys.executable) if frozen else os.path.dirname(os.path.abspath(__file__))
        result=ctypes.windll.shell32.ShellExecuteW(None,'runas',sys.executable,subprocess.list2cmdline(args),directory,1)
        if result<=32:raise OSError('管理员授权已取消或启动失败')
        return
    from pymenu_manager import main as run
    run()


if __name__=='__main__':
    try:
        main()
    except Exception:
        close_native()
        import traceback
        from pathlib import Path
        import tkinter as tk
        from tkinter import messagebox
        folder=data_directory();folder.mkdir(parents=True,exist_ok=True)
        log=folder/'pymenu_error.log'
        from security_core import atomic_write
        try:
            atomic_write(log,traceback.format_exc().encode('utf-8'))
            detail=f'程序出错，详情见：\n{log}'
        except (OSError,ValueError):detail='程序启动失败，错误日志无法安全写入。请检查软件目录和写入权限。'
        root=tk.Tk();root.withdraw()
        messagebox.showerror('启动失败',detail,parent=root)
        root.destroy()
        sys.exit(1)
    finally:
        close_native()
