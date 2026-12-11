"""Observe the packaged splash/main-window handoff using Windows window handles."""
from pathlib import Path
import ctypes
from ctypes import wintypes as w
import json
import subprocess
import time
import sys

from project_paths import ROOT,SRC,DEV,ENV,BUILD,SECURITY
exe=Path(sys.argv[1]).resolve()
slow='--slow' in sys.argv[2:]
user=ctypes.WinDLL('user32',use_last_error=True)
CALLBACK=ctypes.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
user.EnumWindows.argtypes=[CALLBACK,w.LPARAM]
user.GetWindowThreadProcessId.argtypes=[w.HWND,ctypes.POINTER(w.DWORD)]
user.IsWindowVisible.argtypes=[w.HWND]
user.GetWindowRect.argtypes=[w.HWND,ctypes.POINTER(w.RECT)]
process=subprocess.Popen([str(exe),'--smoke-test-slow' if slow else '--smoke-test'],creationflags=subprocess.CREATE_NO_WINDOW)
started=time.perf_counter();splash=None;main=None;overlap=False;handoff=False
destination=ROOT/'dev/security/ui-preview-4.4.0';destination.mkdir(parents=True,exist_ok=True)
try:
    while process.poll() is None and time.perf_counter()-started<20:
        windows=[]
        @CALLBACK
        def visit(handle,param):
            pid=w.DWORD();user.GetWindowThreadProcessId(handle,ctypes.byref(pid))
            if pid.value==process.pid and user.IsWindowVisible(handle):
                rect=w.RECT();user.GetWindowRect(handle,ctypes.byref(rect))
                windows.append((rect.left,rect.top,rect.right,rect.bottom))
            return True
        user.EnumWindows(visit,0)
        small=[r for r in windows if r[2]-r[0]==430 and r[3]-r[1]==210]
        large=[r for r in windows if r[2]-r[0]>=1000 and r[3]-r[1]>=650]
        now=round(time.perf_counter()-started,3)
        if small and splash is None:
            splash=now
            from PIL import ImageGrab
            ImageGrab.grab(bbox=small[0]).save(destination/'startup.png')
        if large and main is None:main=now
        if large and not small:handoff=True
        if large and small:overlap=True
        time.sleep(.01)
    if process.poll() is None:raise RuntimeError('Startup observation timed out')
    assert process.returncode==0,process.returncode
    if slow:assert splash is not None,'Delayed splash was not observed on slow launch'
    else:assert splash is None,'Fast launch flashed a splash window'
    assert main is not None and handoff,'Main window did not replace splash'
    result={'splash_observed_seconds':splash,'main_observed_seconds':main,'splash_closed_on_handoff':handoff,
            'exit_code':process.returncode,'note':'Single local portable-directory smoke run; excludes UAC consent time'}
    result['test_mode']='slow' if slow else 'fast'
    result['splash_appeared_only_after_delay']=splash is None or splash>=.85
    assert result['splash_appeared_only_after_delay']
    (ROOT/('dev/security/startup-validation-4.4.0-'+result['test_mode']+'.json')).write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result))
finally:
    if process.poll() is None:process.terminate();process.wait(timeout=5)
