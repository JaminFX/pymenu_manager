"""Check all application Toplevel classes inherit the shipped window logo."""
from project_paths import ROOT,SECURITY,VERSION
from pathlib import Path
import json
import tempfile
from unittest.mock import patch
import tkinter as tk
import pymenu_manager as app


def native_icon_matches(window):
    import ctypes,struct
    from ctypes import wintypes as w
    user=ctypes.WinDLL('user32');gdi=ctypes.WinDLL('gdi32')
    user.GetAncestor.argtypes=[w.HWND,w.UINT];user.GetAncestor.restype=w.HWND
    user.SendMessageW.argtypes=[w.HWND,w.UINT,w.WPARAM,w.LPARAM];user.SendMessageW.restype=w.LPARAM
    user.LoadImageW.argtypes=[w.HINSTANCE,w.LPCWSTR,w.UINT,ctypes.c_int,ctypes.c_int,w.UINT];user.LoadImageW.restype=w.HANDLE
    user.DrawIconEx.argtypes=[w.HDC,ctypes.c_int,ctypes.c_int,w.HANDLE,ctypes.c_int,ctypes.c_int,w.UINT,w.HBRUSH,w.UINT]
    user.DestroyIcon.argtypes=[w.HANDLE]
    gdi.CreateCompatibleDC.argtypes=[w.HDC];gdi.CreateCompatibleDC.restype=w.HDC
    gdi.CreateDIBSection.argtypes=[w.HDC,ctypes.c_void_p,w.UINT,ctypes.POINTER(ctypes.c_void_p),w.HANDLE,w.DWORD];gdi.CreateDIBSection.restype=w.HBITMAP
    gdi.SelectObject.argtypes=[w.HDC,w.HGDIOBJ];gdi.SelectObject.restype=w.HGDIOBJ
    gdi.DeleteObject.argtypes=[w.HGDIOBJ];gdi.DeleteDC.argtypes=[w.HDC]
    hwnd=user.GetAncestor(window.winfo_id(),2)
    def pixels(icon):
        dc=gdi.CreateCompatibleDC(None);bits=ctypes.c_void_p()
        header=ctypes.create_string_buffer(struct.pack('<IiiHHIIiiII',40,32,-32,1,32,0,4096,0,0,0,0))
        bitmap=gdi.CreateDIBSection(dc,header,0,ctypes.byref(bits),None,0)
        previous=gdi.SelectObject(dc,bitmap)
        try:
            ctypes.memset(bits,0,4096)
            assert user.DrawIconEx(dc,0,0,icon,32,32,0,None,3)
            return ctypes.string_at(bits,4096)
        finally:
            gdi.SelectObject(dc,previous);gdi.DeleteObject(bitmap);gdi.DeleteDC(dc)
    for kind,size in ((0,16),(1,32)):
        actual=user.SendMessageW(hwnd,0x7f,kind,0)
        expected=user.LoadImageW(None,str(app.ASSETS/'app.ico'),1,size,size,0x10)
        assert actual and expected,'Native window has no application icon'
        try:
            if pixels(actual)!=pixels(expected):return False
        finally:user.DestroyIcon(expected)
    return True


def main():
    with tempfile.TemporaryDirectory(dir=Path(tempfile.gettempdir()).resolve()) as temporary:
        base=Path(temporary)
        overrides=dict(CONFIG_FILE=base/'config.json',SETTINGS_FILE=base/'settings.json',
                       ICON_DIR=base/'icons',LIBRARY_DIR=base/'scripts',check_registry_exists=lambda item:False)
        with patch.multiple(app,**overrides):
            window=app.PyMenuManager();errors=[]
            window.report_callback_exception=lambda *args:errors.append(str(args))
            script=base/'fixture.py';script.write_text('# never executed\n',encoding='utf-8')
            entry=app.validate_entry({'path':str(script),'label':'Test','targets':['文件']})
            checks={}
            factories={
                'icon_picker':lambda:app.IconPickerDialog(window),
                'settings':lambda:app.SettingsDialog(window,window.settings,lambda:None),
                'about':lambda:app.show_about(window),
                'batch':lambda:app.BatchLoadDialog(window,[str(script)],['文件'],False,app.IconPickerDialog,lambda drafts:[]),
                'edit':lambda:app.EditEntryDialog(window,entry),
                'library_import':lambda:app.LibraryImportDialog(window,[entry]),
                'path_repair':lambda:app._BatchPathFixDialog(window,[entry]),
                'confirm_replace':lambda:app.ConfirmReplaceDialog(window,'Test',[],''),
            }
            try:
                window.update()
                assert window._app_icon_applied
                if app.IS_WINDOWS:assert native_icon_matches(window),'main_window'
                for name,factory in factories.items():
                    dialog=factory()
                    try:
                        dialog.update()
                        assert getattr(dialog,'_app_icon_applied',False),name
                        if app.IS_WINDOWS:assert native_icon_matches(dialog),name
                        checks[name]=True
                    finally:dialog.destroy()
                assert not errors,errors
            finally:window.destroy()
    report={'main_window':True,'dialog_logos':checks,'tk_errors':errors}
    (SECURITY/f'window-logos-{VERSION}.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report))


if __name__=='__main__':main()
