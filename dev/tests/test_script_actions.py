from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock
from security_core import validate_entry,make_key
from script_library import ScriptLibrary,MigrationError
from script_actions import collect_scripts,register_batch,recycle_library,library_has_contents


class ScriptActionsTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.a=self.root/'a.py';self.a.write_text('raise RuntimeError("never execute during load")')
        self.b=self.root/'b.pyw';self.b.write_text('pass')
        self.entry=validate_entry({'path':str(self.a),'label':'A','targets':['文件'],'reg_key':make_key(self.a)})

    def test_collect_filters_types_and_duplicate_paths(self):
        txt=self.root/'note.txt';txt.write_text('x')
        paths,issues=collect_scripts([str(self.a),str(self.a),str(txt),str(self.b)])
        self.assertEqual(paths,[str(self.a),str(self.b)]);self.assertEqual(len(issues),2)

    def test_collect_rejects_already_managed_and_limits(self):
        self.assertFalse(collect_scripts([str(self.a)],[self.entry])[0])
        with self.assertRaises(ValueError):collect_scripts([str(self.a)]*101)

    def test_batch_preserves_each_name_icon_and_targets(self):
        drafts=[dict(self.entry,label='custom A',emoji='♫',targets=['桌面空白']),
                dict(self.entry,path=str(self.b),reg_key='',label='custom B',enabled=False,targets=['文件夹'])]
        write=Mock(return_value=(True,''));persist=Mock();remove=Mock(return_value=(True,''))
        result,status=register_batch([],drafts,write,remove,persist)
        self.assertEqual(status,[(True,''),(True,'')]);self.assertEqual(result[0]['emoji'],'♫')
        self.assertEqual(result[1]['targets'],['文件夹']);self.assertFalse(result[1]['enabled'])
        self.assertEqual(write.call_count,1);self.assertNotEqual(result[0]['reg_key'],result[1]['reg_key'])

    def test_failed_registry_write_cleans_partial_menu_and_keeps_processing(self):
        write=Mock(side_effect=[(False,'failed'),(True,'')]);remove=Mock(return_value=(True,''))
        updated,status=register_batch([], [self.entry,dict(self.entry,path=str(self.b),reg_key='')],write,remove,Mock())
        self.assertFalse(status[0][0]);self.assertTrue(status[1][0]);self.assertEqual(len(updated),1)
        remove.assert_called_once()

    def test_failed_config_write_removes_created_menu(self):
        remove=Mock(return_value=(True,''))
        updated,status=register_batch([],[self.entry],Mock(return_value=(True,'')),remove,Mock(side_effect=OSError('locked')))
        self.assertFalse(updated);self.assertFalse(status[0][0]);remove.assert_called_once()

    def test_duplicate_does_not_remove_existing_menu(self):
        remove=Mock();write=Mock()
        updated,status=register_batch([self.entry],[self.entry],write,remove,Mock())
        self.assertEqual(updated,[self.entry]);self.assertFalse(status[0][0]);remove.assert_not_called();write.assert_not_called()

    def managed(self):
        library=ScriptLibrary(self.root/'library');folder=library.root/('a'*32);folder.mkdir(parents=True)
        path=folder/'tool.py';path.write_text('pass');(folder/'resource.txt').write_text('resource')
        entry=validate_entry(dict(self.entry,path=str(path),storage='managed',managed_id='a'*32,source_path=str(self.a)))
        return library,folder,entry

    def test_clear_entire_library_preserves_external_source_and_records(self):
        library,folder,entry=self.managed();destination=self.root/'recycled'
        orphan=library.root/'unregistered';orphan.mkdir();(orphan/'old.txt').write_text('orphan')
        updated,warning=recycle_library([self.entry,entry],library,Mock(return_value=(True,'')),Mock(),Mock(),lambda p:p.rename(destination),lambda e:True)
        self.assertEqual(updated,[self.entry]);self.assertFalse(warning)
        self.assertTrue((destination/folder.name/'resource.txt').exists());self.assertTrue((destination/'unregistered/old.txt').exists());self.assertTrue(self.a.exists())
        self.assertFalse(library.root.exists())

    def test_clear_orphan_files_without_registered_scripts(self):
        library=ScriptLibrary(self.root/'library');library.root.mkdir();(library.root/'orphan.txt').write_text('x')
        remove=Mock();destination=self.root/'recycled'
        updated,_=recycle_library([self.entry],library,remove,Mock(),Mock(),lambda p:p.rename(destination),lambda e:False)
        self.assertEqual(updated,[self.entry]);remove.assert_not_called();self.assertTrue((destination/'orphan.txt').exists())

    def test_missing_and_empty_library_never_recycled(self):
        library=ScriptLibrary(self.root/'library');recycle=Mock()
        for exists in (False,True):
            if exists:library.root.mkdir()
            self.assertFalse(library_has_contents(library))
            with self.assertRaises(MigrationError):recycle_library([self.entry],library,Mock(),Mock(),Mock(),recycle,lambda e:True)
        recycle.assert_not_called()

    def test_recycle_failure_restores_configuration_and_menu(self):
        library,folder,entry=self.managed();persist=Mock();write=Mock(return_value=(True,''))
        with self.assertRaises(MigrationError):recycle_library([self.entry,entry],library,Mock(return_value=(True,'')),write,persist,Mock(side_effect=OSError('bin unavailable')),lambda e:True)
        self.assertTrue(folder.exists());self.assertEqual(persist.call_args.args[0],[self.entry,entry]);write.assert_called_once_with(entry)

    def test_config_failure_never_recycles_and_restores_menu(self):
        library,folder,entry=self.managed();recycle=Mock();write=Mock(return_value=(True,''))
        with self.assertRaises(MigrationError):recycle_library([entry],library,Mock(return_value=(True,'')),write,Mock(side_effect=OSError('locked')),recycle,lambda e:True)
        recycle.assert_not_called();self.assertTrue(folder.exists());write.assert_called_once()

    def test_registry_failure_restores_all_attempted_menus_and_keeps_files(self):
        library,folder,entry=self.managed();persist=Mock();recycle=Mock();write=Mock(return_value=(True,''))
        other=dict(entry,path=str(folder/'resource.py'),reg_key='other')
        with self.assertRaises(MigrationError):recycle_library([entry,other],library,Mock(side_effect=[(True,''),(False,'denied')]),write,persist,recycle,lambda e:True)
        persist.assert_not_called();recycle.assert_not_called();self.assertTrue(folder.exists());self.assertEqual(write.call_count,2)

    def test_all_references_into_library_are_removed_together(self):
        library,folder,entry=self.managed();other=dict(self.entry,path=str(folder/'resource.py'));remove=Mock(return_value=(True,''))
        updated,_=recycle_library([self.entry,entry,other],library,remove,Mock(),Mock(),lambda p:p.rename(self.root/'recycled'),lambda e:False)
        self.assertEqual(updated,[self.entry]);self.assertEqual(remove.call_count,2)

    def test_dotdot_external_reference_is_not_removed_with_library(self):
        library,folder,entry=self.managed()
        outside=dict(self.entry,path=str(folder/'..'/'..'/'a.py'))
        updated,_=recycle_library([outside,entry],library,Mock(return_value=(True,'')),Mock(),Mock(),lambda p:p.rename(self.root/'recycled'),lambda e:False)
        self.assertEqual(updated,[outside]);self.assertTrue(self.a.exists())

    def test_shell_error_after_move_does_not_restore_broken_records(self):
        library,folder,entry=self.managed();persist=Mock();write=Mock()
        def moved_then_failed(path):
            path.rename(self.root/'recycled');raise OSError('shell warning')
        updated,warning=recycle_library([self.entry,entry],library,Mock(return_value=(True,'')),write,persist,moved_then_failed,lambda e:True)
        self.assertEqual(updated,[self.entry]);self.assertTrue(warning);write.assert_not_called();persist.assert_called_once()


if __name__=='__main__':unittest.main()
