import sys
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, MagicMock
import zipfile
import security_core as sec
import os
import subprocess
import pymenu_manager as app


class SecurityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.script = self.root / '脚本.py'
        self.script.write_text('value = "_PT2026"', encoding='utf-8')
        self.entry = {'path': str(self.script), 'label': '工具', 'reg_key': 'PyMenu_old'}

    def odt(self, method=zipfile.ZIP_DEFLATED):
        path = self.root / 'template.odt'
        with zipfile.ZipFile(path, 'w') as z:
            z.writestr('mimetype', 'application/vnd.oasis.opendocument.text', compress_type=zipfile.ZIP_STORED)
            z.writestr('content.xml', '<doc>工程整理人：张三</doc>', compress_type=method)
        return path

    def test_registry_scope(self):
        for key in ('', 'other', 'PyMenu_x\\command', '..', 'PyMenu_x/command'):
            with self.subTest(key=key), self.assertRaises(ValueError):
                sec.registry_key(key)

    @unittest.skipUnless(sys.platform=='win32','Windows-specific API')
    def test_registry_rejects_before_write(self):
        fake = MagicMock()
        with patch.object(app, 'winreg', fake):
            bad = dict(self.entry, reg_key='PyMenu_x\\command')
            self.assertFalse(app.add_to_registry(bad)[0])
            self.assertFalse(app.remove_from_registry(bad)[0])
            fake.CreateKeyEx.assert_not_called()
            fake.OpenKey.assert_not_called()

    @unittest.skipUnless(sys.platform=='win32','Windows-specific API')
    def test_valid_registry_command(self):
        fake = MagicMock()
        with patch.object(app, 'winreg', fake):
            self.assertTrue(app.add_to_registry(dict(self.entry))[0])
            commands = [c.args[-1] for c in fake.SetValueEx.call_args_list if '%1' in str(c.args[-1])]
            self.assertTrue(commands)
            self.assertIn('"' + str(self.script) + '"', commands[0])

    def test_duplicate_stems_have_different_keys(self):
        self.assertNotEqual(sec.make_key(self.root / 'a/tool.py'), sec.make_key(self.root / 'b/tool.py'))

    def test_config_schema(self):
        for value in ({}, [None], [{'path': 1}], [dict(self.entry, targets=['bad'])], [dict(self.entry, enabled='yes')]):
            with self.subTest(value=value), self.assertRaises(ValueError):
                sec.validate_config(value)
        self.assertEqual(sec.validate_config([self.entry])[0]['label'], '工具')

    def test_script_paths(self):
        for path in ('tool.py', str(self.root / 'x.exe'), str(self.root / 'x".py'), str(self.root / 'x\n.py')):
            with self.subTest(path=path), self.assertRaises(ValueError):
                sec.script_path(path)
        with self.assertRaises(ValueError):
            sec.script_path(str(self.root / 'missing.py'), True)

    def test_json_limit(self):
        path = self.root / 'big.json'
        path.write_bytes(b' ' * (sec.MAX_JSON + 1))
        with self.assertRaises(ValueError):
            sec.read_json(path)

    def test_atomic_failure_keeps_original(self):
        path = self.root / 'config.json'
        path.write_bytes(b'original')
        with patch.object(sec.os, 'replace', side_effect=OSError('blocked')):
            with self.assertRaises(OSError):
                sec.atomic_write(path, b'new')
        self.assertEqual(path.read_bytes(), b'original')
        self.assertFalse(list(self.root.glob('.pymenu-*')))

    @unittest.skipUnless(sys.platform=='win32','Windows-specific API')
    def test_directory_junction_cannot_redirect_writes_or_backups(self):
        destination=self.root/'outside';destination.mkdir();victim=destination/'victim.py'
        victim.write_text('_PT2026',encoding='utf-8');link=self.root/'junction'
        command=Path(os.environ['SystemRoot'])/'System32/cmd.exe'
        result=subprocess.run([str(command),'/c','mklink','/J',str(link),str(destination)],capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW)
        self.assertEqual(result.returncode,0,result.stderr)
        with self.assertRaises(ValueError):sec.atomic_write(link/'victim.py',b'overwritten')
        with self.assertRaises(ValueError):sec.backup_file(link/'victim.py')
        self.assertFalse(app.replace_pt_year(link/'victim.py','2026','2027',True)[0])
        self.assertEqual(victim.read_text(encoding='utf-8'),'_PT2026')
        self.assertEqual(list(destination.iterdir()),[victim])

    def test_backups_are_unique_and_preserve_previous_files(self):
        first=sec.backup_file(self.script);second=sec.backup_file(self.script)
        self.assertNotEqual(first,second)
        self.assertEqual(first.read_bytes(),self.script.read_bytes())
        self.assertEqual(second.read_bytes(),self.script.read_bytes())

    def test_oversized_config_cannot_replace_readable_original(self):
        path=self.root/'config.json';path.write_bytes(b'[]')
        with patch.object(app,'CONFIG_FILE',path),patch.object(sec,'MAX_JSON',10):
            with self.assertRaises(ValueError):app.save_config([self.entry],strict=True)
        self.assertEqual(path.read_bytes(),b'[]')

    def test_export_uses_safe_atomic_write(self):
        destination=self.root/'export.json'
        with patch.object(app.filedialog,'asksaveasfilename',return_value=str(destination)):
            self.assertTrue(app.export_config([self.entry],None)[0])
        self.assertEqual(json.loads(destination.read_text(encoding='utf-8'))[0]['path'],str(self.script))

    @unittest.skipUnless(sys.platform=='win32','Windows-specific API')
    def test_remote_import_is_confirmed_before_any_path_probe(self):
        path=self.root/'remote.json'
        remote=dict(self.entry,ico_path=r'\\untrusted-server\share\tool.ico')
        path.write_text(json.dumps([remote]),encoding='utf-8')
        with patch.object(app.filedialog,'askopenfilename',return_value=str(path)),patch.object(app.messagebox,'askyesno',return_value=False) as confirm,patch.object(Path,'exists',side_effect=AssertionError('No remote/local probes before approval')):
            self.assertEqual(app.import_config(None,[]),(None,None))
            confirm.assert_called_once()

    def test_invalid_config_not_silently_overwritten(self):
        path = self.root / 'config.json'
        path.write_text('{invalid')
        with patch.object(app, 'CONFIG_FILE', path), self.assertRaises(ValueError):
            app.load_config()
        self.assertEqual(path.read_text(), '{invalid')

    def test_odt_replacement_preserves_structure(self):
        path = self.odt()
        ok, _, count = app.replace_odt_names(path, {'张三': '李&四<五>'}, backup=False)
        self.assertTrue(ok)
        self.assertEqual(count, 1)
        with zipfile.ZipFile(path) as z:
            self.assertEqual(z.getinfo('mimetype').compress_type, zipfile.ZIP_STORED)
            self.assertIn('李&amp;四&lt;五&gt;', z.read('content.xml').decode())

    def test_zip_rejects_memory_intensive_codec(self):
        with self.assertRaises(ValueError):
            app._read_odt_content_xml(self.odt(zipfile.ZIP_LZMA))

    def test_zip_size_limit(self):
        path = self.odt()
        with patch.object(sec, 'MAX_MEMBER', 4), self.assertRaises(ValueError):
            app._read_odt_content_xml(path)

    def test_zip_duplicate_names(self):
        import warnings
        path = self.odt()
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            with zipfile.ZipFile(path, 'a') as z:
                z.writestr('content.xml', 'duplicate')
        with self.assertRaises(ValueError):
            app._read_odt_content_xml(path)

    def test_year_cannot_inject_code(self):
        self.assertFalse(app.replace_pt_year(self.script, '2026', '2027";bad()', False)[0])
        self.assertTrue(app.replace_pt_year(self.script, '2026', '2027', False)[0])
        self.assertIn('_PT2027', self.script.read_text())

    def test_oversized_script_cannot_be_read_or_rewritten(self):
        original=self.script.read_bytes()
        with patch.object(sec,'MAX_MEMBER',4):
            self.assertEqual(app.extract_pt_year(self.script),'')
            self.assertFalse(app.replace_pt_year(self.script,'2026','2027')[0])
        self.assertEqual(self.script.read_bytes(),original)
        self.assertEqual(list(self.root.glob('*.bak_*')),[])

    def test_gbk_script_year_preserves_encoding(self):
        source='名称="中文_PT2026"'.encode('gbk');self.script.write_bytes(source)
        self.assertEqual(app.extract_pt_year(self.script),'2026')
        self.assertTrue(app.replace_pt_year(self.script,'2026','2027',False)[0])
        self.assertEqual(self.script.read_bytes(),source.replace(b'2026',b'2027'))

    @unittest.skipUnless(sys.platform=='win32','Windows-specific API')
    def test_system_executable_ignores_working_directory(self):
        path = Path(sec.system_exe('explorer.exe'))
        self.assertTrue(path.is_absolute() and path.is_file())
        with self.assertRaises(ValueError):
            sec.system_exe('cmd.exe')


if __name__ == '__main__':
    unittest.main(verbosity=2)
