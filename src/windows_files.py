"""Windows-only recycle and Explorer drop support; no subprocess script execution."""
import ctypes
from ctypes import wintypes as w
from pathlib import Path
import uuid


def _guid(value):
    return (ctypes.c_ubyte*16).from_buffer_copy(uuid.UUID(value).bytes_le)


def _method(pointer,index,result,*arguments):
    table=ctypes.cast(pointer,ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    return ctypes.WINFUNCTYPE(result,ctypes.c_void_p,*arguments)(table[index])


def _check(hr):
    if hr<0:raise OSError(f'Windows Shell 操作失败（HRESULT 0x{hr&0xffffffff:08X}）')


def recycle_folder(path):
    path=Path(path).absolute()
    if not path.is_dir() or path.drive.startswith('\\'):raise ValueError('回收站操作需要本地文件夹')
    ole=ctypes.WinDLL('ole32');shell=ctypes.WinDLL('shell32')
    ole.CoInitializeEx.argtypes=[ctypes.c_void_p,w.DWORD];ole.CoInitializeEx.restype=ctypes.c_long
    ole.CoCreateInstance.argtypes=[ctypes.c_void_p,ctypes.c_void_p,w.DWORD,ctypes.c_void_p,ctypes.POINTER(ctypes.c_void_p)];ole.CoCreateInstance.restype=ctypes.c_long
    shell.SHCreateItemFromParsingName.argtypes=[w.LPCWSTR,ctypes.c_void_p,ctypes.c_void_p,ctypes.POINTER(ctypes.c_void_p)];shell.SHCreateItemFromParsingName.restype=ctypes.c_long
    hr=ole.CoInitializeEx(None,2);_check(hr)
    operation=ctypes.c_void_p();item=ctypes.c_void_p()
    try:
        _check(ole.CoCreateInstance(_guid('3AD05575-8857-4850-9277-11B85BDB8E09'),None,1,_guid('947AAB5F-0A5C-4C13-B4D6-4BF7836FC9F8'),ctypes.byref(operation)))
        _check(shell.SHCreateItemFromParsingName(str(path),None,_guid('43826D1E-E718-42EE-BC55-A1E261C37BFE'),ctypes.byref(item)))
        # Explicit RECYCLEONDELETE; errors abort. There is no permanent-delete fallback.
        flags=0x00080000|0x00100000|0x0400|0x0010|0x0004|0x20000000
        _check(_method(operation,5,ctypes.c_long,w.DWORD)(operation,flags))
        _check(_method(operation,18,ctypes.c_long,ctypes.c_void_p,ctypes.c_void_p)(operation,item,None))
        _check(_method(operation,21,ctypes.c_long)(operation))
        aborted=w.BOOL()
        _check(_method(operation,22,ctypes.c_long,ctypes.POINTER(w.BOOL))(operation,ctypes.byref(aborted)))
        if aborted.value or path.exists():raise OSError('回收操作已取消或未完成')
    finally:
        if item:_method(item,2,w.ULONG)(item)
        if operation:_method(operation,2,w.ULONG)(operation)
        ole.CoUninitialize()


class FileDrop:
    def __init__(self,window,on_drop,on_error):
        self.window=window;self.on_drop=on_drop;self.on_error=on_error
        self.user=ctypes.WinDLL('user32',use_last_error=True);self.shell=ctypes.WinDLL('shell32')
        self.user.GetAncestor.argtypes=[w.HWND,w.UINT];self.user.GetAncestor.restype=w.HWND
        self.handle=self.user.GetAncestor(window.winfo_id(),2) or window.winfo_id()
        self.proc_type=ctypes.WINFUNCTYPE(ctypes.c_ssize_t,w.HWND,w.UINT,w.WPARAM,w.LPARAM)
        self.callback=self.proc_type(self._message)
        self.setter=self.user.SetWindowLongPtrW
        self.setter.argtypes=[w.HWND,ctypes.c_int,ctypes.c_void_p];self.setter.restype=ctypes.c_void_p
        self.user.CallWindowProcW.argtypes=[ctypes.c_void_p,w.HWND,w.UINT,w.WPARAM,w.LPARAM];self.user.CallWindowProcW.restype=ctypes.c_ssize_t
        self.shell.DragQueryFileW.argtypes=[w.HANDLE,w.UINT,w.LPWSTR,w.UINT];self.shell.DragQueryFileW.restype=w.UINT
        self.shell.DragFinish.argtypes=[w.HANDLE];self.shell.DragAcceptFiles.argtypes=[w.HWND,w.BOOL]
        self.user.ChangeWindowMessageFilterEx.argtypes=[w.HWND,w.UINT,w.DWORD,ctypes.c_void_p]
        self.previous=self.setter(self.handle,-4,ctypes.cast(self.callback,ctypes.c_void_p))
        if not self.previous:raise ctypes.WinError(ctypes.get_last_error())
        self.shell.DragAcceptFiles(self.handle,True)
        for message in (0x0233,0x0049,0x004A):self.user.ChangeWindowMessageFilterEx(self.handle,message,1,None)
        window.bind('<Destroy>',self._destroy,add='+')

    def _message(self,handle,message,wp,lp):
        if message==0x0233:
            try:
                count=self.shell.DragQueryFileW(wp,0xffffffff,None,0)
                if count>100:raise ValueError('一次最多拖入 100 个脚本，请分批处理')
                paths=[]
                for i in range(count):
                    length=self.shell.DragQueryFileW(wp,i,None,0)
                    if length>32767:raise ValueError('拖入路径过长')
                    buffer=ctypes.create_unicode_buffer(length+1)
                    self.shell.DragQueryFileW(wp,i,buffer,length+1);paths.append(buffer.value)
                self.window.after(0,lambda p=paths:self.on_drop(p))
            except Exception as error:
                self.window.after(0,lambda text=str(error):self.on_error(text))
            finally:self.shell.DragFinish(wp)
            return 0
        return self.user.CallWindowProcW(self.previous,handle,message,wp,lp)

    def _destroy(self,event):
        if event.widget==self.window and self.previous:
            self.shell.DragAcceptFiles(self.handle,False)
            self.setter(self.handle,-4,self.previous);self.previous=None
