"""Build with a delayed native splash: fast launches never map a loading window."""
from pathlib import Path
import sys


def delayed_script(script):
    if 'package require Tk' not in script or 'raise .' not in script:
        raise ValueError('Unexpected splash template; review before building')
    visibility='''package require Tk
wm withdraw .
set pymenu_shown_at 0
proc pymenu_finish {} {
    global pymenu_shown_at
    if {$pymenu_shown_at == 0} {exit}
    set remaining [expr {600 - ([clock milliseconds] - $pymenu_shown_at)}]
    if {$remaining > 0} {after $remaining exit} else {exit}
}'''
    return script.replace('package require Tk',visibility,1).replace(
        'chan close $channel\nexit','chan close $channel\npymenu_finish',1).replace(
        'raise .','after 900 {set pymenu_shown_at [clock milliseconds]; wm deiconify .; raise .}',1)


if __name__=='__main__':
    from PyInstaller.building.splash import Splash
    import PyInstaller.__main__
    original=Splash.generate_script
    def generate(self):
        script=delayed_script(original(self))
        Path(self.script_name).write_text(script,encoding='utf-8')
        return script
    Splash.generate_script=generate
    # Windows uses its existing Win32 file-drop backend, never TkDnD binaries.
    PyInstaller.__main__.run(['--exclude-module=tkinterdnd2',*sys.argv[1:]])
