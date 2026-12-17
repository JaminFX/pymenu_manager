import struct
import unittest
from icon_catalog import ICON_CHOICES,ICON_NAMES,colored_ico,icon_selection,normalize_icon_color
from portable_icons import ico_png
from pymenu_widgets import icon_bytes
import appearance


class IconCatalogTests(unittest.TestCase):
    def test_color_validation_rejects_paths_and_arbitrary_tk_names(self):
        for value in ('red','#123','#1234567','../../x','#gg1122',None):
            with self.subTest(value=value),self.assertRaises(ValueError):normalize_icon_color(value)
        self.assertEqual(normalize_icon_color('#12AB34'),'#12ab34')

    def test_catalog_unique_and_old_paths_recognized(self):
        self.assertEqual(len(ICON_CHOICES),len(ICON_NAMES))
        self.assertEqual(len(ICON_CHOICES),96)
        self.assertEqual(icon_selection('lucide-folder.ico'),('folder','#7564ed'))
        self.assertEqual(icon_selection('lucide-folder-12ab34.ico'),('folder','#12ab34'))
        self.assertIsNone(icon_selection('custom.ico')[0])

    def test_colored_ico_has_bounded_png_layers_and_retains_alpha(self):
        first=colored_ico('folder','#12ab34');second=colored_ico('folder','#ff8800')
        self.assertNotEqual(first,second)
        self.assertEqual(struct.unpack_from('<3H',first),(0,1,5))
        self.assertTrue(ico_png(first,64).startswith(b'\x89PNG'))
        with self.assertRaises(ValueError):colored_ico('../folder','#12ab34')

    def test_user_preview_color_is_exact_in_both_themes(self):
        try:
            appearance.set_mode('dark');dark=icon_bytes('folder',28,'#e7e5f5',literal=True)
            appearance.set_mode('light');light=icon_bytes('folder',28,'#e7e5f5',literal=True)
            self.assertEqual(dark,light)
        finally:appearance.set_mode('dark')
