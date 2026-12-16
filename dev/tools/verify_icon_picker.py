"""Check icon-picker layout and reachability with isolated icon storage."""
from project_paths import ROOT,SECURITY,VERSION
import json
import tempfile
from pathlib import Path
from unittest.mock import patch
import tkinter as tk
import pymenu_manager as app


def verify(parent):
    errors=[]
    with tempfile.TemporaryDirectory(dir=Path(tempfile.gettempdir()).resolve()) as temporary:
        with patch.object(app,'ICON_DIR',Path(temporary)):
            picker=app.IconPickerDialog(parent)
            picker.report_callback_exception=lambda *args:errors.append(str(args))
            try:
                picker.update()
                assert len(picker._lucide_buttons)==12
                for width,height in [(700,620),(560,420)]:
                    picker.geometry(f'{width}x{height}');picker.update()
                    for label in picker._wrapping_labels:
                        assert label.winfo_reqwidth()<=picker.winfo_width()-40,'Notice exceeds window width'
                    canvas=picker.lucide_canvas
                    canvas.yview_moveto(1);picker.update()
                    last=picker._lucide_buttons['image']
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
    return {'icon_count':12,'default_and_compact_layout':True,'notices_within_width':True,
            'last_icon_reachable':True,'tabs_and_footer_visible':True,'tk_errors':errors}


if __name__=='__main__':
    root=tk.Tk();root.withdraw()
    try:
        result=verify(root)
        result['host']=__import__('sys').platform
        (SECURITY/f'icon-picker-layout-{VERSION}.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
        print(json.dumps(result))
    finally:root.destroy()
