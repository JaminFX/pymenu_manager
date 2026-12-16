import struct
import unittest
from unittest.mock import Mock,patch
from types import SimpleNamespace
import tkinter as tk
from pymenu_theme import scroll_amount,popup_background,_ScrollBatch,install_scrolling,Tooltip
from pymenu_graphics import rounded_pixels


class ScrollAndPopupTests(unittest.TestCase):
    def test_precise_signed_y_and_horizontal_isolation(self):
        for mac in (False,True):
            with self.subTest(mac=mac),patch('pymenu_theme.IS_MAC',mac):
                direction=-1 if mac else 1
                self.assertEqual(scroll_amount(3,True),3*direction)
                self.assertEqual(scroll_amount((-2)&0xffff,True),-2*direction)
                self.assertEqual(scroll_amount(7<<16,True),0)
                self.assertEqual(scroll_amount((7<<16)|0xffff,True),-direction)
                self.assertEqual(scroll_amount(300,True),4*direction)
                self.assertEqual(scroll_amount(0,True),0)

    def test_ordinary_mouse_wheel_keeps_platform_behavior(self):
        for mac,units in ((False,3),(True,1)):
            with patch('pymenu_theme.IS_MAC',mac):
                self.assertEqual(scroll_amount(120),-units)
                self.assertEqual(scroll_amount(-120),units)
                self.assertEqual(scroll_amount(0),0)

    def test_mac_burst_updates_view_once_and_retains_distance(self):
        top=Mock();view=Mock();batch=_ScrollBatch(top)
        for delta in (1,2,-1,3):batch.add(view,delta)
        top.after.assert_called_once_with(16,batch.flush)
        view.yview_scroll.assert_not_called()
        batch.flush()
        view.yview_scroll.assert_called_once_with(5,'units')
        batch.flush()
        self.assertEqual(view.yview_scroll.call_count,1)

    def test_cancel_batch_on_window_close(self):
        top=Mock();view=Mock();batch=_ScrollBatch(top)
        batch.add(view,3);batch.cancel();batch.flush()
        top.after_cancel.assert_called_once_with(top.after.return_value)
        view.yview_scroll.assert_not_called()

    def test_destroyed_scroll_target_is_skipped(self):
        top=Mock();view=Mock();view.winfo_exists.return_value=False
        batch=_ScrollBatch(top);batch.add(view,2);batch.flush()
        view.yview_scroll.assert_not_called()

    def test_wheel_routing_hides_tip_and_consumes_boundary(self):
        for mac in (False,True):
            with self.subTest(mac=mac),patch('pymenu_theme.IS_MAC',mac):
                top=Mock();top._scrolling_installed=False
                top.winfo_toplevel.return_value=top
                top.bindtags.return_value=();top.winfo_children.return_value=[]
                top._tooltip=None
                install_scrolling(top)
                handlers={call.args[1]:call.args[2] for call in top.bind_class.call_args_list}
                view=Mock(spec=tk.Canvas);view.master=top;view._tooltip=Mock()
                view.yview.return_value=(.2,.6)
                event=SimpleNamespace(widget=view,num='??',delta=-1)
                self.assertEqual(handlers['<MouseWheel>'](event),'break')
                view._tooltip.hide.assert_called_once()
                if mac:
                    view.yview_scroll.assert_not_called()
                    top.after.call_args.args[1]()
                view.yview_scroll.assert_called_once_with(1 if mac else 3,'units')
                view.yview.return_value=(.6,1.)
                self.assertEqual(handlers['<MouseWheel>'](event),'break')
                self.assertEqual(view.yview_scroll.call_count,1)

    def test_mac_tooltip_uses_solid_surface(self):
        tip=Tooltip.__new__(Tooltip)
        tip.widget=Mock();tip.current='hint';tip.x=10;tip.y=20
        with patch('pymenu_theme.IS_MAC',True),patch('pymenu_theme.tk.Toplevel') as window,\
             patch('pymenu_theme.tk.Frame') as frame,patch('pymenu_theme.tk.Label'),\
             patch('pymenu_theme.popup_background') as transparent,patch('pymenu_theme.place_popup'):
            tip.show()
        transparent.assert_not_called()
        self.assertEqual(window.call_args.kwargs['bg'],'#303044')
        self.assertEqual(frame.call_args.kwargs['bg'],'#303044')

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
