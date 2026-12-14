"""Agent 04 · two scoring tracks (Phase 1, CLAUDE-CODE-HANDOFF.md).

Opportunity track: a published need, RFP or partner request. The spec's 100-point table:
  explicit buying intent 30 · service compatibility 20 · budget evidence 15 · decision-maker availability 10 ·
  freshness 10 · urgency 10 · contact verification 5.
Prospect track: unsolicited companies. They have no published buying intent, so they keep the discovery
signal score (discovery.score) and are never shown with intent points."""
import re, time
from datetime import datetime
from urllib.parse import urlsplit

CLASSES = [(90, 'Critical opportunity'), (75, 'High priority'), (60, 'Qualified lead'), (40, 'Further research required'), (0, 'Low priority')]
SERVICE_WORDS = {
    'website development': r'web ?site|web design|web development',
    'SEO': r'\bseo\b|search engine',
    'custom software development': r'software|application development|custom app|portal|platform',
    'CRM implementation': r'\bcrm\b|customer relationship',
    'API integration and data migration': r'\bapi\b|integrat|data migration',
    'workflow automation': r'automat|workflow',
    'AI chatbots and voice assistants': r'chatbot|\bai\b|artificial intelligence|voice assistant|virtual agent',
    'website and software maintenance': r'maintenance|support services|hosting and support',
    'lead capture and follow-up': r'lead (?:capture|management)|follow-up',
    'cloud infrastructure': r'cloud|hosting|\baws\b|azure',
}
MONTHS = '(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\\.?'
DUE = re.compile(r'(?i)(?:due|deadline|closes?|closing|submit(?:ted)?(?: by)?|no later than|responses? (?:are )?due)[^.\n]{0,40}?((?:' + MONTHS + r' \d{1,2},? \d{4})|\d{1,2}/\d{1,2}/\d{4}|\d{4}-\d{2}-\d{2})')

def classify(n): return next(name for floor, name in CLASSES if n >= floor)
def parse_date(s):
    s = s.replace('Sept', 'Sep').replace('sept', 'sep').replace('.', '').replace(',', '')
    for f in ('%B %d %Y', '%b %d %Y', '%m/%d/%Y', '%Y-%m-%d'):
        try: return datetime.strptime(s.strip().title() if f.startswith('%B') or f.startswith('%b') else s.strip(), f)
        except ValueError: pass
    return None
def deadline(text, published_line=''):
    if published_line:
        try: return datetime.fromisoformat(published_line.replace('Z', '+00:00')).replace(tzinfo=None)
        except ValueError: pass
    m = DUE.search(text)
    return parse_date(m[1]) if m else None
def opportunity(v, text, url, published=0, now=None, due_line=''):
    """Score one record with a published request or partner need. Every factor says why it got its points."""
    now = now or time.time(); f = []
    def add(name, pts, mx, why): f.append(dict(factor=name, points=pts, max=mx, why=why))
    host = (urlsplit(url).hostname or '').lower().removeprefix('www.')
    if v.get('intent') == 'request':
        formal = re.search(r'(?i)\b(?:rfp|rfq|rfi|request for (?:proposals?|quotes?|qualifications|information)|solicitation|invitation (?:to|for) bid|bids? due)\b', text)
        add('Explicit buying intent', 30 if formal else 24, 30, 'Formal published request' if formal else 'Published request without a formal solicitation')
    elif v.get('intent') == 'partner':add('Explicit buying intent', 20, 30, 'Published partner or subcontractor request')
    else:add('Explicit buying intent', 0, 30, 'No published buying intent')
    words = SERVICE_WORDS.get(v.get('service', ''), '')
    add('Service compatibility', 20 if words and re.search(words, text, re.I) else 12 if v.get('service') else 0, 20,
        ('Source names ' if words and re.search(words, text, re.I) else 'Model matched ') + (v.get('service') or 'no service'))
    budget = re.search(r'(?i)(?:budget(?:ed)?|not[- ]to[- ]exceed|estimated (?:contract )?value|funding (?:of|up to)|maximum (?:contract )?(?:value|amount))[^.\n]{0,60}?\$\s?[\d,.]+(?:\s?(?:k|m|million|thousand))?', text)
    amount = re.search(r'\$\s?\d[\d,.]*(?:\s?(?:k|m|million|thousand))?', text)
    add('Budget evidence', 15 if budget else 7 if amount else 0, 15,
        'Published budget: ' + budget[0][:80] if budget else 'Amount mentioned, not confirmed as a budget: ' + amount[0] if amount else 'No budget published')
    emails = re.findall(r'[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[A-Za-z]{2,24}', text)
    named = re.search(r'(?:[Cc]ontact|[Pp]rocurement [Oo]fficer|[Bb]uyer|[Cc]ontracting [Oo]fficer|[Pp]oint of [Cc]ontact)\s*(?:person)?\s*[:\-–]?\s*((?:Mr\.|Ms\.|Mrs\.|Dr\.)?\s?[A-Z][a-z]+(?: [A-Z]\.)? [A-Z][a-zA-Z\'-]+)', text)
    add('Decision-maker availability', 10 if named else 6 if emails else 0, 10, 'Named contact: ' + named[1] if named else 'Published email only' if emails else 'No contact published')
    if published:
        days = (now - published) / 86400
        pts = 10 if days <= 7 else 7 if days <= 30 else 4 if days <= 90 else 1
        add('Opportunity freshness', pts, 10, f'Published {int(days)} days ago')
    else:add('Opportunity freshness', 3, 10, 'Publication date unknown')
    due = deadline(text, due_line)
    if due:
        days = (due.timestamp() - now) / 86400
        pts = 0 if days < 0 else 10 if days <= 14 else 7 if days <= 30 else 4 if days <= 60 else 2
        add('Project urgency', pts, 10, ('Deadline passed ' if days < 0 else f'Due in {int(days)} days · ') + due.strftime('%Y-%m-%d'))
    else:add('Project urgency', 0, 10, 'No deadline published')
    own = [e for e in emails if host and (e.split('@')[1].lower() == host or e.split('@')[1].lower().endswith('.' + host) or host.endswith('.' + e.split('@')[1].lower()))]
    add('Contact verification', 5 if own else 2 if emails else 0, 5, 'Email on the buyer\'s own domain: ' + own[0] if own else 'Email on a different domain' if emails else 'No email to verify')
    total = sum(x['points'] for x in f)
    return dict(track='Opportunity', total=total, cls=classify(total), factors=f)
def evaluate(c, v, text, find, due_line=''):
    """Pick the track for a pipeline record. Prospects keep their discovery score and are labelled as having no buying intent."""
    if v.get('intent') in ('request', 'partner'):
        return opportunity(v, text, find['url'], find['published'] or 0, due_line=due_line)
    p = c.execute('select score,tier from d10_prospects where fid=?', (find['id'],)).fetchone() if c.execute("select 1 from sqlite_master where name='d10_prospects'").fetchone() else None
    return dict(track='Prospect', total=p['score'] if p else None, cls=(p['tier'] if p else 'Not scored'),
                note='Unsolicited company. No published buying intent. Score reflects fit signals only.', factors=[])
