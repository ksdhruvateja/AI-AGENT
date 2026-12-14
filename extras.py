"""Optional open-source packages from D:\\OmniPro\\venv (pinned in requirements.txt), each with a standard-library fallback.

Without the venv OmniDesk keeps working: phone, domain, duplicate and date handling fall back to simple rules, and
DOCX/PDF export uses the built-in minimal writers below. HAVE lists what is available; the dashboard shows it.
"""
import re, io, zipfile, difflib, html as _html
from datetime import datetime, timezone

HAVE = {}
def _try(name, fn):
    try: HAVE[name] = fn()
    except Exception: HAVE[name] = None
_try('phonenumbers', lambda: __import__('phonenumbers'))
_try('tldextract', lambda: __import__('tldextract').TLDExtract(suffix_list_urls=(), cache_dir=None))   # bundled list, never downloads
_try('rapidfuzz', lambda: __import__('rapidfuzz.fuzz').fuzz)
_try('dateparser', lambda: __import__('dateparser.search').search)
_try('bs4', lambda: __import__('bs4').BeautifulSoup)
_try('lxml', lambda: __import__('lxml.html'))
_try('docx', lambda: __import__('docx'))
_try('reportlab', lambda: __import__('reportlab.platypus').platypus)
_try('pypdf', lambda: __import__('pypdf').PdfReader)
_try('playwright', lambda: __import__('playwright.sync_api').sync_api)
_try('dns', lambda: __import__('dns.resolver').resolver)
def status():
    return {k: bool(v) for k, v in HAVE.items()}

# ---------- DNS ----------
def txt(name, timeout=6):
    """TXT records of a DNS name (list of strings). dnspython when installed, else Windows/Unix nslookup. [] when none."""
    name = str(name).strip().rstrip('.')
    if not re.fullmatch(r'(?i)[a-z0-9_]([a-z0-9_-]{0,62}\.)+[a-z]{2,24}', name + '.x' if '.' not in name else name): raise ValueError('Not a domain name')
    r = HAVE.get('dns')
    if r:
        res = r.Resolver(); res.lifetime = timeout
        try: return [b''.join(x.strings).decode('utf8', 'replace') for x in res.resolve(name, 'TXT')]
        except (r.NXDOMAIN, r.NoAnswer): return []
        except Exception:
            # dnspython's raw DNS socket can be denied by endpoint/network policy while
            # Windows' configured resolver still works. Fall through to nslookup so the
            # connection check can distinguish missing records from resolver failures.
            pass
    import subprocess
    result = subprocess.run(['nslookup', '-type=TXT', name], capture_output=True, text=True, timeout=timeout + 4)
    out = str(result.stdout or '') + '\n' + str(result.stderr or '')
    recs = []
    for block in re.findall(r'(?s)text\s*=\s*((?:\s*"[^"]*")+)', out): recs.append(''.join(re.findall(r'"([^"]*)"', block)))
    if not recs and re.search(r'(?i)(timed? out|no response|server failed|no nameservers|network is unreachable)', out):
        raise RuntimeError('System DNS lookup failed: ' + ' '.join(out.split())[-160:])
    return recs

# ---------- phones ----------
def phone(raw, region='US'):
    """E.164 (+12145550100) for a valid number, else ''."""
    pn = HAVE['phonenumbers']
    if pn:
        try:
            n = pn.parse(raw, region)
            return pn.format_number(n, pn.PhoneNumberFormat.E164) if pn.is_valid_number(n) else ''
        except Exception: return ''
    d = re.sub(r'\D', '', raw or '')
    if len(d) == 11 and d[0] == '1': d = d[1:]
    return '+1' + d if len(d) == 10 and d[0] in '23456789' and d[3] in '23456789' else ''
def phone_label(e164):
    pn = HAVE['phonenumbers']
    if pn and e164:
        try: return pn.format_number(pn.parse(e164, 'US'), pn.PhoneNumberFormat.NATIONAL)
        except Exception: pass
    d = re.sub(r'\D', '', e164 or '')[-10:]
    return f'({d[:3]}) {d[3:6]}-{d[6:]}' if len(d) == 10 else e164

# ---------- domains ----------
TWO_PART = ('co.uk', 'org.uk', 'ac.uk', 'com.au', 'net.au', 'org.au', 'co.nz', 'com.mx', 'com.br', 'co.jp', 'co.in', 'gov.uk')
def registered(host):
    """Registered domain: shop.acme.co.uk -> acme.co.uk."""
    host = (host or '').lower().strip('.').split(':')[0]
    if host.startswith('www.'): host = host[4:]
    t = HAVE['tldextract']
    if t:
        r = t(host)
        if r.domain and r.suffix: return r.domain + '.' + r.suffix
    parts = host.split('.')
    if len(parts) >= 3 and '.'.join(parts[-2:]) in TWO_PART: return '.'.join(parts[-3:])
    return '.'.join(parts[-2:]) if len(parts) >= 2 else host

# ---------- duplicates ----------
SUFFIX = r'(?i)\b(?:inc|llc|l\.l\.c|ltd|co|corp|corporation|company|pllc|pc|lp|llp|group|the)\b\.?'
def norm_name(s):
    return ' '.join(re.sub(r'[^\w\s]', ' ', re.sub(SUFFIX, ' ', (s or '').replace('&', ' and '))).lower().split())
def similar(a, b):
    """0-100 similarity of two company names, ignoring legal suffixes, punctuation and word order."""
    a, b = norm_name(a), norm_name(b)
    if not a or not b: return 0
    f = HAVE['rapidfuzz']
    if f: return int(f.token_sort_ratio(a, b))
    return int(100 * difflib.SequenceMatcher(None, ' '.join(sorted(a.split())), ' '.join(sorted(b.split()))).ratio())

def same_company(a, b):
    """Likely the same company: very similar names, no differing numbers (Unit 1 vs Unit 2), not just short generic names."""
    na, nb = norm_name(a), norm_name(b)
    if not na or not nb or re.findall(r'\d+', na) != re.findall(r'\d+', nb): return False
    if na == nb: return len(na) >= 4
    return min(len(na), len(nb)) >= 8 and similar(a, b) >= 93

# ---------- dates ----------
MONTHS = 'jan feb mar apr may jun jul aug sep oct nov dec'.split()
def find_dates(text, now=None):
    """Dates written in text, as aware datetimes (UTC). Only explicit dates: never 'next week' guesses."""
    now = now or datetime.now(timezone.utc)
    out = []
    dp = HAVE['dateparser']
    if dp:
        try:
            for frag, d in dp.search_dates(text[:20000], languages=['en'], settings={'RELATIVE_BASE': now.replace(tzinfo=None), 'RETURN_AS_TIMEZONE_AWARE': True,
                                                                                  'PREFER_DATES_FROM': 'future', 'STRICT_PARSING': True}) or []:
                if re.search(r'\d', frag) and (re.search(r'(?i)[a-z]{3}', frag) or re.search(r'\d{1,2}/\d{1,2}/\d{2,4}', frag)): out.append((frag, d.astimezone(timezone.utc)))
            return out
        except Exception: out = []
    # Without dateparser: dates are read as Central time (the office's zone, like dateparser on this machine), with an optional "2:00 PM" after them
    from zoneinfo import ZoneInfo
    CT = ZoneInfo('America/Chicago')
    def at(y, mo, d, rest):
        t = re.match(r'(?i)[^\n\d]{0,12}?(\d{1,2}):(\d\d) ?([ap])\.?m\.?', rest or '')
        h = (int(t[1]) % 12 + (12 if t[3].lower() == 'p' else 0)) if t else 0
        return datetime(y, mo, d, h, int(t[2]) if t else 0, tzinfo=CT).astimezone(timezone.utc)
    for m in re.finditer(r'(?i)\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.? (\d{1,2})(?:st|nd|rd|th)?,? (20\d\d)\b', text):
        try: out.append((m[0], at(int(m[3]), MONTHS.index(m[1].lower()) + 1, int(m[2]), text[m.end():m.end() + 24])))
        except ValueError: pass
    for m in re.finditer(r'\b(\d{1,2})/(\d{1,2})/(20\d\d)\b', text):
        try: out.append((m[0], at(int(m[3]), int(m[1]), int(m[2]), text[m.end():m.end() + 24])))
        except ValueError: pass
    return out

# ---------- HTML ----------
def visible_text(page):
    """Readable text of an HTML page (scripts, styles and navigation removed)."""
    bs = HAVE['bs4']
    if bs:
        soup = bs(page, 'lxml' if HAVE['lxml'] else 'html.parser')
        for t in soup(['script', 'style', 'noscript', 'svg', 'nav', 'footer', 'header']): t.decompose()
        return '\n'.join(' '.join(l.split()) for l in soup.get_text('\n').splitlines() if l.strip())
    page = re.sub(r'(?is)<(script|style|noscript|svg|nav|footer|header)\b.*?</\1>', ' ', page)
    page = re.sub(r'(?i)<(?:br|p|div|li|tr|h\d)\b[^>]*>', '\n', page)
    return '\n'.join(' '.join(l.split()) for l in _html.unescape(re.sub(r'<[^>]+>', ' ', page)).splitlines() if l.strip())
def links(page, base):
    """(absolute url, link text) pairs."""
    from urllib.parse import urljoin
    bs = HAVE['bs4']
    if bs:
        soup = bs(page, 'lxml' if HAVE['lxml'] else 'html.parser')
        return [(urljoin(base, a['href']), ' '.join(a.get_text(' ').split())) for a in soup.find_all('a', href=True)]
    return [(urljoin(base, _html.unescape(h)), ' '.join(_html.unescape(re.sub(r'<[^>]+>', ' ', t)).split()))
            for h, t in re.findall(r'(?is)<a\b[^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', page)]
def pdf_text(data):
    """Text of a PDF (for uploaded RFPs). Needs pypdf; '' without it."""
    r = HAVE['pypdf']
    if not r: return ''
    return '\n'.join((p.extract_text() or '') for p in r(io.BytesIO(data)).pages)

# ---------- documents ----------
def docx(title, sections, meta=''):
    """DOCX bytes. sections: [(heading, text)]."""
    d = HAVE['docx']
    if d:
        doc = d.Document(); doc.add_heading(title, 0)
        if meta: doc.add_paragraph(meta)
        for h, t in sections:
            doc.add_heading(h, 1)
            for para in (t or '').split('\n'):
                if para.strip(): doc.add_paragraph(para.strip()[2:] if para.strip().startswith('- ') else para.strip(), style='List Bullet' if para.strip().startswith('- ') else None)
        out = io.BytesIO(); doc.save(out); return out.getvalue()
    esc = lambda s: _html.escape(s, quote=False)
    para = lambda s, style='': '<w:p>' + (f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else '') + f'<w:r><w:t xml:space="preserve">{esc(s)}</w:t></w:r></w:p>'
    body = para(title, 'Title') + (para(meta) if meta else '') + ''.join(para(h, 'Heading1') + ''.join(para(p.strip()) for p in (t or '').split('\n') if p.strip()) for h, t in sections)
    W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml', '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
        z.writestr('_rels/.rels', '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
        z.writestr('word/document.xml', f'<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="{W}"><w:body>{body}</w:body></w:document>')
    return out.getvalue()
def pdf(title, sections, meta=''):
    """PDF bytes. reportlab when available, else a minimal one-font PDF writer."""
    rl = HAVE['reportlab']
    if rl:
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.lib.pagesizes import letter
        st = getSampleStyleSheet(); out = io.BytesIO()
        doc = rl.SimpleDocTemplate(out, pagesize=letter, title=title, author='OmniDesk')
        x = lambda s: _html.escape(s, quote=False)
        flow = [rl.Paragraph(x(title), st['Title'])] + ([rl.Paragraph(x(meta), st['Italic'])] if meta else [])
        for h, t in sections:
            flow.append(rl.Paragraph(x(h), st['Heading2']))
            for para in (t or '').split('\n'):
                if para.strip(): flow.append(rl.Paragraph(x(para.strip()), st['BodyText']))
        doc.build(flow); return out.getvalue()
    lines = [title, meta, ''] + [l for h, t in sections for l in ['', h.upper()] + _wrap(t or '')]
    pages = [lines[i:i + 54] for i in range(0, len(lines), 54)] or [[title]]
    clean = lambda s: s.encode('latin-1', 'replace').decode('latin-1').replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)')
    objs = ['<< /Type /Catalog /Pages 2 0 R >>', None, '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>']
    kids = []
    for pg in pages:
        stream = 'BT /F1 10 Tf 50 750 Td 13 TL ' + ' '.join(f'({clean(l)}) Tj T*' for l in pg) + ' ET'
        objs.append(f'<< /Length {len(stream.encode("latin-1"))} >>\nstream\n{stream}\nendstream')
        objs.append(f'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 3 0 R >> >> /Contents {len(objs)} 0 R >>')
        kids.append(len(objs))
    objs[1] = f'<< /Type /Pages /Kids [{" ".join(f"{k} 0 R" for k in kids)}] /Count {len(kids)} >>'
    out = b'%PDF-1.4\n'; offs = []
    for i, o in enumerate(objs, 1):
        offs.append(len(out)); out += f'{i} 0 obj\n{o}\nendobj\n'.encode('latin-1')
    x = len(out)
    out += f'xref\n0 {len(objs) + 1}\n0000000000 65535 f \n'.encode() + b''.join(f'{o:010d} 00000 n \n'.encode() for o in offs)
    out += f'trailer << /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{x}\n%%EOF\n'.encode()
    return out
def _wrap(t, n=95):
    out = []
    for para in t.split('\n'):
        words = para.split(); line = ''
        for w in words:
            if len(line) + len(w) + 1 > n: out.append(line); line = w
            else: line = (line + ' ' + w).strip()
        out.append(line)
    return out
