"""Mac UI branch simulation on the current host; never a claim of native QA."""
from project_paths import ROOT,SRC,SECURITY
from pathlib import Path
import json
import sys
import tempfile
from unittest.mock import patch
import platform_bridge


def main():
    platform_bridge.IS_MAC=True;platform_bridge.IS_WINDOWS=False
    import pymenu_manager as app
    from mac_services import MacServices
    from ui_preview import capture
    output=SECURITY/'mac-ui-simulation-4.4.0';output.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='pymenu-mac-ui-') as directory:
        base=Path(directory);service=MacServices(base/'Services')
        overrides=dict(APP_DIR=base,CONFIG_FILE=base/'config.json',SETTINGS_FILE=base/'settings.json',
                       ICON_DIR=base/'icons',LIBRARY_DIR=base/'library',MacServices=lambda:service,
                       refresh_services=lambda:None)
        with patch.multiple(app,**overrides):
            window=app.PyMenuManager();errors=[]
            window.report_callback_exception=lambda *args:errors.append(str(args))
            try:
                script=base/'处理文件.py';script.write_text('raise RuntimeError("never execute while loading")',encoding='utf-8')
                window.tk.call('::tk::mac::OpenDocument',str(script));window.update()
                assert window.path_var.get()==str(script)
                assert not window.chk_bg.get() and not window.chk_desk.get()
                window.chk_folder.set(True);window._add_entry();window.update()
                assert len(window.entries)==1 and service.exists(window.entries[0])
                assert '文件夹空白' not in window.cat_buttons and '桌面空白' not in window.cat_buttons
                capture(window,output/'main-dark.png')
                row=window.tree.get_children()[0];window.tree.selection_set(row);window._disable();window.update()
                assert not service.exists(window.entries[0]) and script.exists()
                window.tree.selection_set(window.tree.get_children()[0]);window._enable();window.update()
                assert service.exists(window.entries[0])
                settings=app.SettingsDialog(window,window.settings,lambda:None);settings.update()
                assert hasattr(settings,'python_var');capture(settings,output/'settings.png');settings.destroy()
                about=app.show_about(window);about.book.select(2);about.update()
                assert 'HKEY_CLASSES_ROOT' not in about.runtime_text
                capture(about,output/'about.png');about.destroy()
                window._apply_theme('light',persist=False);window.update();capture(window,output/'main-light.png')
                assert not errors,errors
            finally:window.destroy()
    report={'host':sys.platform,'target_ui':'macOS','simulation':True,'native_mac_validation':False,
            'dock_event_callback':True,'register_disable_enable':True,'only_supported_targets':True,
            'interpreter_setting_visible':True,'tk_errors':errors}
    (output/'checks.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report))


if __name__=='__main__':main()
