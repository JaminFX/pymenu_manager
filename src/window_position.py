"""Place transient windows in the clicked monitor's work area, including negatives."""
import ctypes
import sys
from ctypes import wintypes as w


def clamp_popup(x,y,width,height,work):
    left,top,right,bottom=work
    return max(left,min(x,max(left,right-width))),max(top,min(y,max(top,bottom-height)))


def monitor_work_area(x,y):
    class MONITORINFO(ctypes.Structure):
        _fields_=[('cbSize',w.DWORD),('rcMonitor',w.RECT),('rcWork',w.RECT),('dwFlags',w.DWORD)]
    user=ctypes.WinDLL('user32',use_last_error=True)
    user.MonitorFromPoint.argtypes=[w.POINT,w.DWORD];user.MonitorFromPoint.restype=w.HANDLE
    user.GetMonitorInfoW.argtypes=[w.HANDLE,ctypes.POINTER(MONITORINFO)]
    handle=user.MonitorFromPoint(w.POINT(int(x),int(y)),2)
    info=MONITORINFO();info.cbSize=ctypes.sizeof(info)
    if not user.GetMonitorInfoW(handle,ctypes.byref(info)):raise ctypes.WinError(ctypes.get_last_error())
    rect=info.rcWork
    return rect.left,rect.top,rect.right,rect.bottom


def place_popup(widget,x,y):
    widget.update_idletasks()
    if sys.platform!='win32':
        width=max(widget.winfo_width(),widget.winfo_reqwidth());height=max(widget.winfo_height(),widget.winfo_reqheight())
        left,top=widget.winfo_vrootx(),widget.winfo_vrooty()
        work=(left,top,left+widget.winfo_vrootwidth(),top+widget.winfo_vrootheight())
        x,y=clamp_popup(int(x),int(y),width,height,work)
        widget.geometry(f'{x:+d}{y:+d}');widget.deiconify()
        return x,y
    try:work=monitor_work_area(x,y)
    except (OSError,AttributeError):work=(0,0,widget.winfo_screenwidth(),widget.winfo_screenheight())
    x,y=clamp_popup(int(x),int(y),widget.winfo_reqwidth(),widget.winfo_reqheight(),work)
    # SetWindowPos uses absolute virtual-desktop coordinates. Tk's negative
    # geometry offsets instead mean distance from a screen edge.
    widget.deiconify();widget.update_idletasks()
    user=ctypes.WinDLL('user32',use_last_error=True)
    user.GetAncestor.argtypes=[w.HWND,w.UINT];user.GetAncestor.restype=w.HWND
    user.SetWindowPos.argtypes=[w.HWND,w.HWND,ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_int,w.UINT]
    handle=user.GetAncestor(widget.winfo_id(),2) or widget.winfo_id()
    if not user.SetWindowPos(handle,None,x,y,0,0,0x0001|0x0004|0x0010):raise ctypes.WinError(ctypes.get_last_error())
    return x,y
