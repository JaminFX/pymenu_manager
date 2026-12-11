"""Owned Finder Quick Actions. Pure plist generation is testable on any OS."""
from pathlib import Path
import json
import plistlib
import shlex
import tempfile
import uuid
from security_core import validate_entry,registry_key,make_key,plain_path,atomic_write,read_json

OWNER='com.jaminfx.pymenu-manager'
SUPPORTED_TARGETS=('文件','文件夹')
GENERATED={'Info.plist','document.wflow','pymenu.json'}


def workflow_documents(entry,python_exe):
    entry=validate_entry(entry,must_exist=True)
    if any(t not in SUPPORTED_TARGETS for t in entry['targets']):
        raise ValueError('Finder 快速操作只支持选中文件或文件夹；不支持空白处菜单')
    python=Path(python_exe)
    if not python.is_absolute() or not python.is_file():raise ValueError('请在设置中选择已安装的 Python 3 解释器')
    key=registry_key(entry.get('reg_key') or make_key(entry['path']))
    files='文件' in entry['targets'];folders='文件夹' in entry['targets']
    checks=[]
    if files:checks.append('[ -f "$item" ]')
    if folders:checks.append('[ -d "$item" ]')
    # Pass one item per invocation, matching the existing Windows %1 contract.
    command=('set -eu\ncd '+shlex.quote(str(Path(entry['path']).parent))+'\nfor item in "$@"; do\n  if '+ ' || '.join(checks)+'; then\n    '+
             shlex.quote(str(python))+' '+shlex.quote(entry['path'])+' "$item"\n  fi\ndone\n')
    item_types=['public.item'] if files and folders else ['public.data' if files else 'public.directory']
    display=(entry['emoji']+' '+entry['label']).strip()
    info={'CFBundleIdentifier':OWNER+'.service.'+key.replace('_','-').lower(),'CFBundleName':display,'CFBundleVersion':'1',
          'NSServices':[{'NSMenuItem':{'default':display},'NSMessage':'runWorkflowAsService',
                         'NSSendFileTypes':item_types,'NSSendTypes':['NSFilenamesPboardType'],
                         'NSRequiredContext':{'NSApplicationIdentifier':'com.apple.finder'}}]}
    action={'AMAccepts':{'Container':'List','Optional':False,'Types':['com.apple.cocoa.string']},
            'AMProvides':{'Container':'List','Types':['com.apple.cocoa.string']},
            'AMActionVersion':'2.0.3','AMApplication':['Automator'],
            'ActionBundlePath':'/System/Library/Automator/Run Shell Script.action',
            'ActionName':'Run Shell Script','BundleIdentifier':'com.apple.RunShellScript',
            'Class Name':'RunShellScriptAction','UUID':str(uuid.uuid4()).upper(),
            'InputUUID':str(uuid.uuid4()).upper(),'OutputUUID':str(uuid.uuid4()).upper(),
            'AMParameterProperties':{k:{} for k in ('COMMAND_STRING','CheckedForUserDefaultShell','inputMethod','shell','source')},
            'ActionParameters':{'COMMAND_STRING':command,'CheckedForUserDefaultShell':True,
                                'inputMethod':1,'shell':'/bin/bash','source':''}}
    workflow={'AMApplicationBuild':'523','AMApplicationVersion':'2.10','AMDocumentVersion':'2',
              'actions':[{'action':action,'isViewVisible':True}],'connectors':[],
              'workflowMetaData':{'workflowTypeIdentifier':'com.apple.Automator.servicesMenu',
                  'serviceInputTypeIdentifier':'com.apple.Automator.fileSystemObject',
                  'serviceOutputTypeIdentifier':'com.apple.Automator.nothing','serviceProcessesInput':0,
                  'serviceApplicationBundleID':'com.apple.finder',
                  'applicationBundleID':'com.apple.finder','applicationBundleIDs':['com.apple.finder'],
                  'serviceApplicationPath':'/System/Library/CoreServices/Finder.app',
                  'serviceMenuTitle':display}}
    marker={'owner':OWNER,'key':key,'schema':1,'script':entry['path']}
    return {'Info.plist':plistlib.dumps(info),'document.wflow':plistlib.dumps(workflow),
            'pymenu.json':json.dumps(marker,ensure_ascii=False).encode('utf-8')}


class MacServices:
    def __init__(self,root=None):
        self.root=plain_path(root or Path.home()/'Library/Services')

    def path(self,entry):
        key=registry_key(entry.get('reg_key') or make_key(entry['path']))
        return self.root/('PyMenu-'+key+'.workflow')

    def _owned(self,path):
        plain_path(path)
        if not path.exists():return False
        contents=plain_path(path/'Contents')
        marker=read_json(plain_path(contents/'pymenu.json'))
        if not isinstance(marker,dict) or marker.get('schema')!=1 or marker.get('owner')!=OWNER or path.name!='PyMenu-'+registry_key(marker.get('key'))+'.workflow':
            raise ValueError('该快速操作不属于 PyMenu Manager，已拒绝覆盖或删除')
        if set(p.name for p in path.iterdir())!={'Contents'} or set(p.name for p in contents.iterdir())!=GENERATED:
            raise ValueError('快速操作包含额外文件，已保留，请先手动检查')
        for p in contents.iterdir():plain_path(p)
        return True

    def _discard(self,path):
        if not self._owned(path):return
        for name in GENERATED:(path/'Contents'/name).unlink()
        (path/'Contents').rmdir();path.rmdir()

    def install(self,entry,python_exe):
        documents=workflow_documents(entry,python_exe)
        plain_path(self.root);self.root.mkdir(parents=True,exist_ok=True)
        target=self.path(entry)
        exists=self._owned(target)
        # A hidden staging directory is never a registered .workflow.
        stage=Path(tempfile.mkdtemp(prefix='.pymenu-stage-',dir=self.root))
        backup=None
        try:
            (stage/'Contents').mkdir()
            for name,data in documents.items():atomic_write(stage/'Contents'/name,data)
            if exists:
                backup=self.root/('.pymenu-backup-'+uuid.uuid4().hex)
                target.rename(backup)
            try:stage.rename(target)
            except Exception:
                if backup:backup.rename(target)
                raise
            if backup:
                # Our validated three generated files only; no recursive delete.
                for name in GENERATED:(backup/'Contents'/name).unlink()
                (backup/'Contents').rmdir();backup.rmdir()
            entry['reg_key']=registry_key(entry.get('reg_key') or make_key(entry['path']))
            return True,''
        finally:
            if stage.exists():
                for name in GENERATED:
                    p=stage/'Contents'/name
                    if p.exists():p.unlink()
                if (stage/'Contents').exists():(stage/'Contents').rmdir()
                stage.rmdir()

    def remove(self,entry):
        if not entry.get('reg_key'):return True,''
        self._discard(self.path(entry));return True,''

    def exists(self,entry):
        try:return bool(entry.get('reg_key')) and self._owned(self.path(entry))
        except (OSError,ValueError,TypeError):return False
