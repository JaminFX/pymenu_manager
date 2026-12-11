import tempfile
from pathlib import Path
import unittest
import zipfile
from odt_fields import find_fields,text_blocks
import pymenu_manager as app


class OdtFieldTests(unittest.TestCase):
    def document(self,body):
        return '<doc xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0">'+body+'</doc>'

    def test_label_and_name_in_separate_style_spans(self):
        xml=self.document('<text:p><text:span>整理工程人员</text:span><text:span>签字：</text:span><text:span>张三</text:span><text:tab/>2026-11-22</text:p>')
        result=find_fields(xml,app.ODT_LABELS)
        self.assertEqual(result['prep'],('整理工程人员签字：','张三\t2026-11-22'))

    def test_clean_name_spans_entities_and_spaces(self):
        xml=self.document('<text:p>工程整理人<text:span>：</text:span><text:s/><text:span>李&amp;四</text:span></text:p>')
        self.assertEqual(find_fields(xml,app.ODT_CLEAN_LABELS)['prep'][1],'李&四')

    def test_roles_do_not_consume_each_other(self):
        xml=self.document('<text:p>工程整理人:张三 工程复查人：李四</text:p>')
        result=find_fields(xml,app.ODT_LABELS)
        self.assertEqual(result['prep'][1],'张三')
        self.assertEqual(result['review'][1],'李四')

    def test_signature_is_not_inferred_as_clean_name(self):
        xml=self.document('<text:p>整理工程人员签字：张三2026年11月22日</text:p>')
        self.assertIsNone(find_fields(xml,app.ODT_CLEAN_LABELS)['prep'])

    def test_missing_label_preserves_text_for_honest_fallback(self):
        xml=self.document('<text:p>其他签字格式：张三</text:p>')
        fields=find_fields(xml,app.ODT_LABELS)
        self.assertIsNone(fields['prep']);self.assertIn('张三',fields['_text'])

    def test_entities_and_malformed_xml_rejected(self):
        with self.assertRaises(ValueError):text_blocks('<!DOCTYPE d [<!ENTITY x "bad">]><d>&x;</d>')
        with self.assertRaises(Exception):text_blocks('<bad>')

    def test_xml_encoding_cannot_select_native_legacy_decoder(self):
        for encoding in ('UTF-16','cp1251','x-crafted-encoding'):
            with self.subTest(encoding=encoding),self.assertRaises(ValueError):
                text_blocks(f'<?xml version="1.0" encoding="{encoding}"?><doc>safe</doc>')
        self.assertEqual(text_blocks('<?xml version="1.0" encoding="UTF-8"?><doc>中文</doc>'),['中文'])

    def test_display_after_replace_preserves_xml_formatting_and_date(self):
        xml=self.document('<text:p><text:span>工程整理人：</text:span><text:span>张三</text:span></text:p><text:p><text:span>整理工程人员签字：</text:span><text:span>张三</text:span>2026-11-22</text:p>')
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'template.odt'
            with zipfile.ZipFile(path,'w') as z:z.writestr('content.xml',xml)
            self.assertEqual(app.extract_odt_names(path),('张三',''))
            self.assertTrue(app.replace_odt_names(path,{'张三':'李四'},backup=False)[0])
            self.assertEqual(app.extract_odt_display_info(path)['prep'][1],'李四')
            self.assertEqual(app._read_odt_content_xml(path),xml.replace('张三','李四'))


if __name__=='__main__':unittest.main()
