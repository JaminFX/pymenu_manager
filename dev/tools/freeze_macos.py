"""Trace a stalled macOS bundler without changing the deployed application."""
import faulthandler
import runpy
import sys

if sys.platform != 'darwin':
    raise SystemExit('macOS build environment required')
faulthandler.dump_traceback_later(90, repeat=True)
try:
    runpy.run_module('PyInstaller', run_name='__main__')
finally:
    faulthandler.cancel_dump_traceback_later()
