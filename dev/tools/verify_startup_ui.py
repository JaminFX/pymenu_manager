"""Observe packaged startup windows and timing without changing personal data."""
from pathlib import Path
import argparse,ctypes,json,statistics,subprocess,time
from ctypes import wintypes as w
from project_paths import SECURITY

parser=argparse.ArgumentParser()
parser.add_argument('executable',type=Path)
parser.add_argument('--label',required=True)
parser.add_argument('--samples',type=int,default=3)
parser.add_argument('--require-no-splash',action='store_true')
args=parser.parse_args()
user=ctypes.WinDLL('user32',use_last_error=True)
CALLBACK=ctypes.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
user.EnumWindows.argtypes=[CALLBACK,w.LPARAM]
user.GetWindowThreadProcessId.argtypes=[w.HWND,ctypes.POINTER(w.DWORD)]
user.IsWindowVisible.argtypes=[w.HWND]
user.GetWindowRect.argtypes=[w.HWND,ctypes.POINTER(w.RECT)]
results=[]
for _ in range(args.samples):
    process=subprocess.Popen([str(args.executable.resolve()),'--smoke-test'],creationflags=subprocess.CREATE_NO_WINDOW)
    started=time.perf_counter();first=None;splash=False
    try:
        while process.poll() is None and time.perf_counter()-started<20:
            windows=[]
            @CALLBACK
            def visit(handle,param):
                pid=w.DWORD();user.GetWindowThreadProcessId(handle,ctypes.byref(pid))
                if pid.value==process.pid and user.IsWindowVisible(handle):
                    rect=w.RECT();user.GetWindowRect(handle,ctypes.byref(rect))
                    windows.append((rect.right-rect.left,rect.bottom-rect.top))
                return True
            user.EnumWindows(visit,0)
            if any(width==430 and height==210 for width,height in windows):splash=True
            if first is None and any(width>=900 and height>=500 for width,height in windows):first=round(time.perf_counter()-started,4)
            time.sleep(.01)
        assert process.poll() is not None,'Startup test timed out'
        assert process.returncode==0 and first is not None,'Application did not start successfully'
        if args.require_no_splash:assert not splash,'Removed splash was still visible'
        results.append({'main_visible_seconds':first,'splash_observed':splash,'exit_code':process.returncode})
    finally:
        if process.poll() is None:process.terminate();process.wait(timeout=5)
report={'samples':results,'median_main_visible_seconds':statistics.median(item['main_visible_seconds'] for item in results),
        'note':'Same-host smoke launches. Includes process startup, excludes UAC consent; not a cross-machine speed guarantee.'}
(SECURITY/(args.label+'.json')).write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report))
