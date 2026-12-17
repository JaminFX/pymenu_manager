from pathlib import Path
import tempfile
import threading
import unittest
from pt_years import scan_folder,year_plan,replace_years


class PtYearTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name).resolve()

    def test_content_discovery_includes_arbitrary_names_and_pyw_without_execution(self):
        (self.root/'normal.py').write_text("raise RuntimeError('never execute')\nx='_PT2024'",encoding='utf-8')
        (self.root/'sub').mkdir();(self.root/'sub/task.pyw').write_bytes('名称="_PT2023"'.encode('gbk'))
        (self.root/'rename_tool.py').write_text('year=2024',encoding='utf-8')
        result=scan_folder(self.root)
        self.assertEqual(result['scripts_checked'],3)
        self.assertEqual({Path(p).name for p in result['pt_scripts']},{'normal.py','task.pyw'})

    def test_all_years_unified_but_dates_long_numbers_and_other_tags_unchanged(self):
        path=self.root/'all.py'
        source=b'# _PT2027 _PT2025 _PT2024 _PT2024\r\n# date 2024 PT2024 _PT20240 _pt2024\r\n'
        path.write_bytes(source);plan=year_plan(scan_folder(self.root),'2027')
        self.assertEqual(plan[0]['count'],3)
        ok,_,count=replace_years(path,'2027',expected_digest=plan[0]['fingerprint'])
        self.assertTrue(ok);self.assertEqual(count,3)
        self.assertEqual(path.read_bytes(),source.replace(b'_PT2025 ',b'_PT2027 ').replace(b'_PT2024 ',b'_PT2027 ').replace(b'_PT2024\r',b'_PT2027\r'))
        self.assertEqual(len(list(self.root.glob('all.py.bak_*'))),1)

    def test_changed_file_is_preserved_after_preview(self):
        path=self.root/'changed.py';path.write_text("x='_PT2024'")
        plan=year_plan(scan_folder(self.root),'2027')
        changed="x='_PT2025' # edited after preview";path.write_text(changed)
        self.assertFalse(replace_years(path,'2027',expected_digest=plan[0]['fingerprint'])[0])
        self.assertEqual(path.read_text(),changed)
        self.assertEqual(list(self.root.glob('*.bak_*')),[])

    def test_current_year_and_nonmatching_files_have_no_writes_or_backups(self):
        path=self.root/'same.py';path.write_bytes(b"x='_PT2027'\r\n")
        self.assertEqual(year_plan(scan_folder(self.root),'2027'),[])
        self.assertEqual(replace_years(path,'2027'),(True,'无需修改',0))
        self.assertEqual(path.read_bytes(),b"x='_PT2027'\r\n")
        self.assertEqual(list(self.root.glob('*.bak_*')),[])

    def test_gbk_preserved_and_invalid_year_rejected(self):
        path=self.root/'gbk.pyw';path.write_bytes('名称="_PT2024 _PT2025"'.encode('gbk'))
        self.assertFalse(replace_years(path,'２０２７')[0])
        self.assertTrue(replace_years(path,'2027',backup=False)[0])
        self.assertEqual(path.read_bytes(),'名称="_PT2027 _PT2027"'.encode('gbk'))

    def test_scan_cancelled_without_reading_source(self):
        (self.root/'one.py').write_text("x='_PT2024'")
        cancel=threading.Event();cancel.set()
        self.assertEqual(scan_folder(self.root,cancel)['scripts_checked'],0)
