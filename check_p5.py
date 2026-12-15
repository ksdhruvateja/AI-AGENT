"""Phase 5 tests: Agents 13, 14, 15, 16, 18. No network, Ollama or Gmail (pages are faked)."""
import desk as d, enterprise as en, procurement as pc, discovery as dv, agents as ag, models as mm, extras as x
import tempfile, unittest, json, time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from unittest.mock import patch, MagicMock

LIST = '''<html><body><h1>Bid Postings</h1>
<a href="/Bids.aspx?bidID=101">RFP 2027-04 Citizen Request Management Software</a>
<a href="/Bids.aspx?bidID=102">Bid 2027-05 Street Paving Phase 2</a>
<a href="https://www.bidnetdirect.com/texas/city">Register on BidNet Direct</a></body></html>'''
def due_in(days): return (datetime.now() + timedelta(days=days)).strftime('%B %d, %Y') + ' 2:00 PM'
PAGES = {}
def fake_get(u):
    for k, v in PAGES.items():
        if u.startswith(k): return v, u
    raise ValueError('HTTP 404')
def fake_ollama(name, prompt, limit=220, schema=None, ctx=4096):
    if schema is en.NARR18: return json.dumps(dict(purpose='Refer overflow web projects to each other. We have 200 happy clients.', what_each_side_brings='They design; Omni Pro builds integrations.',
                                                   work_split='Each side owns its deliverables.', pilot='One shared project, then review.'))
    raise OSError('no model')

class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        d.HOME = Path(tmp.name); d.init(); PAGES.clear()
        for t in [patch.object(dv, 'get', side_effect=fake_get), patch.object(mm, 'loaded', return_value=[]), patch.object(mm, 'installed', return_value={'qwen3.5:4b', 'qwen3.5:9b'}),
                  patch.object(d, 'ollama', side_effect=fake_ollama)]:
            t.start(); self.addCleanup(t.stop)
        with d.db() as c:
            c.execute('delete from proc_sources')
            c.execute("insert into proc_sources(name,url,area) values('City of Testville · Bids','https://www.testville.gov/Bids.aspx','Testville, TX')")
    def prospect(self, domain, company, **kw):
        cols = dict(domain=domain, company=company, website='https://' + domain + '/', segment='Manufacturing', size='mid-market', score=50, tier='Nurture', status='Prospect', competitor=0, via='OpenStreetMap', industry='x')
        cols.update(kw)
        with d.db() as c: c.execute(f"insert into d10_prospects({','.join(cols)}) values({','.join('?' * len(cols))})", list(cols.values()))

class Agent16(Base):
    def test_scan_detail_decide_alerts(self):
        PAGES['https://www.testville.gov/Bids.aspx?bidID=101'] = f'<p>Bid Number: RFP-2027-04</p><p>Closing Date: {due_in(20)}</p><p>The City seeks a citizen request management software portal with CRM and workflow automation.</p>'
        PAGES['https://www.testville.gov/Bids.aspx?bidID=102'] = f'<p>Closes {due_in(10)}</p><p>Asphalt paving of 2 miles. Bid bond required.</p>'
        PAGES['https://www.testville.gov/Bids.aspx'] = LIST
        pc.tick(d)
        with d.db() as c:
            src = c.execute('select result from proc_sources').fetchone()[0]
            self.assertIn('2 listed · 2 new', src); self.assertIn('BidNet Direct', src)
            self.assertEqual(c.execute('select portal,kind from registrations15').fetchone()[:], ('BidNet Direct', 'State and local'))
        pc.tick(d); pc.tick(d)
        with d.db() as c: b = {r['url'][-3:]: dict(r) for r in c.execute('select * from bids16')}
        self.assertEqual(b['101']['decision'], 'Bid · owner decides'); self.assertEqual(b['101']['number'], 'RFP-2027-04')
        self.assertAlmostEqual(b['101']['due'], time.time() + 20 * 86400, delta=86400)
        self.assertEqual(b['102']['decision'], 'No-bid'); self.assertIn('Bonding required', json.loads(b['102']['reasons']))
        with d.db() as c: c.execute('update bids16 set due=? where url like ?', (int(time.time()) + 5 * 86400, '%101'))
        pc.tick(d)
        with d.db() as c: self.assertEqual([r[0] for r in c.execute("select kind from escalations")], ['Bid deadline'])
        # amendment posted later
        PAGES['https://www.testville.gov/Bids.aspx?bidID=101'] += '<p>Addendum No. 1 posted</p>'
        with d.db() as c: bid = c.execute("select * from bids16 where url like '%101'").fetchone()
        pc.check_bid(d, bid)
        with d.db() as c: self.assertIn('Bid amendment', [r[0] for r in c.execute('select kind from escalations')])
    def test_no_open_bids_page(self):
        PAGES['https://www.testville.gov/Bids.aspx'] = '<p>There are no open bid postings at this time.</p>'
        pc.tick(d)
        with d.db() as c: self.assertEqual(c.execute('select result from proc_sources').fetchone()[0], 'Page says there are no open bids')
    def test_federal_refused(self):
        for u in ('https://sam.gov/opp/1', 'https://www.army.mil/rfp', 'https://beta.sam.gov/x'):
            with self.assertRaisesRegex(ValueError, 'Federal'): d.action(dict(op='procurement', sub='source', url=u))
        self.assertEqual(pc.decide('RFP for software', 'Registration in SAM.gov is required', 0, time.time())[1], 'Excluded · federal')
        d.action(dict(op='procurement', sub='source', url='https://www.cityofexample.gov/rss', name='Example'))
    def test_unreadable_source_reports_error(self):
        pc.tick(d)
        with d.db() as c:
            self.assertEqual(c.execute('select result from proc_sources').fetchone()[0], 'Failed · Page not found (HTTP 404)')
            self.assertEqual(c.execute("select state from tasks where agent='16'").fetchone()[0], 'Failed')
    def test_rss_feed(self):
        PAGES['https://www.testville.gov/Bids.aspx'] = '<rss><channel><item><title>RFP 27-1 Website Redesign</title><link>https://www.testville.gov/bid/27-1</link></item><item><title>Holiday hours</title><link>https://www.testville.gov/n</link></item></channel></rss>'
        pc.tick(d)
        with d.db() as c: self.assertEqual([r[0] for r in c.execute('select title from bids16')], ['RFP 27-1 Website Redesign'])

class Agent15(Base):
    def test_checklist_missing_renewal_never_banking(self):
        with d.db() as c: pc.need_registration(c, 'Coupa', 'Big Distributor')
        r = d.action(dict(op='procurement', sub='status'))['registrations'][0]
        names = [z['name'] for z in r['checklist']]
        self.assertIn('Coupa Supplier Portal invitation from the buyer', names); self.assertIn('W-9 (signed, current year)', names)
        self.assertNotRegex(' '.join(names), r'(?i)\bUEI\b|SAM\.gov')
        miss = r['missing']
        d.action(dict(op='procurement', sub='document', name='W-9 (signed, current year)', have=True))
        self.assertEqual(d.action(dict(op='procurement', sub='status'))['registrations'][0]['missing'], miss - 1)
        with self.assertRaisesRegex(ValueError, 'never stored'): d.action(dict(op='procurement', sub='document', name='Remit-to address (owner enters in portal)', have=True))
        d.action(dict(op='procurement', sub='registration', id=r['id'], state='Registered', renews=int(time.time()) + 10 * 86400))
        pc.tick(d)
        with d.db() as c: self.assertEqual(c.execute("select kind from escalations").fetchone()[0], 'Registration renewal')
        self.assertFalse(hasattr(pc, 'submit')); self.assertNotIn("'submit'", Path(pc.__file__).read_text(encoding='utf8'))

class Agent1314(Base):
    def test_enterprise_supplier_page(self):
        self.prospect('bigco.com', 'BigCo Industries', size='enterprise', status='Enterprise · Agent 13')
        PAGES['https://bigco.com/suppliers'] = '<p>All suppliers must register through the SAP Ariba Network. Submit a W-9 and certificate of insurance before onboarding.</p><p>Contact supplier.relations@bigco.com</p>'
        PAGES['https://bigco.com/'] = '<a href="/suppliers">Suppliers</a><a href="/careers">Careers</a>'
        en.tick(d)
        with d.db() as c:
            e = c.execute('select * from enterprise13').fetchone()
            self.assertEqual((e['state'], e['portal']), ('Supplier page found', 'SAP Business Network'))
            self.assertIn('supplier.relations@bigco.com', e['contacts']); self.assertTrue(json.loads(e['steps']))
            self.assertEqual(c.execute('select portal,buyer from registrations15').fetchone()[:], ('SAP Business Network', 'BigCo Industries'))
    def test_partner_program_and_proposal18(self):
        self.prospect('webpeers.com', 'Web Peers', competitor=1, status='Partner candidate')
        PAGES['https://webpeers.com/partner-program'] = '<p>Join our referral and white label partner program. Partners must complete an application.</p>'
        PAGES['https://webpeers.com/'] = '<a href="/partner-program">Partners</a>'
        en.tick(d)
        with d.db() as c: p = c.execute('select * from partnerships').fetchone()
        self.assertEqual(p['stage'], 'Program published'); self.assertIn('Referral', p['program']); self.assertIn('White label', p['program'])
        i = d.action(dict(op='enterprise', sub='proposal', domain='webpeers.com'))
        with d.db() as c: doc = dict(json.loads(c.execute('select sections from partner_docs where id=?', (i,)).fetchone()[0]))
        self.assertEqual(list(doc), en.SECTIONS18)
        self.assertIn('[VERIFY]', doc['Purpose'])                                       # "200 happy clients" is not a fact
        self.assertIn('decided by Account Owner', doc['Commercial terms'])
        f = d.action(dict(op='enterprise', sub='export', id=i)); self.assertTrue(Path(f['pdf']).read_bytes().startswith(b'%PDF'))
        with d.db() as c: self.assertEqual(c.execute('select count(*) from mail').fetchone()[0], 0)
    def test_unreadable_site(self):
        self.prospect('gone.com', 'Gone Inc', size='enterprise')
        en.tick(d)
        with d.db() as c: self.assertEqual(c.execute('select state,note from enterprise13').fetchone()[:], ('Site unreadable', 'Page not found (HTTP 404)'))
    def test_stale_campaign_success_cleared(self):
        with d.db() as c:
            c.execute("update agents set last_success='Campaign · MNC · old',last_success_ts=5,done=2 where id='13'")
            c.execute("insert into watches(channel,source,active,due,last,result) values('Enterprise','x',1,0,0,'')")
            c.execute("delete from settings where k='p5_stale'"); en.setup(c)
            self.assertEqual(c.execute("select last_success,done from agents where id='13'").fetchone()[:], ('', 0))
            self.assertEqual(c.execute("select active from watches where channel='Enterprise'").fetchone()[0], 0)
    def test_registry_and_backlog(self):
        self.prospect('bigco.com', 'BigCo', size='enterprise')
        a = {z['id']: z for z in d.action(dict(op='agents', sub='dashboard'))['agents']}
        self.assertEqual({i: a[i]['build'] for i in ('13', '14', '15', '16', '18')}, dict.fromkeys(('13', '14', '15', '16', '18'), 'Built'))
        self.assertEqual(a['13']['pending'], 1); self.assertGreaterEqual(a['16']['pending'], 1)

if __name__ == '__main__': unittest.main()
