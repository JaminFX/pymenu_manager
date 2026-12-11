import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock,patch
import appearance
import launch
import platform_bridge as bridge
from portable_icons import ico_png
from pymenu_widgets import ASSETS


class PlatformTests(unittest.TestCase):
    def test_mac_data_is_outside_application_bundle(self):
        with patch.object(bridge,'IS_MAC',True),patch.object(Path,'home',return_value=Path('/Users/example')):
            self.assertEqual(bridge.data_directory(),Path('/Users/example/Library/Application Support/PyMenu Manager'))

    def test_mac_launch_never_requests_windows_elevation(self):
        import pymenu_manager as app
        with patch.object(launch,'IS_WINDOWS',False),patch.object(sys,'argv',['launch.py']),patch.object(app,'main') as run:
            launch.main();run.assert_called_once()

    def test_mac_open_uses_argument_vector(self):
        path=Path('/Users/example/file with space.txt')
        with patch.object(bridge,'IS_MAC',True),patch.object(bridge.subprocess,'Popen') as start:
            bridge.open_folder(path,reveal=True)
            start.assert_called_once_with(['/usr/bin/open','-R',str(path.absolute())])

    def test_mac_recycle_passes_path_as_argument_never_applescript_source(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/(('quote " and ;') if sys.platform=='darwin' else "quote ' and ;");path.mkdir()
            def moved(args,**kwargs):
                self.assertEqual(args[-1],str(path));self.assertNotIn(str(path),args[-2]);path.rmdir()
                return Mock(returncode=0,stderr='')
            with patch.object(bridge,'IS_MAC',True),patch.object(bridge.subprocess,'run',side_effect=moved):bridge.recycle_folder(path)

    def test_cancelled_recycle_does_not_permanently_delete(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)
            with patch.object(bridge,'IS_MAC',True),patch.object(bridge.subprocess,'run',return_value=Mock(returncode=1,stderr='denied')):
                with self.assertRaises(OSError):bridge.recycle_folder(path)
            self.assertTrue(path.exists())

    def test_mac_system_appearance_reads_real_preference(self):
        with patch.object(appearance,'IS_MAC',True),patch.object(subprocess,'run',return_value=Mock(returncode=0,stdout='Dark\n')):
            self.assertEqual(appearance.resolve_mode('system'),'dark')
        with patch.object(appearance,'IS_MAC',True),patch.object(subprocess,'run',return_value=Mock(returncode=1,stdout='')):
            self.assertEqual(appearance.resolve_mode('system'),'light')

    def test_embedded_png_ico_and_malformed_directory(self):
        for name in ['zap','folder','package']:
            self.assertTrue(ico_png((ASSETS/'menu-icons'/f'{name}.ico').read_bytes()).startswith(b'\x89PNG'))
        with self.assertRaises(ValueError):ico_png(b'\0\0\1\0\xff\xff')


if __name__=='__main__':unittest.main()
