"""Early packaged splash connection and a lightweight source-run fallback."""
import os
import sys

_native=None
if getattr(sys,'frozen',False) and os.environ.get('_PYI_SPLASH_IPC'):
    try:
        import pyi_splash
        if pyi_splash.is_alive():_native=pyi_splash
    except (ImportError,RuntimeError,ConnectionError,OSError):
        pass


def close_native():
    global _native
    native,_native=_native,None
    if native is not None:
        try:native.close()
        except (RuntimeError,ConnectionError,OSError):pass


class StartupFeedback:
    def __init__(self,parent):
        self.window=None
        self.parent=parent
        self.timer=None
        # A frozen child may inherit a suppressed native splash during UAC.
        # Never create a second loading window in that process.
        if _native is not None or getattr(sys,'frozen',False):return
        self.timer=parent.after(900,self._show)

    def _show(self):
        self.timer=None
        parent=self.parent
        import tkinter as tk
        from pathlib import Path
        self.window=tk.Toplevel(parent)
        self.window.withdraw()
        self.window.overrideredirect(True)
        self.window.configure(bg='#151520')
        image=Path(__file__).resolve().parent/'assets'/'startup.png'
        self.photo=tk.PhotoImage(master=self.window,file=str(image))
        tk.Label(self.window,image=self.photo,bg='#151520',bd=0).pack()
        width,height=self.photo.width(),self.photo.height()
        x=max(0,(parent.winfo_screenwidth()-width)//2)
        y=max(0,(parent.winfo_screenheight()-height)//2)
        self.window.geometry(f'{width}x{height}+{x}+{y}')
        self.window.deiconify()
        self.window.update_idletasks()

    def close(self):
        close_native()
        if self.timer is not None:
            self.parent.after_cancel(self.timer)
            self.timer=None
        if self.window is not None:
            try:self.window.destroy()
            except Exception:pass
            self.window=None
