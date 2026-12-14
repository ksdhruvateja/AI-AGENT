"""Isolated text conversion, no macros, no form submission, no OCR."""
import sys,io,zipfile,re
import xml.etree.ElementTree as ET
def convert(raw):
    if raw.startswith(b'%PDF-'):
        from pypdf import PdfReader
        doc=PdfReader(io.BytesIO(raw))
        for n,page in enumerate(doc.pages):
            if n>=80:break
            yield '[Page '+str(n+1)+'] '+(page.extract_text() or '')
    else:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            part=z.getinfo('word/document.xml')
            if part.file_size>12000000:raise ValueError('Too large')
            xml=z.read(part)
            if b'<!' in xml:raise ValueError('Unsupported XML')
            for p in ET.fromstring(xml).iter():
                if p.tag.endswith('}p'):yield ''.join(t.text or '' for t in p.iter() if t.tag.endswith('}t'))
if __name__=='__main__':
    text=''
    for row in convert(sys.stdin.buffer.read()):
        text+=row+'\n'
        if len(text)>150000:break
    if len(re.sub(r'\[Page \d+\]','',text).strip())<10:sys.exit(1)
    sys.stdout.buffer.write(text[:150000].encode())
