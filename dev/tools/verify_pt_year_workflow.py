"""Isolated settings workflow: auto discovery, cancellation, preview and backups."""
from project_paths import ROOT,SECURITY,VERSION
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import json
import tempfile
import time
import tkinter as tk
import zipfile
import pymenu_manager as app


def wait_scan(dialog):
    deadline=time.monotonic()+10
    while dialog._scan_task.job is not None:
        if time.monotonic()>deadline:raise AssertionError('Directory check did not finish')
        ready=tk.BooleanVar(dialog,False)
        dialog.after(20,lambda:ready.set(True));dialog.wait_variable(ready)
    dialog.update_idletasks()


def verify(parent):
    with tempfile.TemporaryDirectory(dir=Path(tempfile.gettempdir()).resolve()) as temporary:
        base=Path(temporary);folder=base/'scripts';folder.mkdir()
        first=folder/'普通工具.py';first.write_text("raise RuntimeError('never execute')\nx='_PT2024 _PT2025 _PT2030'\n",encoding='utf-8')
        second=folder/'界面.pyw';second.write_bytes('名称="_PT2023"'.encode('gbk'))
        untouched=folder/'plain.py';untouched.write_text('year=2024\n')
        with zipfile.ZipFile(folder/'template.odt','w') as archive:
            archive.writestr('content.xml','<doc><p>工程整理人：张三</p><p>工程复查人：李四</p></doc>')
        errors=[];settings=dict(app.DEFAULT_SETTINGS,scripts_dir=str(folder))
        with patch.object(app,'SETTINGS_FILE',base/'settings.json'),patch.object(app,'text_blocks',wraps=app.text_blocks) as parse:
            dialog=app.SettingsDialog(parent,settings,lambda:None)
            dialog.report_callback_exception=lambda *args:errors.append(str(args))
            try:
                wait_scan(dialog)
                assert dialog.detected_prep=='张三' and dialog.detected_review=='李四'
                assert parse.call_count==1,'Template XML was parsed repeatedly'
                assert len(dialog.scan_result['pt_scripts'])==2
                extra=folder/'added_after_scan.py';extra.write_text("x='_PT2020'")
                original={path:path.read_bytes() for path in (first,second,untouched,extra)}
                previews=[];confirm=False
                def preview(owner,title,changes,warning):
                    previews.append(changes)
                    return SimpleNamespace(confirmed=confirm,do_backup=SimpleNamespace(get=lambda:True))
                dialog.pt_year_var.set('2030')
                with patch.object(app,'ConfirmReplaceDialog',side_effect=preview),patch.object(dialog,'wait_window'):
                    dialog._apply_pt_year();wait_scan(dialog)
                    assert len(previews[0])==3,'New arbitrary-name script was omitted'
                    assert all(path.read_bytes()==data for path,data in original.items()),'Cancel changed files'
                    confirm=True;dialog._apply_pt_year();wait_scan(dialog)
                assert "_PT2030 _PT2030 _PT2030" in first.read_text(encoding='utf-8')
                assert second.read_bytes()=='名称="_PT2030"'.encode('gbk')
                assert extra.read_text()=="x='_PT2030'"
                assert untouched.read_bytes()==original[untouched]
                assert len(list(folder.glob('*.bak_*')))==3
                assert not errors,errors
            finally:dialog.destroy()
        # A pending read can be canceled by closing the settings window.
        with patch.object(app,'SETTINGS_FILE',base/'settings.json'):
            pending=app.SettingsDialog(parent,dict(app.DEFAULT_SETTINGS),lambda:None)
            pending.dir_var.set(str(folder))
            def slow(cancel):
                cancel.wait(1)
                return {}
            pending._scan_task.start(slow,lambda result:errors.append('Cancelled callback ran'),lambda error:errors.append(str(error)))
            stop=pending._scan_task.stop;pending.destroy();parent.update()
            assert stop.is_set() and not errors,errors
    return {'arbitrary_py_and_pyw':True,'discovery_without_manual_scan':True,'multiple_years_unified':True,
            'preview_cancel_preserves_files':True,'backup_and_encoding_preserved':True,
            'template_parsed_once':True,'pending_scan_cancelled_on_close':True,'tk_errors':errors}


if __name__=='__main__':
    root=tk.Tk();root.withdraw()
    try:
        result=verify(root)
        (SECURITY/f'pt-year-workflow-{VERSION}.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
        print(json.dumps(result))
    finally:root.destroy()
