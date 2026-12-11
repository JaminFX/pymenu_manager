import sys
import tempfile
from pathlib import Path
import unittest
import threading
from unittest.mock import patch,MagicMock
import appearance
import pymenu_manager as app
from window_position import clamp_popup


class AppearanceTests(unittest.TestCase):
    def tearDown(self):appearance.set_mode('dark')

    def test_light_palette_and_dark_roundtrip(self):
        appearance.set_mode('light');self.assertEqual(appearance.color('#17171f'),'#ffffff')
        appearance.set_mode('dark');self.assertEqual(appearance.color('#17171f'),'#17171f')

    def test_preferences_survive_reload(self):
        with tempfile.TemporaryDirectory() as directory,patch.object(app,'SETTINGS_FILE',Path(directory)/'settings.json'):
            for mode in ['light','dark','system']:
                settings=dict(app.DEFAULT_SETTINGS,theme=mode,scripts_dir='kept')
                app.save_settings(settings)
                self.assertEqual(app.load_settings()['theme'],mode)
                self.assertEqual(app.load_settings()['scripts_dir'],'kept')

    def test_invalid_preference_falls_back(self):
        with tempfile.TemporaryDirectory() as directory,patch.object(app,'SETTINGS_FILE',Path(directory)/'settings.json'):
            app.save_settings(dict(app.DEFAULT_SETTINGS,theme='invalid'))
            self.assertEqual(app.load_settings()['theme'],'dark')

    def test_async_preferences_are_written_off_ui_thread_in_order(self):
        with tempfile.TemporaryDirectory() as directory,patch.object(app,'SETTINGS_FILE',Path(directory)/'settings.json'):
            calls=[];original=app.atomic_write;main_thread=threading.get_ident()
            def write(path,data):
                calls.append(threading.get_ident());original(path,data)
            with patch.object(app,'atomic_write',write):
                first=app.save_settings(dict(app.DEFAULT_SETTINGS,theme='light'),wait=False)
                second=app.save_settings(dict(app.DEFAULT_SETTINGS,theme='dark'),wait=False)
                first.result(timeout=10);second.result(timeout=10)
            self.assertEqual(app.load_settings()['theme'],'dark')
            self.assertEqual(len(calls),2);self.assertTrue(all(value!=main_thread for value in calls))

    @unittest.skipUnless(sys.platform=='win32','Windows-specific API')
    def test_system_mode_reads_windows_app_preference(self):
        import winreg
        with patch.object(winreg,'OpenKey',MagicMock()),patch.object(winreg,'QueryValueEx',return_value=(1,winreg.REG_DWORD)):
            self.assertEqual(appearance.resolve_mode('system'),'light')
        with patch.object(winreg,'OpenKey',MagicMock()),patch.object(winreg,'QueryValueEx',return_value=(0,winreg.REG_DWORD)):
            self.assertEqual(appearance.resolve_mode('system'),'dark')


class PopupPositionTests(unittest.TestCase):
    def test_right_monitor_stays_right(self):
        self.assertEqual(clamp_popup(2200,100,230,280,(1920,0,3840,1040)),(2200,100))

    def test_left_monitor_keeps_negative_coordinates(self):
        self.assertEqual(clamp_popup(-900,100,230,280,(-1920,0,0,1040)),(-900,100))

    def test_above_monitor_keeps_negative_y(self):
        self.assertEqual(clamp_popup(100,-900,230,280,(0,-1080,1920,0)),(100,-900))

    def test_menu_respects_taskbar_work_area(self):
        self.assertEqual(clamp_popup(3800,1000,230,280,(1920,0,3840,1040)),(3610,760))


if __name__=='__main__':unittest.main()
