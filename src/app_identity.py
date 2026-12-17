"""Use the shipped application logo for Tk windows as well as executables."""
from pathlib import Path
import tkinter as tk
from platform_bridge import IS_WINDOWS

ASSETS=Path(__file__).resolve().parent/'assets'


def application_logo_label(parent,**options):
    photo=tk.PhotoImage(master=parent,file=str(ASSETS/'app.png')).subsample(8)
    label=tk.Label(parent,image=photo,bd=0,**options)
    label._app_logo_photo=photo
    return label


def install_app_icons(root):
    if getattr(root,'_app_icons_installed',False):return
    photo=tk.PhotoImage(master=root,file=str(ASSETS/'app.png'))
    # Aqua uses only the first photo for the application/Dock icon.
    root._app_icon_photos=[photo.subsample(max(1,photo.width()//size)) for size in (256,128,32,16)]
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
