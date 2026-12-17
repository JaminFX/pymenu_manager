"""macOS-only Automator and script-argument integration using temporary fixtures."""
from project_paths import ROOT,SECURITY
from pathlib import Path
import json
import re
import plistlib
import subprocess
import sys
import tempfile
from mac_services import MacServices
from security_core import validate_entry
from platform_bridge import FileDrop


def main():
    if sys.platform!='darwin':raise SystemExit('Native verification requires macOS')
    import tkinter as tk
    window=tk.Tk();window.withdraw();received=[];errors=[]
    try:
        from tkinterdnd2 import TkinterDnD
        print('Native TkDnD runtime:',window.tk.call('info','patchlevel'),window.tk.call('package','require','Tk'),flush=True)
        TkinterDnD._require(window)  # Retain native loader error details in CI.
        drop=FileDrop(window,received.append,errors.append);drop.enable_window()
        assert drop.window_enabled and not errors,getattr(drop,'window_error',errors)
        payload=window.tk.call('list','/tmp/中文 tool.py',"/tmp/quote's.py")
        drop.receive_window_data(payload);window.update()
        assert received==[['/tmp/中文 tool.py',"/tmp/quote's.py"]]
        from pymenu_theme import install_scrolling,Tooltip
        canvas=tk.Canvas(window,width=220,height=100,scrollregion=(0,0,220,3000))
        canvas.pack();child=tk.Frame(canvas);label=tk.Label(child,text='Native touchpad test');label.pack()
        canvas.create_window(0,0,window=child,anchor='nw')
        window.deiconify();window.update();install_scrolling(window)
        def settle_scroll():
            done=tk.BooleanVar(window,value=False)
            window.after(40,lambda:done.set(True))
            window.wait_variable(done)
            window.update_idletasks()
        before=canvas.yview()[0];label.event_generate('<TouchpadScroll>',delta=(-3)&0xffff);settle_scroll()
        assert canvas.yview()[0]>before,'TouchpadScroll did not reach the canvas'
        before=canvas.yview()[0];canvas.event_generate('<TouchpadScroll>',delta=3);settle_scroll()
        assert canvas.yview()[0]<before,'Positive device delta must scroll upward'
        before=canvas.yview()[0];canvas.event_generate('<TouchpadScroll>',delta=(4<<16));settle_scroll()
        assert canvas.yview()[0]==before,'Horizontal touchpad event scrolled vertically'
        tip=Tooltip(label,'Native solid tooltip');tip.current='Native solid tooltip';tip.x=20;tip.y=30;tip.show()
        assert not tip.popup.wm_attributes('-transparent')
        from appearance import color
        assert tip.popup.cget('bg')==color('#303044')
        label.event_generate('<TouchpadScroll>',delta=(-1)&0xffff);settle_scroll()
        assert tip.popup is None,'Scrolling must hide the row tooltip'
        from verify_icon_picker import verify
        picker_layout=verify(window)
        from pymenu_theme import PopupMenu,INPUT
        popup=PopupMenu(window,[('编辑菜单','edit',lambda:None,True,False),
                                ('已禁用','folder',lambda:None,False,False)],40,40)
        try:
            window.update()
            assert not popup.wm_attributes('-transparent'),'Menu still uses Aqua transparency'
            assert type(popup.panel) is tk.Frame,'Menu still has a transparent rounded canvas'
            assert popup.cget('bg')==color(INPUT)==popup.panel.cget('bg')
        finally:
            if popup.winfo_exists():popup.destroy()
        from verify_pt_year_workflow import verify as verify_years
        pt_year_workflow=verify_years(window)
    finally:window.destroy()
    temp=Path(tempfile.gettempdir()).resolve()
    with tempfile.TemporaryDirectory(prefix='pymenu-native-',dir=temp) as folder:
        base=Path(folder);script=base/"script's tool.py"
        script.write_text("import json,sys\nfrom pathlib import Path\np=Path(__file__).with_name('received.jsonl')\nwith p.open('a',encoding='utf-8') as f:f.write(json.dumps(sys.argv[1:],ensure_ascii=False)+'\\n')\n",encoding='utf-8')
        a=base/"input's file.txt";b=base/'中文 $(touch not-executed).txt';a.write_text('a');b.write_text('b')
        entry=validate_entry(dict(path=str(script),label='Temporary PyMenu validation',targets=['文件']))
        backend=MacServices(base/'Services');backend.install(entry,sys.executable);workflow=backend.path(entry)
        for filename in ['Info.plist','document.wflow']:
            subprocess.run(['/usr/bin/plutil','-lint',str(workflow/'Contents'/filename)],check=True)
        command=plistlib.loads((workflow/'Contents/document.wflow').read_bytes())['actions'][0]['action']['ActionParameters']['COMMAND_STRING']
        subprocess.run(['/bin/bash','-c',command,'pymenu-validation',str(a),str(b)],check=True,timeout=30)
        received=base/'received.jsonl'
        values=[json.loads(line) for line in received.read_text(encoding='utf-8').splitlines()]
        assert values==[[str(a)],[str(b)]],values
        received.write_text('',encoding='utf-8')
        result=subprocess.run(['/usr/bin/automator','-i',str(a),str(workflow)],capture_output=True,text=True,timeout=90)
        assert result.returncode==0,result.stdout+'\n'+result.stderr
        assert json.loads(received.read_text(encoding='utf-8').strip())==[str(a)]
        assert not (base/'not-executed').exists()
        backend.remove(entry);assert not workflow.exists() and script.exists()
    SECURITY.mkdir(parents=True,exist_ok=True)
    report={'platform':sys.platform,'machine':__import__('platform').machine(),'plist_lint':True,
            'quoted_and_multiple_arguments':True,'automator_workflow_execution':True,
            'disable_preserves_script':True,'native_drop_library_loaded':True,'window_drop_callback':True,
            'touchpad_vertical_dispatch':True,'touchpad_direction':True,
            'horizontal_gesture_isolation':True,'solid_tooltip_surface':True,'scroll_hides_tooltip':True,
            'icon_picker_layout':picker_layout,
            'pt_year_workflow':pt_year_workflow,
            'opaque_context_menu_surface':True,
            'python':sys.version,'openssl':__import__('ssl').OPENSSL_VERSION,
            'expat':__import__('pyexpat').EXPAT_VERSION,'tcl':tk.TclVersion,'tk':tk.TkVersion,
            'physical_drag_manual_qa':'pending','finder_right_click_manual_qa':'pending'}
    version=re.search(r'VERSION = "v([0-9.]+)"',(ROOT/'src/pymenu_manager.py').read_text(encoding='utf-8')).group(1)
    report['version']=version
    (SECURITY/f'mac-native-{version}.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report))


if __name__=='__main__':main()
