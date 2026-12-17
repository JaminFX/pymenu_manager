"""Check icon-picker layout and reachability with isolated icon storage."""
from project_paths import ROOT,SECURITY,VERSION
import json
import tempfile
from pathlib import Path
from unittest.mock import patch
import tkinter as tk
import pymenu_manager as app
from icon_catalog import ICON_CHOICES,ICON_GROUPS
from app_identity import install_app_icons


def verify(parent):
    errors=[]
    install_app_icons(parent)
    assert parent._app_icon_photos[0].width()==256,'Dock icon must use the full-resolution logo'
    with tempfile.TemporaryDirectory(dir=Path(tempfile.gettempdir()).resolve()) as temporary:
        with patch.object(app,'ICON_DIR',Path(temporary)):
            picker=app.IconPickerDialog(parent)
            picker.report_callback_exception=lambda *args:errors.append(str(args))
            try:
                picker.update()
                assert len(picker._lucide_buttons)==len(ICON_CHOICES)==96
                assert picker.winfo_width()<=650 and picker.winfo_height()<=580
                assert picker._app_icon_applied,'Dialog did not receive application logo'
                picker.icon_search.set('麦克风');picker.update()
                assert picker._visible_icons==['mic']
                picker.icon_search.set('');picker.icon_group.set('系统与设备');picker._filter_icons();picker.update()
                assert len(picker._visible_icons)==16
                picker.icon_group.set('全部');picker._filter_icons()
                picker._select_lucide('folder')
                original=picker.ico_var.get()
                picker.icon_color.set('#12ab34');assert picker._apply_icon_color()
                colored=picker.ico_var.get()
                assert colored!=original and colored.endswith('folder-12ab34.ico')
                assert Path(original).read_bytes()!=Path(colored).read_bytes()
                photos=tuple(picker._lucide_photos)
                assert picker._apply_icon_color() and tuple(picker._lucide_photos)==photos,'Unchanged color recreated every icon image'
                mode=app.appearance.MODE
                try:
                    app.appearance.set_mode('light')
                    picker.icon_color.set('#e7e5f5');assert picker._apply_icon_color()
                    assert picker.color_swatch.cget('bg')=='#e7e5f5','Swatch color was translated by theme'
                finally:app.appearance.set_mode(mode)
                for width,height in [(640,520),(560,420)]:
                    picker.geometry(f'{width}x{height}');picker.update()
                    for label in picker._wrapping_labels:
                        assert label.winfo_reqwidth()<=picker.winfo_width()-40,'Notice exceeds window width'
                        if app.IS_MAC:
                            assert label.winfo_width()>=picker.winfo_width()-44,'Notice does not fill available width'
                            assert int(label.cget('wraplength'))>=label.winfo_width()-8,'Notice wraps into a narrow column'
                            import tkinter.font as tkfont
                            line_height=tkfont.Font(root=label,font=label.cget('font')).metrics('linespace')
                            assert label.winfo_height()<=line_height*4+8,'Notice consumes excessive vertical space'
                    canvas=picker.lucide_canvas
                    canvas.yview_moveto(1);picker.update()
                    last=picker._lucide_buttons[ICON_CHOICES[-1][0]]
                    assert last.winfo_rooty()+last.winfo_height()<=canvas.winfo_rooty()+canvas.winfo_height()+1,'Last icon is unreachable'
                    canvas.yview_moveto(0)
                    for index in (1,2,0):
                        picker.notebook.select(index);picker.update()
                    for button in picker.notebook.buttons:
                        assert button.winfo_x()>=0
                        assert button.winfo_x()+button.winfo_width()<=picker.notebook.strip.winfo_width()+1
                    # Footer is a direct child, outside the scrollable pages.
                    footer=[child for child in picker.winfo_children() if isinstance(child,tk.Frame) and child.pack_info().get('side')=='bottom'
                            and any(isinstance(item,app.ActionButton) for item in child.winfo_children())]
                    assert footer and all(item.winfo_height()>1 for item in footer)
                assert not errors,errors
            finally:picker.destroy()
    return {'icon_count':len(ICON_CHOICES),'default_and_compact_layout':True,'notices_within_width':True,
            'last_icon_reachable':True,'tabs_and_footer_visible':True,'application_window_logo':True,
            'search_and_categories':True,'independent_color_exports':True,
            'full_width_mac_notice':app.IS_MAC,'tk_errors':errors}


if __name__=='__main__':
    root=tk.Tk();root.withdraw()
    try:
        result=verify(root)
        result['host']=__import__('sys').platform
        (SECURITY/f'icon-picker-layout-{VERSION}.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
        print(json.dumps(result))
    finally:root.destroy()
