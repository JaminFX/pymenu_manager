"""Read displayed ODT text across style spans; never rewrite the document."""
import re
import xml.etree.ElementTree as ET


def text_blocks(xml):
    # Entity expansion and external declarations are unnecessary for ODF text.
    if re.search(r'<!\s*(?:DOCTYPE|ENTITY)\b',xml,re.I):
        raise ValueError('不支持含 DTD 或实体声明的模板')
    # ODT content already arrives as strict UTF-8. Do not permit declarations
    # to route the native parser through unknown-encoding/UTF-16 decoders.
    declaration=re.match(r'^\ufeff?\s*<\?xml\b[^?]*\?>',xml,re.I)
    if declaration:
        encoding=re.search(r'\bencoding\s*=\s*([\'"])(.*?)\1',declaration.group(),re.I)
        if encoding and encoding.group(2).lower() not in ('utf-8','utf8'):
            raise ValueError('模板仅支持 UTF-8 XML 编码')
    root=ET.fromstring(xml.encode('utf-8'),parser=ET.XMLParser(encoding='utf-8'))
    def flatten(node):
        parts=[node.text or '']
        for child in node:
            name=child.tag.rsplit('}',1)[-1]
            if name=='tab':parts.append('\t')
            elif name=='line-break':parts.append('\n')
            elif name=='s':parts.append(' ')
            else:parts.append(flatten(child))
            parts.append(child.tail or '')
        return ''.join(parts)
    paragraphs=[flatten(node) for node in root.iter() if node.tag.rsplit('}',1)[-1] in ('p','h')]
    return paragraphs or [flatten(root)]


def find_fields(xml,labels,*,blocks=None):
    if blocks is None:blocks=text_blocks(xml)
    result={'prep':None,'review':None,'_text':'\n'.join(blocks)}
    patterns={role:[(label,re.compile(r'\s*'.join(map(re.escape,label)))) for label in names]
              for role,names in labels.items()}
    for role in ('prep','review'):
        for label,pattern in patterns[role]:
            for block in blocks:
                match=pattern.search(block)
                if not match:continue
                value=block[match.end():].split('\n',1)[0].strip()
                # Stop before another role on the same paragraph.
                for entries in patterns.values():
                    for _,other in entries:
                        boundary=other.search(value)
                        if boundary:value=value[:boundary.start()].rstrip()
                if value:
                    result[role]=(label,value)
                    break
            if result[role]:break
    return result
