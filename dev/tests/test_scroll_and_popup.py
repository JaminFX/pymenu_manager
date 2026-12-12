import struct
import unittest
from unittest.mock import Mock,patch
from pymenu_theme import scroll_amount,popup_background
from pymenu_graphics import rounded_pixels


class ScrollAndPopupTests(unittest.TestCase):
    def test_precise_signed_y_and_horizontal_isolation(self):
        self.assertEqual(scroll_amount(3,True),3)
        self.assertEqual(scroll_amount((-2)&0xffff,True),-2)
        self.assertEqual(scroll_amount(7<<16,True),0)
        self.assertEqual(scroll_amount((7<<16)|0xffff,True),-1)
        self.assertEqual(scroll_amount(300,True),4)

    def test_transparent_corners_and_opaque_center(self):
        pixels=rounded_pixels(50,40,'#ffffff','#555555','systemTransparent',12)
        self.assertEqual(pixels[3],0)
        self.assertEqual(pixels[(20*50+25)*4+3],255)

    def test_mac_popup_uses_native_transparency(self):
        window=Mock()
        with patch('pymenu_theme.IS_MAC',True):popup_background(window)
        window.wm_attributes.assert_called_once_with('-transparent',True)
        window.configure.assert_called_once_with(bg='systemTransparent')


if __name__=='__main__':unittest.main()
