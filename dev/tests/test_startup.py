import sys
import unittest
from unittest.mock import Mock,patch
import launch
import pymenu_manager as app
import startup_feedback as feedback
from tools.build_exe import delayed_script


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

    def test_native_splash_close_is_idempotent(self):
        native=Mock()
        with patch.object(feedback,'_native',native):
            startup=feedback.StartupFeedback(Mock())
            self.assertIsNone(startup.window)
            startup.close();startup.close()
        native.close.assert_called_once()

    def test_native_splash_is_hidden_until_delay(self):
        script=delayed_script('package require Tk\npack .root\nraise .')
        self.assertLess(script.index('wm withdraw .'),script.index('pack .root'))
        self.assertIn('after 900 {set pymenu_shown_at',script)
        self.assertIn('wm deiconify .; raise .}',script)
        self.assertIn('600 - ([clock milliseconds]',script)

    def test_native_exit_honors_visible_interval(self):
        script=delayed_script('chan close $channel\nexit\npackage require Tk\nraise .')
        self.assertIn('chan close $channel\npymenu_finish',script)

    def test_splash_template_change_requires_review(self):
        with self.assertRaises(ValueError):delayed_script('different upstream template')

    def test_source_fast_start_cancels_pending_window(self):
        parent=Mock();parent.after.return_value='timer'
        with patch.object(feedback,'_native',None):
            startup=feedback.StartupFeedback(parent);startup.close()
        parent.after.assert_called_once();parent.after_cancel.assert_called_once_with('timer')
        self.assertIsNone(startup.window)

    def test_packaged_child_never_creates_second_splash(self):
        parent=Mock()
        with patch.object(feedback,'_native',None),patch.object(sys,'frozen',True,create=True):
            startup=feedback.StartupFeedback(parent);startup.close()
        parent.after.assert_not_called();self.assertIsNone(startup.window)


if __name__=='__main__':unittest.main()
