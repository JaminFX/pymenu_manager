"""Recycle only an owned UUID fixture, then verify its recoverable Shell item."""
from pathlib import Path
import json
import subprocess
import sys
import uuid

from project_paths import ROOT,SRC,DEV,ENV,BUILD,SECURITY

from windows_files import recycle_folder


def main():
    base=(ROOT/'dev/build/recycle-validation').resolve()
    base.mkdir(parents=True,exist_ok=True)
    fixture=base/('pymenu-recycle-test-'+uuid.uuid4().hex)
    assert fixture.resolve().is_relative_to(base) and not fixture.exists()
    fixture.mkdir();(fixture/'never-executed.py').write_text('# owned test fixture\n',encoding='utf-8')
    (fixture/'resources').mkdir();(fixture/'resources/marker.txt').write_text('recoverable fixture',encoding='utf-8')
    recycle_folder(fixture)
    assert not fixture.exists()
    # Search by the unique fixture name; do not read or change other Bin items.
    script="""
param([string]$FixtureName,[string]$FixtureParent)
$shell=New-Object -ComObject Shell.Application
$matches=@($shell.Namespace(10).Items() | Where-Object { $_.Name -eq $FixtureName -and $_.ExtendedProperty('System.Recycle.DeletedFrom') -eq $FixtureParent })
if ($matches.Count -ne 1) { throw 'Owned fixture was not found in Recycle Bin' }
$matches[0].InvokeVerb('undelete')
"""
    verifier=base/'restore-owned-fixture.ps1';verifier.write_text(script,encoding='utf-8-sig')
    result=subprocess.run(['powershell','-NoProfile','-ExecutionPolicy','Bypass','-File',str(verifier),fixture.name,str(base)],capture_output=True,text=True,timeout=30)
    if result.returncode:raise RuntimeError(result.stderr)
    import time
    deadline=time.monotonic()+10
    while not (fixture/'resources/marker.txt').exists() and time.monotonic()<deadline:time.sleep(.1)
    assert (fixture/'resources/marker.txt').read_text(encoding='utf-8')=='recoverable fixture'
    report={'native_recycle':True,'found_owned_item_in_recycle_bin':True,'restored_with_resources':True,'fixture':str(fixture)}
    (ROOT/'dev/security/recycle-validation-4.4.0.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False))


if __name__=='__main__':main()
