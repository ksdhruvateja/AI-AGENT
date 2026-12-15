"""Phase 4 tests: Agents 05, 11, 12, pricing, optional packages (with and without them). No network, Ollama or Gmail."""
import desk as d, solutions as s, analytics as an, extras as x, pipeline as p, knowledge as k, agents as ag, models as mm, relations as r
import tempfile, unittest, json, io, zipfile, time, base64
from pathlib import Path
from unittest.mock import patch, MagicMock

DESIGN = dict(problems=['Quote requests arrive by phone and email and are retyped'], requirements=[
    dict(text='Online quote request form that feeds their job list', source='Customer reply #1', kind='functional'),
    dict(text='Integrate with QuickBooks Online', source='inferred', kind='technical')],
    categories=['Workflow automation', 'SAP implementation'], architecture='A web form posts to a small service that writes to the job list. Reduces errors by 40%.',
    integrations=['Email'], automation=['Acknowledge every request'], risks=['We are ISO 9001 certified so risk is low.'], resources=['Account Owner'],
    complexity='medium', questions=['Which system holds the job list?', 'Who approves quotes?'], roadmap=[dict(phase='Discovery', outcome='Confirmed workflow'),
    dict(phase='Build', outcome='Form and routing live')], upsell=['Follow-up automation'], summary='Online intake for Acme Fab.')
NARR = {kk.lower().replace(' ', '_').replace('-', '_'): f'{kk} for Acme Fab: the team retypes quote requests today.' for kk in s.WRITTEN}
NARR['executive_summary'] = 'Acme Fab retypes quote requests. We have delivered 50 similar projects for clients such as Boeing. Online intake removes the retyping.'
def fake(name, prompt, limit=220, schema=None, ctx=4096):
    if schema is s.SOLUTION: return json.dumps(DESIGN)
    if schema is s.NARRATIVE: return json.dumps(NARR)
    raise OSError('no model in tests')

class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        d.HOME = Path(tmp.name); d.init(); d.account = 'owner@omnipro.example.net'; d.password = 'x' * 16
        for t in [patch.object(mm, 'loaded', return_value=[]), patch.object(mm, 'installed', return_value={'qwen3.5:4b', 'qwen3.5:9b'}), patch.object(d, 'smtp', return_value=MagicMock())]:
            t.start(); self.addCleanup(t.stop)
        d.action(dict(op='add', email='maria@acme-fab.com', person='Maria Delgado', company='Acme Fab', need='Quote intake'))
        with d.db() as c:
            self.lid = c.execute('select id from leads').fetchone()[0]
            r.account(c, c.execute('select * from leads').fetchone(), d.now())
            c.execute("insert into conversations(lid,token,sender,subject,body,received,intent,action9) values(?,?,?,?,?,?,?,?)",
                      (self.lid, 't1', d.account, 'Re', 'Please send a proposal. Our quote requests come by phone and email and we retype them into the job list.', d.now(), 'Other', 'Proposal · rule'))
            c.execute("insert into proposal_requests(lid,company,conversation,need,created) values(?,?,?,?,?)", (self.lid, 'acme-fab.com', 1, 'Please send a proposal for online quote intake', d.now()))

class Agent05(Base):
    def test_design_traces_and_flags(self):
        with patch.object(d, 'ollama', side_effect=fake): i = s.design(d, 'acme-fab.com')
        with d.db() as c: row = c.execute('select * from solutions5 where id=?', (i,)).fetchone()
        v = json.loads(row['design']); flags = json.loads(row['flags'])
        self.assertNotIn('[VERIFY]', v['requirements'][0]['text'])                 # traced to the customer's reply
        self.assertIn('[VERIFY]', v['requirements'][1]['text'])                     # inferred
        self.assertIn('[VERIFY]', v['architecture']); self.assertIn('[VERIFY]', v['risks'][0])   # 40%, ISO 9001
        self.assertTrue(any('delivery capacity' in f for f in flags)); self.assertTrue(any('No approved capability' in f for f in flags))
    def test_design_without_model(self):
        with patch.object(d, 'ollama', side_effect=OSError('down')): i = s.design(d, 'acme-fab.com')
        with d.db() as c: row = c.execute('select * from solutions5 where id=?', (i,)).fetchone()
        self.assertIn('rules', row['engine']); self.assertTrue(json.loads(row['design'])['questions'])

class Agent11(Base):
    def test_sixteen_sections_verify_versions_export_approval(self):
        with patch.object(d, 'ollama', side_effect=fake): n = s.tick(d, wait=True)
        self.assertEqual(n, 1)
        with d.db() as c:
            pr = c.execute('select * from proposal_docs').fetchone(); self.assertEqual(c.execute('select state from proposal_requests').fetchone()[0], 'Draft ready')
        secs = json.loads(pr['sections'])
        self.assertEqual([h for h, _ in secs], s.SECTIONS)
        body = dict(secs)
        self.assertIn('[VERIFY]', body['Executive summary'])                        # 50 projects, Boeing
        self.assertIn('Pricing, discounts and payment terms are decided by owner', body['Commercial breakdown'])
        self.assertIn('[VERIFY] rate', body['Commercial breakdown'])                # no reference rates yet
        self.assertIn('R1', body['Compliance matrix']); self.assertIn('Phase 2: Build', body['Delivery roadmap'])
        self.assertNotRegex(json.dumps(secs), r'\$\d')                              # no invented price
        with self.assertRaisesRegex(ValueError, 'VERIFY'): d.action(dict(op='solutions', sub='approve', id=pr['id'], pricing=True))
        files = d.action(dict(op='solutions', sub='export', id=pr['id']))
        self.assertTrue(files['docx'].endswith('-DRAFT.docx'))
        self.assertEqual(Path(files['pdf']).read_bytes()[:5], b'%PDF-')
        self.assertIn('word/document.xml', zipfile.ZipFile(files['docx']).namelist())
        # owner edits every section with markers -> new versions; then approval
        cur = pr['id']
        for h, t in secs:
            if '[VERIFY]' in t: cur = d.action(dict(op='solutions', sub='edit', id=cur, section=h, text=t.replace('[VERIFY]', '').replace('  ', ' ')))
        v = d.action(dict(op='solutions', sub='view', id=cur)); self.assertGreater(v['version'], 2); self.assertEqual(len(v['history']), v['version'])
        with self.assertRaisesRegex(ValueError, 'pricing'): d.action(dict(op='solutions', sub='approve', id=cur))
        d.action(dict(op='solutions', sub='approve', id=cur, pricing=True))
        files = d.action(dict(op='solutions', sub='export', id=cur)); self.assertNotIn('DRAFT', files['pdf'])
        with d.db() as c: self.assertEqual(c.execute("select count(*) from mail").fetchone()[0], 0)   # nothing sent

    def test_proposal_versions_continue_from_highest_existing_number(self):
        with d.db() as c:
            blank = json.dumps([(h, '') for h in s.SECTIONS])
            c.execute("insert into proposal_docs(company,title,version,sections,state,created) values('acme-fab.com','Proposal for Acme',1,?,'Draft',?)", (blank, d.now()))
            c.execute("insert into proposal_docs(company,title,version,sections,state,created) values('acme-fab.com','Proposal for Acme',3,?,'Draft',?)", (blank, d.now()))
            pid = c.execute("select id from proposal_docs where company='acme-fab.com' and version=3").fetchone()[0]
        new = d.action(dict(op='solutions', sub='edit', id=pid, section='Executive summary', text='Updated summary.'))
        with d.db() as c:
            self.assertEqual(c.execute('select version from proposal_docs where id=?', (new,)).fetchone()[0], 4)
    def test_revision_feedback(self):
        with patch.object(d, 'ollama', side_effect=fake): a = s.build(d, 'acme-fab.com'); b = s.build(d, 'acme-fab.com', 'They want phase 1 only')
        v = d.action(dict(op='solutions', sub='view', id=b)); self.assertEqual(v['version'], 2); self.assertIn('phase 1 only', v['note'])
    def test_model_down_template(self):
        with patch.object(d, 'ollama', side_effect=OSError('down')): i = s.build(d, 'acme-fab.com')
        v = d.action(dict(op='solutions', sub='view', id=i)); self.assertIn('template', v['engine'])
        self.assertEqual(dict(v['sections'])['Executive summary'], '[VERIFY] Write this section.')
    def test_rfp_text(self):
        rfp = ('1. The vendor shall provide an online request form.\n2. The system must integrate with the city permit database via API.\n'
               '3. Proposers must submit a W-9 and a Certificate of Insurance.\nProposals are due January 15, 2027 at 2:00 PM.\n')
        out = d.action(dict(op='solutions', sub='rfp', company='acme-fab.com', name='City RFP', text=rfp))
        self.assertEqual(out['requirements'], 3); self.assertIn('W-9', out['documents'])
        self.assertTrue(any(z['date'] == '2027-01-15' for z in out['deadlines']))
        with d.db() as c: kinds = [q['kind'] for q in json.loads(c.execute('select requirements from rfp_docs').fetchone()[0])]
        self.assertEqual(kinds, ['functional', 'technical', 'submission'])
    def test_rfp_pdf(self):
        pdf = x.pdf('RFP', [('Scope', 'The contractor shall deliver a scheduling portal for residents.')])
        out = d.action(dict(op='solutions', sub='rfp', company='acme-fab.com', name='rfp.pdf', data=base64.b64encode(pdf).decode()))
        if x.HAVE['pypdf']: self.assertEqual(out['requirements'], 1)

class Pricing(Base):
    def test_reference_rates_and_deals_median_premium(self):
        svc = 'workflow automation'
        with d.db() as c:
            for u, v in (('https://a.com/r', '100'), ('https://b.com/r', '120')):
                c.execute("insert into prices9(service,url,rate,observed,note) values(?,?,?,?,?)", (svc, u, v, time.strftime('%Y-%m-%d'), 'owner'))
            self.assertFalse(s.price(d, c, svc)['ok'])
        d.action(dict(op='solutions', sub='deal', state='Won', service=svc, rate=140, hours=40, value=5600, company='acme-fab.com'))
        with d.db() as c: pr = s.price(d, c, svc)
        self.assertTrue(pr['ok']); self.assertEqual(pr['median'], '120.00'); self.assertEqual(pr['rate'], str(120 + pr['premium']) + '.00')
    def test_pipeline_pricing_never_searches(self):
        with d.db() as c: c.execute("delete from settings where k='search7'")
        with patch.object(p, 'search', side_effect=AssertionError('searched')):
            v = p.pricing(d, 'workflow automation', 'acme-fab.com', 'Acme Fab')
        self.assertIn('Search-engine rate lookups are off', ' '.join(v['rateIssues']))

class Agent12(Base):
    def test_metrics_reports_recommendations(self):
        now = d.now()
        with d.db() as c:
            for i in range(25): c.execute("insert into mail(lid,subject,body,state,created,due,sent,mid,step) values(?,?,?,?,?,?,?,?,0)", (self.lid, 's', 'b', 'Accepted', now - 3600, 0, now - 3600, f'<m{i}>'))
            c.execute("insert into suppression(email,reason,source,ts) values('x@y.com','Bounced','inbox',?)", (now - 100,))
            c.execute("insert into deals(lid,fid,value,kind,ts,state,opened,closed,source,industry) values(0,0,5000,'Deal',?,'Won',?,?,'OpenStreetMap','Manufacturing')", (now, now - 10 * 86400, now - 50))
        with d.db() as c: m = an.metrics(c, now - 86400, now + 1)
        self.assertEqual((m['sent'], m['replies'], m['positive'], m['won'], m['bounces']), (25, 1, 1, 1, 1))
        self.assertEqual((m['contacted'], m['positiveRate']), (1, 100.0)); self.assertEqual(m['cycleDays'], 10.0)   # per company, not per message; self.assertEqual(m['revenueByIndustry'], {'Manufacturing': 5000.0})
        self.assertEqual(an.tick(d), 3); self.assertEqual(an.tick(d), 0)            # daily, weekly, monthly once
        out = d.action(dict(op='analytics')); self.assertEqual(len(out['reports']), 3)
        self.assertTrue(all(r['data']['recommendations'] for r in out['reports']))
    def test_decline_detected(self):
        m = dict(sent=30, positiveRate=2.0, bounceRate=4.0, checked=0, qualificationRate=None)
        rec = an.recommend(m, dict(positiveRate=10.0), dict(segments=[], followups=[], agents=[]))
        self.assertTrue(any('fell from 10.0%' in z for z in rec)); self.assertTrue(any('over 3%' in z for z in rec))
    def test_registry(self):
        a = {z['id']: z for z in d.action(dict(op='agents', sub='dashboard'))['agents']}
        self.assertEqual({i: a[i]['build'] for i in ('05', '11', '12')}, dict.fromkeys(('05', '11', '12'), 'Built'))
        self.assertEqual(a['05']['model'], 'qwen3.5:9b')

class Extras(unittest.TestCase):
    """Each optional package, and its standard-library fallback (simulated by hiding the package)."""
    def both(self, name, fn):
        fn()
        with patch.dict(x.HAVE, {name: None}): fn()
    def test_phone(self):
        self.both('phonenumbers', lambda: (self.assertEqual(x.phone('(214) 215-3300'), '+12142153300'), self.assertEqual(x.phone('123-456-7890'), ''),
                                           self.assertEqual(x.phone_label('+12142153300'), '(214) 215-3300')))
    def test_domain(self):
        self.both('tldextract', lambda: (self.assertEqual(x.registered('shop.acme.co.uk'), 'acme.co.uk'), self.assertEqual(x.registered('www.a.b.acme.com'), 'acme.com')))
    def test_duplicates(self):
        def f():
            self.assertTrue(x.same_company('Acme Fabrication, LLC', 'ACME FABRICATION INC.'))
            self.assertTrue(x.same_company('Smith & Sons Plumbing', 'Smith and Sons Plumbing Co'))
            self.assertFalse(x.same_company('Shop 1', 'Shop 11')); self.assertFalse(x.same_company('Acme', 'Zenith Tools'))
        self.both('rapidfuzz', f)
    def test_dates(self):
        def f():
            got = {d.strftime('%Y-%m-%d') for _, d in x.find_dates('Bids due January 15, 2027. Questions by 12/20/2026. Call us next week.')}
            self.assertEqual(got, {'2027-01-15', '2026-12-20'})
        self.both('dateparser', f)
    def test_html(self):
        page = '<nav>Menu</nav><script>x()</script><p>We build <b>forms</b>.</p><a href="/contact">Contact us</a>'
        self.both('bs4', lambda: (self.assertEqual(x.visible_text(page).split(), ['We', 'build', 'forms', '.', 'Contact', 'us']) if x.HAVE['bs4'] is None
                                  else self.assertIn('forms', x.visible_text(page)), self.assertEqual(x.links(page, 'https://a.com/x')[0], ('https://a.com/contact', 'Contact us'))))
    def test_documents(self):
        def f():
            dx = x.docx('T', [('Scope', 'Line one\n- bullet')]); self.assertIn('Line one', zipfile.ZipFile(io.BytesIO(dx)).read('word/document.xml').decode())
            self.assertTrue(x.pdf('T', [('Scope', 'Line (one)')]).startswith(b'%PDF-'))
        self.both('docx', f); self.both('reportlab', f)
    def test_pdf_roundtrip(self):
        if not x.HAVE['pypdf']: self.skipTest('pypdf not installed')
        for name in ('reportlab', 'none'):
            with patch.dict(x.HAVE, {'reportlab': None} if name == 'none' else {}):
                self.assertIn('scheduling portal', x.pdf_text(x.pdf('T', [('Scope', 'The contractor shall deliver a scheduling portal.')])))
    def test_status(self):
        self.assertEqual(set(x.status()), {'phonenumbers', 'tldextract', 'rapidfuzz', 'dateparser', 'bs4', 'lxml', 'docx', 'reportlab', 'pypdf', 'playwright', 'dns'})

if __name__ == '__main__': unittest.main()
