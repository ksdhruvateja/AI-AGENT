"""End-to-end simulation (owner request, 12 Dec 2026): one fake company through every agent, with test data.
No network (company website and OpenStreetMap are simulated), no Ollama (a scripted local model answers by prompt),
and Gmail is mocked (SMTP object). Nothing is sent anywhere.

Stages: discovery (01) -> research (02) -> contacts (03) -> scoring (04) -> draft (05/06) -> review -> approval and queue (07)
-> mocked send -> simulated reply "interested" (09) -> meeting slots, customer choice, confirmation, brief (10)
-> "send a proposal" (09 -> 05 -> 11) -> relationship record (17) -> performance report (12)
-> Chief AI Manager answering "show me everything the agents did today" (19).
"""
import desk as d, discovery as dv, pipeline as p, outreach as o, relations as r, solutions as s, analytics as an, chief as ch, agents as ag, models as mm, intelligence
import tempfile, unittest, json, time, re, os
from pathlib import Path
from unittest.mock import patch, MagicMock
from check10 import mock_map_worker

SITE = {
 'https://www.harborlinefab.com/': '''<html><head><title>Harborline Fabrication | Custom Steel Fabrication in Garland, TX</title>
 <meta name="viewport" content="width=device-width"><script type="application/ld+json">{"@type":"LocalBusiness","name":"Harborline Fabrication",
 "address":{"addressLocality":"Garland","addressRegion":"TX"},"telephone":"(214) 215-3300"}</script></head><body>
 <h1>Custom steel fabrication and CNC machining</h1>
 <p>We fabricate structural steel, railings and machined parts for contractors across North Texas.</p>
 <p>To request a quote, email your drawings and quantities to quotes@harborlinefab.com and our estimating team will reply.</p>
 <a href="/contact">Contact</a> <a href="/about">About</a></body></html>''',
 'https://www.harborlinefab.com/contact': '''<html><body><h1>Contact Harborline Fabrication</h1><p>Request a quote: email quotes@harborlinefab.com or call (214) 215-3300.</p>
 <p>Harborline Fabrication, 1200 Industrial Blvd, Garland, TX 75041</p><p>Careers: careers@harborlinefab.com</p></body></html>''',
 'https://www.harborlinefab.com/about': '''<html><body><h1>About us</h1><p>Family owned since 1998. Dana Whitfield, President, leads our team of 40 fabricators.</p>
 <p>Contact Dana Whitfield at dana@harborlinefab.com.</p></body></html>''',
 'https://www.harborlinefab.com/robots.txt': 'User-agent: *\nAllow: /\n',
}
OSM = dict(elements=[dict(type='node', id=990001, lat=32.9126, lon=-96.6389, tags={'name': 'Harborline Fabrication', 'craft': 'metal_construction',
    'website': 'https://www.harborlinefab.com/', 'addr:city': 'Garland', 'addr:state': 'TX', 'addr:postcode': '75041', 'phone': '+1 214-215-3300'})])
def fake_request(url, limit=0, timeout=0):
    u = url if url in SITE else url.split('?')[0].rstrip('/') + ('/' if url.rstrip('/').count('/') == 2 else '')
    if u not in SITE: raise ValueError('HTTP 404')
    return SITE[u].encode(), u

PROMPTS = []
DRAFT = ('Hi Dana,\n\nYour site asks contractors to email drawings and quantities to request a quote, and your estimating team replies.\n\n'
         'At OmniDesk we could set up an online quote form that sends each drawing and quantity into one CRM record, '
         'so the estimating team sees every request with its files in one place. As an example, a contractor could upload a railing drawing '
         'and get an automatic confirmation that the request arrived.\n\nWould it help if I showed you a short example with one of your own sample drawings?')
def model(name, prompt, limit=220, schema=None, ctx=4096):
    PROMPTS.append((name, prompt[:90].replace('\n', ' ')))
    pl = prompt.lower()
    if schema is intelligence.SCHEMA or (schema == 'json' and '"pass"' in prompt): return json.dumps({'pass': True, 'reason': 'Factual, specific, one question.'})
    if schema is dv.QUAL or "'kind'" in json.dumps(schema or {}) and 'competitor' in json.dumps(schema or {}):
        return json.dumps(dict(company='Harborline Fabrication', industry='steel fabrication', reason='The shop lacks an online system and struggles with quote requests.',
                               quote='To request a quote, email your drawings and quantities to quotes@harborlinefab.com and our estimating team will reply.',
                               kind='company', competitor=False, size='small'))
    if schema is s.SOLUTION: return json.dumps(dict(problems=['Quote requests arrive by email with drawings'], requirements=[
        dict(text='Online quote request form with drawing upload', source='Customer reply', kind='functional'),
        dict(text='Each quote request creates a CRM record', source='Customer reply', kind='technical')], categories=['Workflow automation', 'ERP and CRM systems'],
        architecture='A web form posts drawings and quantities to a small service that creates a CRM record and notifies the estimating team.',
        integrations=['Email'], automation=['Confirmation to the contractor'], risks=['File sizes of drawings'], resources=['Account Owner'], complexity='medium',
        questions=['Which CRM or system holds quotes today?', 'Who approves quotes?'], roadmap=[dict(phase='Discovery', outcome='Confirmed workflow'), dict(phase='Build', outcome='Form and CRM live')],
        upsell=['Follow-up reminders'], summary='Online quote intake for Harborline.'))
    if schema is s.NARRATIVE: return json.dumps({k.lower().replace(' ', '_').replace('-', '_'): f'{k}: Harborline asks contractors to email drawings for quotes. The online form sends each request to the CRM.' for k in s.WRITTEN})
    if 'subject lines' in pl: return json.dumps(dict(subjects=['Quote requests at Harborline Fabrication', 'Drawings and quotes at Harborline']))
    if 'return json {"pass"' in pl or '"pass":true' in pl: return json.dumps({'pass': True, 'reason': 'Specific, factual, one question.'})
    if schema and 'products_services' in json.dumps(schema):
        return json.dumps(dict(products_services='Structural steel, railings and CNC parts.', digital_presence='Quote requests by email with drawings.', challenges=[], opportunities=['Online quote form feeding a CRM'],
                               relevance='Quote intake by email.', confidence='medium'))
    if schema and 'label' in json.dumps(schema): return json.dumps(dict(label='Interested'))
    if schema and 'index' in json.dumps(schema): return json.dumps(dict(index=-1))
    if 'classify' in pl and 'buyer' in pl: return json.dumps(dict(buyer='Harborline Fabrication', quote='To request a quote, email your drawings and quantities to quotes@harborlinefab.com and our estimating team will reply.', service=8, intent='local', reason='Quote intake by email'))
    if limit >= 300 or 'write' in pl or 'draft' in pl: return DRAFT
    if 'internal planning' in pl or 'advising owner' in pl: return 'Offer: online quote form feeding a CRM. Objection: they may like email; test with one sample drawing. Next step: offer a short example.'
    return json.dumps({})

class Simulation(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        mock_map_worker(self)
        d.HOME = Path(tmp.name); d.init(); dv.robots.clear(); dv.flip = False; PROMPTS.clear()
        d.account = 'owner@omnipro.example.net'; d.password = 'x' * 16; d.scan = d.now()
        d.action(dict(op='settings', postal='100 Main St, Dallas TX 75201'))
        self.smtp = MagicMock()
        for t in [patch.object(dv.ev, 'request', side_effect=fake_request), patch.object(dv, 'rendered', return_value=None), patch.object(dv, 'overpass', return_value=OSM),
                  patch.object(mm, 'loaded', return_value=[]), patch.object(mm, 'installed', return_value={'qwen3.5:4b', 'qwen3.5:9b', 'qwen3-embedding:0.6b'}),
                  patch.object(d, 'ollama', side_effect=model), patch.object(d, 'smtp', return_value=self.smtp),
                  patch.object(o, 'next_open', lambda t, z: t), patch.object(o, 'inbox_fresh', lambda a: True)]:
            t.start(); self.addCleanup(t.stop)
        with d.db() as c:
            c.execute('delete from d10_osm where id not in (select min(id) from d10_osm)')                     # one search: Manufacturing near the first metro
            c.execute("update d10_osm set metro='Dallas TX',lat=32.7767,lon=-96.797")
    def log(self, stage, ok, detail):
        self.report.append((stage, 'OK' if ok else 'FAILED', detail)); print(f'{stage:<34} {"OK" if ok else "FAILED":<7} {detail}')
    def test_full_journey(self):
        self.report = []
        d.action(dict(op='campaign', mode='d10', sub='toggle', on=True))
        for _ in range(6): p.tick(d)
        with d.db() as c:
            pr = c.execute('select * from d10_prospects').fetchone()
            k = c.execute('select * from contacts where domain=? and active=1', (pr['domain'],)).fetchone() if pr else None
        self.assertIsNotNone(pr, 'discovery saved no prospect')
        self.log('01 discovery (OpenStreetMap)', True, f"{pr['company']} · {pr['city']}, {pr['state']} {pr['postcode']} · location from {pr['loc_source']}")
        self.log('02/03 research and contacts', bool(k), f"active contact {k['email'] if k else None} ({k['role'] if k else ''})")
        self.log('04 scoring', pr['score'] >= 70, f"score {pr['score']} ({pr['tier']}) · reason: {pr['reason']}")
        self.assertFalse(dv.deficit(pr['reason'])); self.assertGreaterEqual(pr['score'], 70)
        self.assertNotEqual(k['email'], 'careers@harborlinefab.com')
        for _ in range(8):
            p.tick(d)
            with d.db() as c:
                w = c.execute('select * from work7').fetchone()
            if w and w['state'] in ('Draft ready', 'Blocked', 'Failed'): break
        with d.db() as c:
            w = c.execute('select * from work7').fetchone(); dr = c.execute('select * from drafts6').fetchone()
            rv = c.execute('select result from reviews8').fetchone()
        self.log('05/06 draft', bool(dr), f"work7 state {w['state'] if w else None} · {len(dr['body'].split()) if dr else 0} words")
        self.log('review (reviewer)', bool(rv and rv[0] == '[]'), f"review result {rv[0] if rv else None}")
        self.assertTrue(dr and rv and rv[0] == '[]', [x for x in PROMPTS][-6:])
        o.tick(d)
        ap = d.action(dict(op='outreach', sub='status'))['approvals']
        self.log('07 approval request', bool(ap) and ap[0]['state'] == 'Waiting', f"subject '{ap[0]['subject'] if ap else ''}' to {ap[0]['email'] if ap else ''}")
        self.assertTrue(ap)
        d.action(dict(op='outreach', sub='approve', id=ap[0]['id']))
        d.enabled = True
        with d.db() as c: c.execute('update mail set due=0')
        d.scan = d.now(); d.deliver(); d.enabled = False
        with d.db() as c: m = c.execute('select * from mail').fetchone(); seq = c.execute('select * from sequences').fetchone()
        sent_msg = self.smtp.send_message.call_args.args[0] if self.smtp.send_message.called else None
        self.log('07 queue + mocked Gmail send', m['state'] == 'Accepted', f"state {m['state']} · agent {m['agent']} · approved by {m['approved']} · List-Unsubscribe {'yes' if sent_msg and sent_msg['List-Unsubscribe'] else 'no'} · sequence step {seq['step'] if seq else None}")
        self.assertEqual(m['state'], 'Accepted')
        # ---- reply "interested"
        with d.db() as c:
            lead = c.execute('select * from leads where id=?', (m['lid'],)).fetchone()
            c.execute("update leads set status='Replied' where id=?", (lead['id'],))
            cid = c.execute("insert into conversations(lid,token,sender,subject,body,received,intent,linked,refs) values(?,?,?,?,?,?,?,1,?)",
                            (lead['id'], 'r1', d.account, 'Re: ' + m['subject'], "Sounds good, I'm interested. Tell me more.", d.now(), 'Interested', m['mid'])).lastrowid
        r.tick(d)
        with d.db() as c: conv = c.execute('select * from conversations where id=?', (cid,)).fetchone(); mt = c.execute('select * from meetings').fetchone()
        self.log('09 reply desk (interested)', conv['action9'].startswith('Interested'), f"{conv['action9']} · {conv['done9']}")
        slots = json.loads(mt['proposed']) if mt else []
        self.log('10 meeting slots proposed', len(slots) == 3, ' | '.join(r.label_time(t, r.OFFICE) for t in slots))
        chosen = slots[0]; from datetime import datetime
        dd = datetime.fromtimestamp(chosen, r.OFFICE)
        with d.db() as c:
            c.execute("insert into conversations(lid,token,sender,subject,body,received,intent) values(?,?,?,?,?,?,?)",
                      (lead['id'], 'r2', d.account, 'Re: times', f"{dd:%A} at {dd.hour % 12 or 12} {'am' if dd.hour < 12 else 'pm'} works. Also, please send a proposal for the quote form.", d.now(), 'Meeting'))
        r.tick(d)
        with d.db() as c: mt = c.execute('select * from meetings order by id').fetchone()
        self.log('10 customer chose a time', mt['state'] == 'Customer chose', f"{mt['state']} · {r.label_time(mt['starts'], r.OFFICE) if mt['starts'] else ''}")
        d.action(dict(op='relations', sub='confirm', id=mt['id'], confirmed=True))
        with d.db() as c: c.execute('update meetings set starts=? where id=?', (d.now() + 3600, mt['id']))
        r.tick(d)
        with d.db() as c: mt = c.execute('select * from meetings where id=?', (mt['id'],)).fetchone(); esc = [x['kind'] for x in c.execute("select kind from escalations")]
        self.log('10 confirmed + brief', bool(mt['brief']), f"state {mt['state']} · brief {len(mt['brief'].splitlines())} lines · escalations {esc}")
        # ---- proposal
        s.tick(d, wait=True)
        with d.db() as c: pd = c.execute('select * from proposal_docs').fetchone(); preq = c.execute('select state from proposal_requests').fetchone()
        secs = json.loads(pd['sections']) if pd else []
        files = d.action(dict(op='solutions', sub='export', id=pd['id'])) if pd else {}
        self.log('05/11 proposal draft', len(secs) == 16, f"{len(secs)} sections · {s.markers(secs)} [VERIFY] · request {preq[0] if preq else None} · files {', '.join(Path(f).name for f in files.values())}")
        self.assertEqual(len(secs), 16)
        # ---- relationship
        key = o.company_key(lead['email'])
        acct = d.action(dict(op='relations', sub='account', company=key))
        self.log('17 relationship record', acct['account']['stage'] in ('Meeting', 'Engaged'), f"stage {acct['account']['stage']} · {len(acct['stakeholders'])} stakeholders · {len(acct['commitments'])} commitments · {len(acct['conversations'])} replies · {len(acct['mail'])} mails")
        # ---- performance report
        rep = d.action(dict(op='analytics'))['today']
        self.log('12 performance (today)', rep['sent'] == 1 and rep['positiveRate'] == 100.0, f"sent {rep['sent']} · companies replied {rep['replies']} · positive {rep['positive']} ({rep['positiveRate']}%) · meetings {rep['meetings']} · proposals {rep['proposals']}")
        self.assertEqual(rep['positiveRate'], 100.0)
        self.assertGreaterEqual(len(acct['commitments']), 2)
        # ---- chief
        ans = d.action(dict(op='chief', sub='ask', q='show me everything the agents did today'))
        self.log('19 Chief AI Manager', ans['intent'] == 'today', ans['answer'].splitlines()[0])
        print('\n' + ans['answer'])
        self.assertIn('Today:', ans['answer'])
        for a_ in ('01', '04', '06', '07', '09', '10', '11', '17'): self.assertRegex(ans['answer'], rf'• {a_} ', a_)
        self.assertEqual(self.smtp.send_message.call_count, 1)                    # exactly one (mocked) send: the approved first email
        with d.db() as c: self.assertEqual(c.execute("select count(*) from mail where state='Accepted'").fetchone()[0], 1)
        Path(os.environ.get('E2E_OUT', str(d.HOME / 'e2e.json'))).write_text(json.dumps(dict(stages=self.report, chief=ans['answer'], prompts=len(PROMPTS)), indent=1))

if __name__ == '__main__': unittest.main()
