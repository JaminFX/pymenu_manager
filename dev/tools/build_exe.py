"""Build the installed Windows runtime without a splash interpreter."""
import sys

if __name__=='__main__':
    import PyInstaller.__main__
    PyInstaller.__main__.run(['--exclude-module=tkinterdnd2',*sys.argv[1:]])
