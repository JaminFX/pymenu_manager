import json
from pathlib import Path
import plistlib
import shlex
import sys
import tempfile
import unittest
from unittest.mock import patch
from mac_services import MacServices,workflow_documents,OWNER
from security_core import validate_entry,make_key


class MacServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.script=self.root/"my script's; $(touch bad).py"
        self.script.write_text('# not executed by registration\n',encoding='utf-8')
        self.entry=validate_entry(dict(path=str(self.script),label='自定义菜单 / 工具',emoji='♫',targets=['文件','文件夹']))
        self.service=MacServices(self.root/'Services')

    def install(self):
        self.assertTrue(self.service.install(self.entry,sys.executable)[0])
        return self.service.path(self.entry)

    def test_plists_and_argument_contract(self):
        docs=workflow_documents(self.entry,sys.executable)
        info=plistlib.loads(docs['Info.plist']);flow=plistlib.loads(docs['document.wflow'])
        action=flow['actions'][0]['action'];parameters=action['ActionParameters']
        self.assertEqual(info['NSServices'][0]['NSMenuItem']['default'],'♫ 自定义菜单 / 工具')
        self.assertEqual(info['NSServices'][0]['NSSendFileTypes'],['public.item'])
        self.assertEqual(parameters['inputMethod'],1)
        self.assertEqual(parameters['shell'],'/bin/bash')
        self.assertIn(shlex.quote(str(self.script))+' "$item"',parameters['COMMAND_STRING'])
        self.assertIn('for item in "$@"',parameters['COMMAND_STRING'])

    def test_file_and_folder_filters(self):
        for targets,uti in [(['文件'],'public.data'),(['文件夹'],'public.directory')]:
            docs=workflow_documents(dict(self.entry,targets=targets),sys.executable)
            self.assertEqual(plistlib.loads(docs['Info.plist'])['NSServices'][0]['NSSendFileTypes'],[uti])

    def test_unsupported_blank_targets_fail_before_write(self):
        for target in ['文件夹空白','桌面空白']:
            with self.assertRaises(ValueError):self.service.install(dict(self.entry,targets=[target]),sys.executable)
        self.assertFalse(self.service.root.exists())

    def test_missing_python_does_not_register(self):
        with self.assertRaises(ValueError):self.service.install(self.entry,str(self.root/'python3'))
        self.assertFalse(self.service.root.exists())

    def test_install_disable_reinstall_preserves_script(self):
        path=self.install();self.assertTrue(self.service.exists(self.entry))
        self.assertEqual(self.service.remove(self.entry),(True,''));self.assertFalse(path.exists())
        self.assertTrue(self.script.exists());self.install();self.assertTrue(self.service.exists(self.entry))

    def test_update_same_id_changes_label_without_duplicate(self):
        path=self.install();self.entry['label']='更新后的名称'
        self.install()
        self.assertEqual(list(self.service.root.glob('*.workflow')),[path])
        self.assertEqual(plistlib.loads((path/'Contents/Info.plist').read_bytes())['NSServices'][0]['NSMenuItem']['default'],'♫ 更新后的名称')

    def test_foreign_or_extra_files_are_never_removed(self):
        path=self.install();extra=path/'personal.txt';extra.write_text('keep')
        with self.assertRaises(ValueError):self.service.remove(self.entry)
        self.assertEqual(extra.read_text(),'keep');self.assertTrue(self.script.exists())

    def test_foreign_marker_cannot_be_overwritten(self):
        path=self.install();marker=path/'Contents/pymenu.json'
        marker.write_text(json.dumps(dict(owner='other',schema=1,key=self.entry['reg_key'])))
        old=(path/'Contents/document.wflow').read_bytes()
        with self.assertRaises(ValueError):self.install()
        self.assertEqual((path/'Contents/document.wflow').read_bytes(),old)

    def test_stage_write_failure_preserves_registered_action(self):
        path=self.install();before=(path/'Contents/document.wflow').read_bytes()
        with patch('mac_services.atomic_write',side_effect=OSError('disk full')):
            with self.assertRaises(OSError):self.install()
        self.assertEqual((path/'Contents/document.wflow').read_bytes(),before)
        self.assertEqual(list(self.service.root.iterdir()),[path])

    def test_key_traversal_cannot_escape_services(self):
        for key in ['../outside','PyMenu_x/../../outside','PyMenu_x\\other']:
            with self.assertRaises(ValueError):self.service.path(dict(self.entry,reg_key=key))

    def test_check_is_readonly_for_absent_actions(self):
        self.entry['reg_key']=make_key(self.entry['path'])
        self.assertFalse(self.service.exists(self.entry));self.assertFalse(self.service.root.exists())


if __name__=='__main__':unittest.main()
