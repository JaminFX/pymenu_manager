import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch


class ExampleScriptTests(unittest.TestCase):
    def test_lists_use_mac_text_editor_and_keep_original_filters(self):
        folder=Path(__file__).resolve().parents[2]/'docs/兼容脚本'
        for name,function,kept,excluded in [('get_file_list','get_clean_list','音频.wav','skip.txt'),
                                          ('get_folders_list','get_clean_folder_list','素材','隐藏')]:
            spec=importlib.util.spec_from_file_location(name,folder/(name+'.py'))
            module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
            with tempfile.TemporaryDirectory() as temporary:
                base=Path(temporary)
                if name=='get_file_list':
                    (base/kept).write_text('');(base/excluded).write_text('')
                else:
                    (base/kept).mkdir();(base/('.'+excluded)).mkdir()
                with patch.object(sys,'platform','darwin'),patch.object(sys,'argv',[name,str(base)]),patch.object(module.subprocess,'Popen') as start:
                    getattr(module,function)()
                args=start.call_args.args[0];self.assertEqual(args[:2],['/usr/bin/open','-t'])
                output=Path(args[2])
                try:
                    content=output.read_text(encoding='utf-8');self.assertIn(kept,content);self.assertNotIn(excluded,content)
                finally:output.unlink()


if __name__=='__main__':unittest.main()
