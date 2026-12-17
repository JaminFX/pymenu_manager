import sys
import unittest
from unittest.mock import Mock,patch
import launch
import pymenu_manager as app


class StartupTests(unittest.TestCase):
    @unittest.skipUnless(sys.platform=='win32','Windows-specific API')
    def test_elevation_precedes_application_start(self):
        shell=Mock();shell.IsUserAnAdmin.return_value=False;shell.ShellExecuteW.return_value=42
        with patch.object(launch.ctypes.windll,'shell32',shell),patch.object(sys,'argv',['launch.py']),patch.object(app,'main') as run:
            launch.main()
        run.assert_not_called()
        self.assertEqual(shell.ShellExecuteW.call_args.args[1],'runas')

    @unittest.skipUnless(sys.platform=='win32','Windows-specific API')
    def test_elevation_cancel_reports_failure(self):
        shell=Mock();shell.IsUserAnAdmin.return_value=False;shell.ShellExecuteW.return_value=5
        with patch.object(launch.ctypes.windll,'shell32',shell),patch.object(sys,'argv',['launch.py']),self.assertRaises(OSError):
            launch.main()

    @unittest.skipUnless(sys.platform=='win32','Windows-specific API')
    def test_smoke_test_does_not_prompt_for_admin(self):
        shell=Mock()
        with patch.object(launch.ctypes.windll,'shell32',shell),patch.object(sys,'argv',['launch.py','--smoke-test']),patch.object(app,'main') as run:
            launch.main()
        run.assert_called_once();shell.ShellExecuteW.assert_not_called();shell.IsUserAnAdmin.assert_not_called()

    @unittest.skipUnless(sys.platform=='win32','Windows-specific API')
    def test_elevated_launch_starts_application_once(self):
        shell=Mock();shell.IsUserAnAdmin.return_value=True
        with patch.object(launch.ctypes.windll,'shell32',shell),patch.object(sys,'argv',['launch.py']),patch.object(app,'main') as run:
            launch.main()
        run.assert_called_once();shell.ShellExecuteW.assert_not_called()

if __name__=='__main__':unittest.main()
