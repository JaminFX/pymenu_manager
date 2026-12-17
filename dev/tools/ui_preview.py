"""Isolated UI integration checks; never edits real scripts/config/registry."""
from pathlib import Path
from project_paths import ROOT,SRC,DEV,ENV,BUILD,SECURITY
import json
import tempfile
import tkinter as tk
from unittest.mock import patch, Mock


def run_preview(namespace, output):
    output=Path(output).resolve();output.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='pymenu-ui-') as directory:
        root=Path(directory)
        with patch.dict(namespace,CONFIG_FILE=root/'config.json',SETTINGS_FILE=root/'settings.json',
                        ICON_DIR=root/'icons',LIBRARY_DIR=root/'pymenu_scripts'):
            registered=set()
            def add(entry):registered.add(entry.get('reg_key') or namespace['make_reg_key'](entry['path']));return True,''
            def remove(entry):registered.discard(entry.get('reg_key'));return True,''
            def exists(entry):return entry.get('reg_key') in registered
            with patch.dict(namespace,add_to_registry=add,remove_from_registry=remove,check_registry_exists=exists,is_admin=lambda:True):
                window=namespace['PyMenuManager']()
                callback_errors=[]
                window.report_callback_exception=lambda *args:callback_errors.append(str(args))
                try:
                    window.geometry('1400x840+20+20')
                    # Real button flows: add disabled -> embed -> enable -> disable.
                    source=root/'source';source.mkdir();script=source/'资源整理.py';script.write_text('print("demo")',encoding='utf-8')
                    (source/'template.odt').write_bytes(b'demo template')
                    window.path_var.set(str(script));window.label_var.set('资源整理工具');window.register_now.set(False)
                    window._add_entry()
                    if len(window.entries)!=1 or window.entries[0]['enabled']:raise RuntimeError('Disabled add failed')
                    window._persist_replacement(0,dict(window.entries[0],enabled=False))
                    new,_=window.library.embed(window.entries[0],add,lambda item:window._persist_replacement(0,item),include_folder=True)
                    window._refresh_list()
                    if script.exists() or not Path(new['path']).exists():raise RuntimeError('Managed move failed')
                    if not (Path(new['path']).parent/'template.odt').exists():raise RuntimeError('Resource import failed')
                    row=window.tree.get_children()[0];window.tree.selection_set(row)
                    window._enable();row=window.tree.get_children()[0];window.tree.selection_set(row);window._disable()
                    if window.entries[0]['enabled'] or registered or not Path(new['path']).exists():raise RuntimeError('Disable removed files or kept menu enabled')
                    # Editing a disabled managed item must not register a menu.
                    edit_result={'label':'资源整理工具（内部）','emoji':'','ico_path':new['ico_path'],'targets':new['targets']}
                    with patch.dict(namespace,EditEntryDialog=lambda *args:Mock(result=edit_result)),patch.object(window,'wait_window'):
                        row=window.tree.get_children()[0];window.tree.selection_set(row);window._edit_entry()
                    if registered or window.entries[0]['enabled']:raise RuntimeError('Edit enabled a disabled script')
                    row=window.tree.get_children()[0];window.tree.selection_set(row);window._repair_all()
                    if registered or window.entries[0]['enabled']:raise RuntimeError('Repair enabled a disabled script')
                    # Seed visible examples, with persistent Lucide menu icons.
                    examples=[('备份文件','backup_files.py','folder',['文件夹空白'],True,'external'),
                              ('整理工程模板','prepare_project.py','wrench',['文件夹','文件夹空白'],True,'managed'),
                              ('生成文件清单','file_list.py','file-text',['文件','文件夹'],True,'external'),
                              ('对齐片段名称','align_names.py','zap',['文件'],False,'external'),
                              ('批量重命名','rename_tool.py','file-code-2',['文件夹'],True,'managed'),
                              ('清理桌面','clean_desktop.py','zap',['桌面空白'],True,'external'),
                              ('处理文档','process_doc.py','file-text',['文件'],True,'external'),
                              ('整理文件夹','organize.py','folder',['文件夹'],True,'external'),
                              ('表情图标示例','music.py','play',['文件'],True,'external')]
                    for label,name,icon,targets,enabled,storage in examples:
                        path=source/name;path.write_text('print("demo")',encoding='utf-8')
                        item=namespace['validate_entry']({'path':str(path),'label':label,'enabled':enabled,'targets':targets,
                              'reg_key':namespace['make_reg_key'](path),'ico_path':namespace['persistent_lucide_icon'](icon)})
                        index=len(window.entries);window.entries.append(item)
                        if name=='music.py':item['emoji']='♫';item['ico_path']=''
                        if storage=='managed':window.library.embed(item,add,lambda new,i=index:window._persist_replacement(i,new),move=False)
                        elif enabled:add(item)
                    window._refresh_list();window._set_filter('全部');window.update()
                    snapshot=set(registered);registered.clear();window._refresh_list()
                    if not any(e['enabled'] for e in window.entries):raise RuntimeError('Refresh erased enabled intent')
                    registered.update(snapshot);window._refresh_list()
                    rows=window.tree.get_children();window.tree.selection_set(rows[:2]);window.update()
                    window._deselect_all();window.update()
                    box=window.tree.bbox(rows[0]);window.tree.event_generate('<Button-1>',x=18,y=box[1]+15);window.update()
                    assert window.tree.selection()==(rows[0],),'Checkbox did not select row'
                    box=window.tree.bbox(rows[1]);window.tree.event_generate('<Button-1>',x=18,y=box[1]+15);window.update()
                    assert len(window.tree.selection())==2,'Checkbox cleared other selections'
                    window._select_all();window.update();assert len(window.tree.selection())==len(rows)
                    window._deselect_all();window.update();assert not window.tree.selection()
                    window._set_filter('文件');window._select_all();window.update()
                    assert len(window.tree.selection())==len(window.tree.get_children())
                    window._set_filter('全部');window._deselect_all()
                    assert len({window.tree.item(r,'tags') for r in window.tree.get_children()})>=4,'Target colors missing'
                    for column in ['菜单名称','脚本路径','显示在','操作','状态','存储']:
                        assert window.tree.heading(column,'anchor')==window.tree.column(column,'anchor'),'Heading/cell alignment mismatch'
                    assert len(window._icon_cache)>=5,'Per-script icon previews missing'
                    assert all(photo is not None for photo in window._icon_cache.values()),'Preset ICO decoding failed'
                    from pymenu_theme import ico_photo
                    assert ico_photo(window,SRC/'logo.ico',20).width()==20,'Custom ICO decoding failed'
                    assert any(window.tree.item(r,'text').strip()=='♫' for r in window.tree.get_children()),'Legacy emoji lost'
                    window.register_now.set(True)
                    default_size=(window.winfo_width(),window.winfo_height())
                    for width,height,name in [(1080,700,'main-compact.png'),(1180,760,'main.png')]:
                        window.geometry(f'{width}x{height}+20+20');window.update()
                        heights={b.winfo_height() for b in window.bottom_buttons}
                        widths=[b.winfo_width() for b in window.bottom_buttons]
                        assert len(heights)==1 and 32<=min(heights)<=36
                        assert max(widths)-min(widths)<=1
                        assert window.bottom_buttons[-1].winfo_rootx()+window.bottom_buttons[-1].winfo_width()<=window.winfo_rootx()+window.winfo_width()
                        assert window.admin_badge.winfo_rootx()>=window.bottom_buttons[-1].winfo_rootx()+window.bottom_buttons[-1].winfo_width()
                        assert window.bottom_buttons[0].winfo_rootx()>=window.main_area.winfo_rootx(),'Footer overlaps sidebar'
                        capture(window,output/name)
                    from tkinter import ttk
                    assert not any('selected' in spec[:-1] for spec in ttk.Style().map('Treeview','foreground'))
                    window._select_all();window.update();capture(window,output/'selected-colors.png');window._deselect_all()
                    assert window.entries[0]['ico_path']=='','Unselected icon unexpectedly assigned'
                    from types import SimpleNamespace
                    hint=window.bottom_buttons[1]._tooltip
                    hint._schedule(SimpleNamespace(x_root=window.bottom_buttons[1].winfo_rootx(),y_root=window.bottom_buttons[1].winfo_rooty()-60))
                    ready=tk.BooleanVar(window,False);window.after(650,lambda:ready.set(True));window.wait_variable(ready)
                    assert hint.popup is not None and hint.popup.winfo_exists(),'Delayed tooltip failed'
                    capture(window,output/'tooltip.png',elevate=False);hint.hide()
                    row=window.tree.get_children()[1];box=window.tree.bbox(row)
                    from types import SimpleNamespace
                    window._context_menu(SimpleNamespace(y=box[1]+15,x_root=window.winfo_rootx()+900,y_root=window.winfo_rooty()+330))
                    window.update();capture(window,output/'context-menu.png',elevate=False)
                    window._popup.destroy()
                    from window_position import place_popup
                    for work,point in [((-1920,0,0,1040),(-900,100)),((1920,0,3840,1040),(2200,100))]:
                        transient=tk.Toplevel(window);transient.withdraw();transient.overrideredirect(True)
                        tk.Label(transient,text='menu position check',width=24,height=3).pack()
                        with patch('window_position.monitor_work_area',return_value=work):place_popup(transient,*point)
                        transient.update()
                        assert abs(transient.winfo_rootx()-point[0])<=1 and abs(transient.winfo_rooty()-point[1])<=1,(transient.winfo_rootx(),point)
                        transient.destroy()
                    about=namespace['show_about'](window);about.update()
                    capture(about,output/'about-overview.png')
                    about.book.select(1);about.update();capture(about,output/'about-library.png')
                    about.book.select(2);about.update();capture(about,output/'about-architecture.png')
                    about.book.select(3);about.update();capture(about,output/'about-runtime.png')
                    assert str(namespace['CONFIG_FILE']) in about.runtime_area.get('1.0','end')
                    assert '...' not in about.runtime_text
                    about.destroy()
                    import zipfile
                    odt_root=root/'templates';odt_root.mkdir()
                    for i in range(2):
                        folder=odt_root/str(i);folder.mkdir()
                        with zipfile.ZipFile(folder/'template.odt','w') as archive:
                            if i==0:xml='<doc><p>工程整理人：张三</p><p>工程复查人：李四</p></doc>'
                            else:xml='<doc><p><span>整理工程人员签字：</span><span>张三</span> 2026-11-22</p><p><span>复查工程人员签字：</span><span>李四</span> 2026-11-22</p></doc>'
                            archive.writestr('content.xml',xml)
                    map_sizes=[]
                    settings_class=namespace['SettingsDialog'];original_build=settings_class._build
                    def check_hidden_build(dialog):
                        assert not dialog.winfo_ismapped(),'Settings mapped before layout'
                        dialog.bind('<Map>',lambda event:map_sizes.append((dialog.winfo_width(),dialog.winfo_height())) if event.widget==dialog else None,add='+')
                        original_build(dialog)
                        assert not dialog.winfo_ismapped(),'Settings mapped during layout'
                    with patch.object(settings_class,'_build',check_hidden_build):
                        settings=settings_class(window,{'scripts_dir':str(odt_root)},lambda:None)
                    while settings._scan_task.job is not None:
                        ready=tk.BooleanVar(settings,False)
                        settings.after(50,lambda:ready.set(True));settings.wait_variable(ready)
                    settings.update()
                    assert map_sizes and all(size==(720,740) for size in map_sizes),map_sizes
                    def labels(widget):
                        result=[]
                        if isinstance(widget,tk.Label):result.append(widget.cget('text'))
                        for child in widget.winfo_children():result.extend(labels(child))
                        return result
                    template_status='\n'.join(labels(settings.odt_list_inner))
                    assert '未识别' not in template_status and '未找到' not in template_status,template_status
                    capture(settings,output/'settings.png')
                    start=settings.body_canvas.yview()[0]
                    settings.scan_lbl.event_generate('<MouseWheel>',delta=-120);settings.update()
                    assert settings.body_canvas.yview()[0]>start,'Wheel over child label did not scroll settings'
                    settings.body_canvas.yview_moveto(1);capture(settings,output/'settings-lower.png');settings.destroy()
                    dialog=namespace['LibraryImportDialog'](window,[window.entries[1]])
                    capture(dialog,output/'library-import.png');dialog.destroy()
                    picker=namespace['IconPickerDialog'](window)
                    picker._select_lucide('package')
                    if not Path(picker.ico_var.get()).is_file():raise RuntimeError('Preset ICO is not persistent')
                    capture(picker,output/'lucide-picker.png');picker.destroy()
                    picker=namespace['IconPickerDialog'](window);picker.update()
                    from pymenu_theme import SegmentedNotebook
                    book=next(w for w in picker.winfo_children() if isinstance(w,SegmentedNotebook))
                    expected=None
                    for tab in range(3):
                        book.select(tab);picker.update()
                        sizes=[(b.winfo_width(),b.winfo_height()) for b in book.buttons]
                        if expected is None:expected=sizes
                        assert sizes==expected,'Tab dimensions changed when selected'
                        if tab==0:
                            picker.lucide_canvas.yview_moveto(1);picker.update()
                            button=list(picker._lucide_buttons.values())[-1]
                            assert button.winfo_rooty()+button.winfo_height()<=picker.lucide_canvas.winfo_rooty()+picker.lucide_canvas.winfo_height()+1,'Last icon cannot be reached'
                            picker.lucide_canvas.yview_moveto(0)
                        if tab==1:
                            groups=next(w for w in book.pages[1].winfo_children() if isinstance(w,SegmentedNotebook))
                            for group in range(len(groups.pages)):
                                groups.select(group);picker.update()
                            assert all(button._label==emoji and bool(emoji.strip()) for emoji,button,_ in picker._ecells),'Emoji button text was stripped'
                            groups.select(3);picker.update()
                            cv,grid=picker._emoji_grids[3]
                            assert abs((grid.winfo_rootx()+grid.winfo_width()/2)-(cv.winfo_rootx()+cv.winfo_width()/2))<=2,'Emoji grid not centered'
                            capture(picker,output/'emoji-picker.png')
                        if tab==2:
                            picker._select_lucide('package');picker.update()
                            assert picker.ico_path_entry.winfo_ismapped()
                            assert picker.ico_path_entry.get()==picker.ico_var.get()
                            assert picker.ico_path_entry.winfo_rooty()+picker.ico_path_entry.winfo_height()<picker.winfo_rooty()+picker.winfo_height()-50
                            capture(picker,output/'ico-picker.png')
                    picker.destroy()
                    # Native Explorer HDROP message: loading does not execute scripts.
                    import ctypes
                    from ctypes import wintypes as w
                    import struct
                    drag=source/'拖拽示例.py';drag.write_text('raise RuntimeError("must never execute during load")',encoding='utf-8')
                    payload=struct.pack('<IiiII',20,0,0,0,1)+(str(drag)+'\0\0').encode('utf-16-le')
                    kernel=ctypes.WinDLL('kernel32');user=ctypes.WinDLL('user32')
                    kernel.GlobalAlloc.argtypes=[w.UINT,ctypes.c_size_t];kernel.GlobalAlloc.restype=w.HANDLE
                    kernel.GlobalLock.argtypes=[w.HANDLE];kernel.GlobalLock.restype=ctypes.c_void_p
                    kernel.GlobalUnlock.argtypes=[w.HANDLE]
                    handle=kernel.GlobalAlloc(0x42,len(payload));pointer=kernel.GlobalLock(handle)
                    ctypes.memmove(pointer,payload,len(payload));kernel.GlobalUnlock(handle)
                    user.SendMessageW.argtypes=[w.HWND,w.UINT,w.WPARAM,w.LPARAM];user.SendMessageW.restype=ctypes.c_ssize_t
                    user.SendMessageW(window._file_drop.handle,0x233,handle,0);window.update()
                    assert window.path_var.get()==str(drag) and window.label_var.get()==drag.stem,'Native file drop failed'
                    with patch.object(window,'_batch_load') as batch_route:
                        window._on_dropped([str(drag),str(source/'file_list.py')])
                        batch_route.assert_called_once()
                    # Per-row name, icon, targets and enabled state commit independently.
                    from batch_dialog import BatchLoadDialog
                    batch_a=source/'批量A.py';batch_b=source/'批量B.pyw'
                    batch_a.write_text('raise RuntimeError("never execute")',encoding='utf-8');batch_b.write_text('pass',encoding='utf-8')
                    batch=BatchLoadDialog(window,[str(batch_a),str(batch_b)],['文件'],True,namespace['IconPickerDialog'],window._commit_batch)
                    batch.rows[0]['name'].set('批量自定义 A');batch.rows[0]['emoji']='♫'
                    batch.rows[1]['name'].set('批量自定义 B');batch.rows[1]['enabled'].set(False)
                    batch.rows[1]['ico_path']=namespace['persistent_lucide_icon']('folder')
                    for target,var in batch.rows[1]['targets'].items():var.set(target=='桌面空白')
                    capture(batch,output/'batch-editor.png');batch._submit();window.update()
                    assert all(row['done'] for row in batch.rows)
                    assert window.entries[-1]['label']=='批量自定义 B' and not window.entries[-1]['enabled']
                    assert window.entries[-1]['targets']==['桌面空白'] and window.entries[-2]['emoji']=='♫'
                    batch.destroy()
                    recycled=root/'fake-recycle';recycled.mkdir()
                    def fake_recycle(folder):
                        assert folder.resolve()==window.library.root.resolve()
                        folder.rename(recycled/folder.name)
                    managed_ids=[e['managed_id'] for e in window.entries if e.get('storage')=='managed']
                    remaining_count=sum(e.get('storage')!='managed' for e in window.entries)
                    orphan=window.library.root/'unregistered';orphan.mkdir();(orphan/'old.txt').write_text('leftover')
                    # External selection must not limit the whole-library clear.
                    window.tree.selection_set(window.tree.get_children()[1])
                    with patch.dict(namespace,APP_DIR=root,recycle_folder=fake_recycle),patch('tkinter.messagebox.askyesno',return_value=False) as confirm:
                        window._clear_managed();assert window.library.root.exists();confirm.assert_called_once()
                    with patch.dict(namespace,APP_DIR=root,recycle_folder=fake_recycle),patch('tkinter.messagebox.askyesno',return_value=True) as confirm:
                        window._clear_managed();confirm.assert_called_once()
                    assert len(window.entries)==remaining_count and not window.library.root.exists()
                    assert all((recycled/'pymenu_scripts'/identifier).is_dir() for identifier in managed_ids)
                    assert (recycled/'pymenu_scripts'/managed_ids[0]/'template.odt').is_file()
                    assert (recycled/'pymenu_scripts/unregistered/old.txt').is_file()
                    assert list((root/'pymenu_backups').glob('*.json')),'Cleanup configuration backup missing'
                    with patch('tkinter.messagebox.showinfo') as empty,patch('tkinter.messagebox.askyesno') as confirm:
                        window._clear_managed();empty.assert_called_once();confirm.assert_not_called()
                    import appearance
                    window.path_var.set('尚未注册的脚本.py');window.label_var.set('未完成的名称')
                    window.tree.selection_set(window.tree.get_children()[:2]);window.update()
                    selected_count=len(window.tree.selection())
                    original_tree=window.tree;original_rows=window.tree.get_children()
                    wheel_binding=window.bind('<MouseWheel>')
                    with patch.dict(namespace,save_config=Mock(side_effect=AssertionError('Theme must not write script config')),
                                    check_registry_exists=Mock(side_effect=AssertionError('Theme must not scan registry'))),patch.object(window,'_build_ui',side_effect=AssertionError('Theme must not rebuild controls')):
                        window._toggle_theme();window.update()
                    assert window.tree is original_tree and window.tree.get_children()==original_rows
                    assert window.bind('<MouseWheel>')==wheel_binding
                    assert appearance.MODE=='light'
                    if getattr(window,'_settings_future',None):window._settings_future.result()
                    assert namespace['load_settings']()['theme']=='light'
                    assert window.path_var.get()=='尚未注册的脚本.py' and window.label_var.get()=='未完成的名称'
                    assert len(window.tree.selection())==selected_count
                    assert window.cget('bg')=='#f0f2f8'
                    assert window.library_description.winfo_x()>=0
                    import subprocess,sys
                    restart_code=("from pathlib import Path\nimport sys\n"+f"sys.path.insert(0,{str(SRC)!r})\n"+"import pymenu_manager as app\nimport appearance\n"
                        +f"app.SETTINGS_FILE=Path({str(namespace['SETTINGS_FILE'])!r})\n"
                        +f"app.CONFIG_FILE=Path({str(root/'restart-config.json')!r})\n"
                        +"window=app.PyMenuManager()\nwindow.update()\nassert appearance.MODE=='light'\nassert window.cget('bg')=='#f0f2f8'\nwindow.destroy()\n")
                    restart=subprocess.run([sys.executable,'-c',restart_code],capture_output=True,timeout=15)
                    assert restart.returncode==0,restart.stderr.decode(errors='replace')
                    capture(window,output/'main-light.png')
                    light_about=namespace['show_about'](window);light_about.book.select(2);light_about.update()
                    capture(light_about,output/'about-architecture-light.png');light_about.destroy()
                    light_settings=namespace['SettingsDialog'](window,window.settings,lambda:None);light_settings.update()
                    capture(light_settings,output/'settings-light.png');light_settings.destroy()
                    picker=namespace['IconPickerDialog'](window);picker.update()
                    capture(picker,output/'lucide-picker-light.png');picker.destroy()
                    row=window.tree.get_children()[1];box=window.tree.bbox(row)
                    window._context_menu(SimpleNamespace(y=box[1]+15,x_root=window.winfo_rootx()+850,y_root=window.winfo_rooty()+330))
                    capture(window,output/'context-menu-light.png',elevate=False);window._popup.destroy()
                    window._toggle_theme();window.update()
                    if getattr(window,'_settings_future',None):window._settings_future.result()
                    assert appearance.MODE=='dark' and namespace['load_settings']()['theme']=='dark'
                    assert window.path_var.get()=='尚未注册的脚本.py' and len(window.tree.selection())==selected_count
                    assert window.main_area.cget('bg')=='#0f0f17'
                    assert window.tree is original_tree
                    capture(window,output/'main-roundtrip.png')
                    for mode in ('light','dark'):window._apply_theme(mode,persist=False);window.update()
                    image_count=len(window.tk.call('image','names'))
                    for mode in ('light','dark')*5:window._apply_theme(mode,persist=False);window.update()
                    assert len(window.tk.call('image','names'))<=image_count+2
                    assert window.bind('<MouseWheel>')==wheel_binding and window.tree is original_tree
                    settings=namespace['SettingsDialog'](window,window.settings,window._on_settings_changed)
                    settings.theme_buttons['system'].invoke()
                    with patch.object(appearance,'resolve_mode',return_value='light'):
                        settings.apply_theme_button.invoke();window.update()
                        assert appearance.MODE=='light' and namespace['load_settings']()['theme']=='system'
                    window._apply_theme('dark');window.update()
                    window.update()
                    assert not callback_errors,callback_errors
                    (output/'checks.json').write_text(json.dumps({'disabled_add':True,'embedded_move':True,'resources':True,
                        'disable_preserves_files':True,'edit_preserves_disabled_state':True,'lucide_persistent_ico':True,
                        'checkbox_multi_select':True,'filtered_select_all':True,'target_colors':True,'per_script_icons':True,
                        'compact_footer_and_inline_shield':True,'settings_child_wheel':True,'stable_tab_geometry':True,
                        'selected_category_colors_preserved':True,'no_implicit_menu_icon':True,'styled_odt_fields_recognized':True,'hover_tooltip':True,
                        'emoji_labels_not_stripped':True,'custom_ico_path_pinned':True,'footer_inside_right_pane':True,'heading_cell_anchors_match':True,
                        'about_full_paths_architecture_and_license':True,
                        'light_and_dark_roundtrip_preserves_form_and_selection':True,'theme_saved_to_settings':True,
                        'native_popup_positions_positive_and_negative_monitors':True,
                        'theme_restored_in_new_process':True,'system_mode_settings_apply':True,
                        'emoji_grid_centered':True,'native_hdrop_load':True,'batch_editor_per_script_fields':True,'whole_library_cleanup_and_backup':True,'empty_library_notice':True,'settings_first_map_at_final_size':True,
                        'theme_keeps_widgets_rows_and_wheel_bindings':True,'theme_no_script_config_write_or_registry_scan':True,
                        'repeated_theme_images_bounded':True,'tk_callback_errors':callback_errors},indent=2),encoding='utf-8')
                finally:window.destroy()


def capture(widget,path,elevate=True):
    from PIL import ImageGrab
    if elevate:widget.attributes('-topmost',True);widget.lift()
    widget.update()
    ready=tk.BooleanVar(widget,False);widget.after(250,lambda:ready.set(True));widget.wait_variable(ready)
    x,y=widget.winfo_rootx(),widget.winfo_rooty();w,h=widget.winfo_width(),widget.winfo_height()
    ImageGrab.grab(bbox=(x,y,x+w,y+h)).save(path)
    if elevate:widget.attributes('-topmost',False)


if __name__=='__main__':
    import pymenu_manager as app
    run_preview(app.__dict__,SECURITY/'ui-preview-4.4.0')
