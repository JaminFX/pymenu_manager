from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from script_library import ScriptLibrary, MigrationError
from security_core import validate_entry, validate_config


class LibraryTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.source_dir=self.root/'外部工具';self.source_dir.mkdir()
        self.source=self.source_dir/'脚本.py';self.source.write_text('print("测试")',encoding='utf-8')
        self.library=ScriptLibrary(self.root/'软件'/'pymenu_scripts')
        self.entry=validate_entry({'path':str(self.source),'label':'测试','reg_key':'PyMenu_test','enabled':True})
        self.write=Mock(return_value=(True,''));self.saved=[]
        self.persist=lambda entry:self.saved.append(dict(entry))

    def test_move_checks_copy_and_updates_menu_before_removing_source(self):
        def persist(entry):
            self.assertTrue(self.source.exists())
            self.assertEqual(self.source.read_bytes(),Path(entry['path']).read_bytes())
            self.assertTrue(self.write.called)
            self.saved.append(dict(entry))
        new,warning=self.library.embed(self.entry,self.write,persist)
        self.assertFalse(self.source.exists());self.assertTrue(Path(new['path']).is_file())
        self.assertEqual(new['storage'],'managed');self.assertEqual(new['reg_key'],self.entry['reg_key'])
        self.assertFalse(warning);self.assertEqual(self.saved[-1],new)

    def test_disabled_script_stays_disabled_and_does_not_touch_registry(self):
        new,_=self.library.embed(dict(self.entry,enabled=False),self.write,self.persist,move=False)
        self.write.assert_not_called();self.assertFalse(new['enabled']);self.assertTrue(self.source.exists())

    def test_relative_resources_and_empty_directories_are_preserved(self):
        (self.source_dir/'template.odt').write_bytes(b'template')
        (self.source_dir/'output').mkdir()
        (self.source_dir/'modules').mkdir();(self.source_dir/'modules/helper.py').write_text('x=1')
        (self.source_dir/'.git').mkdir();(self.source_dir/'.git/config').write_text('not a resource')
        new,_=self.library.embed(self.entry,self.write,self.persist,include_folder=True)
        folder=Path(new['path']).parent
        self.assertEqual((folder/'template.odt').read_bytes(),b'template')
        self.assertTrue((folder/'output').is_dir());self.assertTrue((folder/'modules/helper.py').is_file())
        self.assertFalse((folder/'.git').exists());self.assertTrue((self.source_dir/'template.odt').exists())

    def test_single_file_import_does_not_copy_neighbouring_files(self):
        (self.source_dir/'private.txt').write_text('unrelated')
        new,_=self.library.embed(self.entry,self.write,self.persist,move=False)
        self.assertFalse((Path(new['path']).parent/'private.txt').exists())

    def test_identical_names_never_overwrite_each_other(self):
        first,_=self.library.embed(self.entry,self.write,self.persist,move=False)
        second,_=self.library.embed(self.entry,self.write,self.persist,move=False)
        self.assertNotEqual(first['path'],second['path'])

    def test_registry_failure_preserves_original_and_recovery_copy(self):
        self.write.side_effect=[(False,'blocked'),(True,'')]
        with self.assertRaises(MigrationError):self.library.embed(self.entry,self.write,self.persist)
        self.assertTrue(self.source.exists());self.assertFalse(self.saved)
        candidate=self.write.call_args_list[0].args[0]
        self.assertTrue(Path(candidate['path']).exists());self.assertEqual(self.write.call_count,2)

    def test_config_failure_restores_registry_and_source_is_not_deleted(self):
        persist=Mock(side_effect=[OSError('disk full'),None])
        with self.assertRaises(MigrationError):self.library.embed(self.entry,self.write,persist)
        self.assertTrue(self.source.exists());self.assertEqual(self.write.call_count,2)
        self.assertEqual(self.write.call_args.args[0]['path'],self.entry['path'])
        self.assertEqual(persist.call_args.args[0]['path'],self.entry['path'])

    def test_changed_source_is_not_removed(self):
        def persist(entry):self.source.write_text('edited while importing')
        new,warning=self.library.embed(self.entry,self.write,persist)
        self.assertTrue(self.source.exists());self.assertTrue(Path(new['path']).exists());self.assertIn('未移除',warning)

    def test_limits_fail_before_registry_or_source_deletion(self):
        with patch('script_library.MAX_BYTES',2),self.assertRaises(MigrationError):
            self.library.embed(self.entry,self.write,self.persist)
        self.write.assert_not_called();self.assertTrue(self.source.exists())
        self.assertEqual(list(self.library.root.iterdir()),[])

    def test_resources_cannot_contain_the_library_itself(self):
        library=ScriptLibrary(self.source_dir/'software'/'pymenu_scripts')
        with self.assertRaises(MigrationError):library.embed(self.entry,self.write,self.persist,include_folder=True)
        self.assertTrue(self.source.exists())

    def test_link_source_is_rejected(self):
        link=self.source_dir/'link.py'
        try:link.symlink_to(self.source)
        except OSError:self.skipTest('OS does not permit symlink creation')
        with self.assertRaises(MigrationError):self.library.embed(dict(self.entry,path=str(link)),self.write,self.persist)

    def test_externalize_moves_resources_and_preserves_disabled_state(self):
        (self.source_dir/'resource.txt').write_text('resource')
        new,_=self.library.embed(dict(self.entry,enabled=False),self.write,self.persist,include_folder=True)
        internal=Path(new['path']).parent;dest=self.root/'移出位置';dest.mkdir()
        exported,warning=self.library.externalize(new,dest,self.write,self.persist)
        self.assertFalse(internal.exists());self.assertTrue(Path(exported['path']).exists())
        self.assertTrue((Path(exported['path']).parent/'resource.txt').exists())
        self.assertEqual(exported['storage'],'external');self.assertFalse(exported['enabled'])
        self.assertNotIn('managed_id',exported);self.write.assert_not_called();self.assertFalse(warning)

    def test_externalize_commit_failure_keeps_internal_script(self):
        new,_=self.library.embed(self.entry,self.write,self.persist)
        dest=self.root/'destination';dest.mkdir()
        with self.assertRaises(MigrationError):
            self.library.externalize(new,dest,self.write,Mock(side_effect=OSError('disk full')))
        self.assertTrue(Path(new['path']).exists())

    def test_managed_metadata_cannot_escape_its_uuid_directory(self):
        new,_=self.library.embed(self.entry,self.write,self.persist,move=False)
        with self.assertRaises(MigrationError):self.library.managed_path(dict(new,path=str(self.source)))
        with self.assertRaises(ValueError):validate_entry(dict(new,managed_id='../outside'))

    def test_legacy_and_managed_config_metadata_round_trip(self):
        self.assertEqual(validate_entry({'path':str(self.source)})['storage'],'external')
        new,_=self.library.embed(self.entry,self.write,self.persist,move=False)
        self.assertEqual(validate_config([new])[0],new)


if __name__=='__main__':unittest.main(verbosity=2)
