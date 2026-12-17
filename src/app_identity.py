"""Use the shipped application logo for Tk windows as well as executables."""
from pathlib import Path
import tkinter as tk
from platform_bridge import IS_WINDOWS

ASSETS=Path(__file__).resolve().parent/'assets'
LOGO_SIZES=(16,20,24,28,32,40,48,56,64,128,256)


def application_logo_label(parent,**options):
    root=parent._root()
    desired=32*parent.winfo_fpixels('1i')/96 if IS_WINDOWS else 32
    size=min((24,28,32,40,48,56,64),key=lambda value:abs(value-desired))
    cache=getattr(root,'_app_logo_cache',{})
    if size not in cache:cache[size]=tk.PhotoImage(master=root,file=str(ASSETS/f'app-{size}.png'))
    root._app_logo_cache=cache;photo=cache[size]
    label=tk.Label(parent,image=photo,bd=0,**options)
    label._app_logo_photo=photo
    return label


def install_app_icons(root):
    if getattr(root,'_app_icons_installed',False):return
    # Aqua uses only the first photo for the application/Dock icon.
    root._app_icon_photos=[tk.PhotoImage(master=root,file=str(ASSETS/f'app-{size}.png')) for size in (256,128,32,16)]
    root.iconphoto(True,*root._app_icon_photos)
    if IS_WINDOWS:root.iconbitmap(default=str(ASSETS/'app.ico'))
    def apply(window):
        if getattr(window,'_app_icon_applied',False):return
        window.iconphoto(False,*root._app_icon_photos)
        if IS_WINDOWS:window.iconbitmap(str(ASSETS/'app.ico'))
        window._app_icon_applied=True
    apply(root)
    def mapped(event):
        window=event.widget
        if isinstance(window,tk.Toplevel) and not window.overrideredirect():apply(window)
    root.bind_class('Toplevel','<Map>',mapped,add='+')
    root._app_icons_installed=True
