"""Run regression tests from any working directory after the layout migration."""
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parent/'tools'))
from project_paths import DEV

if __name__=='__main__':
    if sys.platform=='darwin':
        import os,tempfile
        os.environ['TMPDIR']=str(Path(tempfile.gettempdir()).resolve());tempfile.tempdir=None
    suite=unittest.defaultTestLoader.discover(str(DEV/'tests'))
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
