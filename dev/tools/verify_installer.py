"""Isolated real install -> upgrade -> uninstall; never uses the user's app data."""
from pathlib import Path
import hashlib
import json
import os
import subprocess
import time
import uuid
import winreg
import argparse
import shutil

from project_paths import ROOT,SRC,DEV,ENV,BUILD,SECURITY
VERSION='4.4.0'
KEY=r'Software\Microsoft\Windows\CurrentVersion\Uninstall\{C8C0721D-FCFD-4B51-965A-77CDE71354A8}_is1'


def installed_path(key_name=None):
    for view in (winreg.KEY_WOW64_64KEY,winreg.KEY_WOW64_32KEY):
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,key_name or KEY,0,winreg.KEY_READ|view) as key:
                return Path(winreg.QueryValueEx(key,'InstallLocation')[0]).resolve()
        except FileNotFoundError:pass
    return None


def run(arguments):
    result=subprocess.run([str(a) for a in arguments],timeout=60,capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode!=0:raise RuntimeError(f'Installer command failed: {arguments[0]} (exit {result.returncode})')


def main():
    global KEY
    parser=argparse.ArgumentParser();parser.add_argument('--isolated',action='store_true');args=parser.parse_args()
    public_key=KEY;original_install=installed_path(public_key)
    public_installer=ROOT/'release'/f'PyMenuManager-Setup-v{VERSION}-x64.exe'
    installer=public_installer
    if args.isolated:
        # Only the ID and build-resource paths differ. Never upgrade a user's install.
        fixture_guid=str(uuid.uuid4()).upper()
        KEY=KEY.replace('C8C0721D-FCFD-4B51-965A-77CDE71354A8',fixture_guid)
        stage=ROOT/'dev/build/installer-tests'/uuid.uuid4().hex;stage.mkdir(parents=True)
        script=(ROOT/'dev/installer/pymenu_manager.iss').read_text(encoding='utf-8')
        script=script.replace('C8C0721D-FCFD-4B51-965A-77CDE71354A8',fixture_guid)
        script=script.replace('..\\..\\src\\logo.ico',str(ROOT/'src/logo.ico')).replace('..\\..\\docs\\安装说明.txt',str(ROOT/'docs/安装说明.txt')).replace('vendor\\ChineseSimplified.isl',str(ROOT/'dev/installer/vendor/ChineseSimplified.isl'))
        source=stage/'isolated.iss';source.write_text(script,encoding='utf-8-sig')
        compiler=shutil.which('ISCC.exe') or str(Path(os.environ['ProgramFiles(x86)'])/'Inno Setup 6/ISCC.exe')
        payload=(ROOT/'dev/build/installer/payload-location.txt').read_text(encoding='utf-8').strip()
        subprocess.run([compiler,'/Q',f'/DAppVersion={VERSION}',f'/DPayloadDir={payload}',f'/DReleaseDir={stage}',str(source)],check=True,timeout=120)
        installer=stage/public_installer.name
    if installed_path() is not None:raise RuntimeError('Existing installed application detected; refusing to modify it for testing')
    base=ROOT/'dev/build/installer-tests';base.mkdir(parents=True,exist_ok=True)
    case=base/uuid.uuid4().hex;target=case/'app';target.mkdir(parents=True)
    assert target.resolve().is_relative_to(base.resolve())
    logs=ROOT/'dev/security/installer-validation';logs.mkdir(exist_ok=True)
    group='PyMenu Manager 验证-'+case.name[:8]
    shortcut=Path(os.environ['APPDATA'])/'Microsoft/Windows/Start Menu/Programs'/group/'PyMenu Manager.lnk'
    assert not shortcut.exists()
    fixtures={
        'pymenu_config.json':b'[]',
        'pymenu_settings.json':b'{"theme":"light","scripts_dir":"preserve-this-value"}',
        'pymenu_icons/personal.ico':b'personal-icon-fixture',
        'pymenu_scripts/'+('a'*32)+'/personal.py':b'print("personal fixture, never executed")',
        'pymenu_scripts/'+('a'*32)+'/resource.txt':b'personal-resource-fixture',
    }
    for name,data in fixtures.items():
        path=target/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(data)
    def preserved():
        for name,data in fixtures.items():assert (target/name).read_bytes()==data,name
    common=['/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/SP-','/TASKS=','/NOCLOSEAPPLICATIONS','/NOFORCECLOSEAPPLICATIONS',f'/GROUP={group}']
    result={'version':VERSION,'test_directory':str(target),'personal_fixture_count':len(fixtures),'isolated_app_id':args.isolated}
    try:
        run([installer,*common,f'/DIR={target}',f'/LOG={logs/"install.log"}'])
        expected_default=str(Path(os.environ['LOCALAPPDATA'])/'Programs/PyMenu Manager')
        assert ('DefaultInstallDirectory='+expected_default).casefold() in (logs/'install.log').read_text(encoding='utf-8-sig').casefold()
        result['first_install_default_is_standard']=True
        assert installed_path()==target.resolve()
        assert (target/'PyMenuManager.exe').is_file() and (target/'_internal/assets/startup.png').is_file()
        assert shortcut.is_file(),'Start menu shortcut missing'
        preserved();result['install_preserves_data']=True;result['start_menu_shortcut']=True
        run([target/'PyMenuManager.exe','--smoke-test']);result['installed_gui_smoke']=True
        # Only alter this test's registration to reproduce the broken release.
        assert installed_path()==target.resolve()
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,KEY,0,winreg.KEY_SET_VALUE|winreg.KEY_WOW64_64KEY) as key:
            winreg.SetValueEx(key,'DisplayVersion',0,winreg.REG_SZ,'4.3.7')
        run([installer,*common,f'/DIR={target}',f'/LOG={logs/"legacy-default.log"}'])
        assert ('DefaultInstallDirectory='+expected_default).casefold() in (logs/'legacy-default.log').read_text(encoding='utf-8-sig').casefold()
        preserved();result['broken_4_3_7_default_reset']=True
        # Upgrade without /DIR must reuse the registered installation directory.
        run([installer,*common,f'/LOG={logs/"upgrade.log"}'])
        assert installed_path()==target.resolve();preserved()
        result['upgrade_reuses_directory']=True;result['upgrade_preserves_data']=True
    finally:
        uninstaller=target/'unins000.exe'
        if uninstaller.is_file():
            assert target.resolve().is_relative_to(base.resolve())
            assert installed_path() in (None,target.resolve())
            run([uninstaller,'/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART',f'/LOG={logs/"uninstall.log"}'])
            deadline=time.monotonic()+10
            while (target/'PyMenuManager.exe').exists() and time.monotonic()<deadline:time.sleep(.1)
    preserved()
    assert not (target/'PyMenuManager.exe').exists(),'Uninstall left installed program'
    assert installed_path() is None,'Uninstall registration remains'
    assert not shortcut.exists(),'Test shortcut remains'
    result['uninstall_preserves_data']=True;result['uninstall_removes_program_and_shortcut']=True
    assert installed_path(public_key)==original_install,'User installation registration changed'
    result['existing_installation_registration_preserved']=True
    result['installer_sha256']=hashlib.sha256(public_installer.read_bytes()).hexdigest()
    (ROOT/'dev/security/installer-validation-4.4.0.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k!='test_directory'},ensure_ascii=False))


if __name__=='__main__':main()
