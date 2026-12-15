"""Dashboard redesign tests: every new API endpoint, static files, and the domain-check rule for sending. No network, Ollama or Gmail."""
import desk as d, ui, discovery as dv, models as mm, extras, agents as ag
import tempfile, unittest, json, time, threading, urllib.request, urllib.error, re
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

GOOD = {'x.com': ['v=spf1 include:_spf.google.com ~all'], 'google._domainkey.x.com': ['v=DKIM1; k=rsa; p=MIIB'], '_dmarc.x.com': ['v=DMARC1; p=quarantine']}
EXTRAS_TXT = extras.txt          # the real function, captured before each test patches extras.txt
def fake_txt(table):
    return lambda name: table.get(name, [])

class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        d.HOME = Path(tmp.name); d.init(); d.account = ''; d.password = ''; d.enabled = False; d.scan = 0
        for t in [patch.object(mm, 'loaded', return_value=[{'name': 'qwen3.5:9b'}]), patch.object(mm, 'installed', return_value={'qwen3.5:4b', 'qwen3.5:9b', 'qwen3-embedding:0.6b'}),
                  patch.object(d, 'ollama', side_effect=OSError('no model in tests')), patch.object(extras, 'txt', side_effect=AssertionError('DNS in a test'))]:
            t.start(); self.addCleanup(t.stop)
        self.now = d.now()
    def ui(self, sub, **kw): return d.action(dict(op='ui', sub=sub, **kw))
    def prospect(self, domain, score, state='TX', segment='Manufacturing', fid=None, discovered=None, status='Saved', city='Dallas'):
        with d.db() as c:
            return c.execute("""insert into d10_prospects(domain,company,website,segment,industry,city,state,score,tier,quote,reason,status,fid,discovered,updated,signals,emails,phones,people,via)
                values(?,?,?,?,'metal fabrication',?,?,?,?,?,?,?,?,?,?,?,?,?,'[]','OpenStreetMap')""",
                (domain, domain.split('.')[0].title(), 'https://' + domain + '/', segment, city, state, score, dv.tier(score), 'Email your drawings for a quote.',
                 'Their site asks customers to request a quote. An online quote form could feed a CRM with automatic follow-up.', status, fid,
                 discovered or self.now, self.now, json.dumps([{'key': 'Quote request', 'evidence': 'Request a quote'}]), json.dumps(['sales@' + domain]), json.dumps(['+12145550100']))).lastrowid
    def lead(self, email='buyer@acme-co.com', company='Acme'):
        d.action(dict(op='add', email=email, company=company, need='CRM', channel='Direct', person='Pat', source='referral'))
        with d.db() as c: return c.execute('select id from leads where email=?', (email,)).fetchone()[0]

class Overview(Base):
    def test_empty_database_has_no_numbers_made_up(self):
        o = self.ui('overview')
        self.assertEqual([k['total'] for k in o['kpis']], [0, 0, 0, 0, 0])
        self.assertEqual(sum(p['n'] for p in o['pipeline']), 0); self.assertEqual(o['states'], {}); self.assertEqual(o['replies'], []); self.assertEqual(o['action']['items'], [])
        self.assertEqual([p['stage'] for p in o['pipeline']], ui.STAGES)
        self.assertEqual(len(o['activity']['days']), 30); self.assertEqual(o['status']['sending'], False); self.assertEqual(o['status']['autonomous'], False)
    def test_kpis_week_change_and_pipeline(self):
        for k in range(3): self.prospect(f'a{k}.com', 72, discovered=self.now - 60)      # was now-3600: fell on yesterday between 00:00 and 01:00
        self.prospect('old.com', 40, discovered=self.now - 9 * 86400, state='NY')
        lid = self.lead()
        with d.db() as c:
            c.execute("insert into mail(lid,subject,body,state,created,sent,approved) values(?,'Hi','x','Accepted',?,?,'owner')", (lid, self.now - 100, self.now - 100))
            c.execute("insert into conversations(lid,token,sender,subject,body,received,intent,action9) values(?,'t','s','Re: Hi','Sounds good',?,'Interested','Interested · rule')", (lid, self.now - 50))
            c.execute("insert into meetings(lid,state,starts,created,updated) values(?,'Proposed',?,?,?)", (lid, self.now + 86400, self.now, self.now))
        o = self.ui('overview'); k = {x['key']: x for x in o['kpis']}
        # owner 13 Dec: one definition = companies that reached the step (the hand-added lead counts as a company too)
        self.assertEqual((k['found']['total'], k['found']['week'], k['found']['prev'], k['found']['change']), (5, 4, 1, 300))
        self.assertEqual((k['qualified']['total'], k['sent']['total'], k['replies']['total'], k['meetings']['total']), (4, 1, 1, 0))   # proposed times are not a booked meeting
        self.assertEqual(len(k['found']['spark']), 7); self.assertEqual(k['found']['spark'][-1], 4)
        p = {x['stage']: x['n'] for x in o['pipeline']}; now = {x['stage']: x['now'] for x in o['pipeline']}
        self.assertEqual((p['Discovered'], p['Qualified'], p['Replied']), (5, 4, 1))
        self.assertEqual((now['Discovered'], now['Qualified'], now['Replied']), (1, 3, 1))
        self.assertEqual(o['states'], {'TX': 3, 'NY': 1}); self.assertEqual(o['replies'][0]['intent'], 'Interested'); self.assertEqual(o['activity']['sent'][-1], 1)
    def test_needs_action(self):
        fid = 7
        with d.db() as c:
            c.execute("insert into approvals(fid,lid,subject,body,agent,state,created) values(?,0,'Quote requests','body','06','Waiting',?)", (fid, self.now))
            c.execute("insert into escalations(lid,company,conversation,kind,reason,state,created) values(0,'acme.com',1,'NDA','They sent an NDA','Open',?)", (self.now,))
            c.execute("insert into tasks(agent,kind,state,created) values('04','gate','Failed',?)", (self.now,))
        a = self.ui('overview')['action']
        self.assertEqual((a['counts']['approvals'], a['counts']['escalations'], a['counts']['failed']), (1, 1, 1))
        self.assertEqual([x['kind'] for x in a['items']], ['Draft to approve', 'Escalation · NDA', 'Failed tasks'])

class Leads(Base):
    def test_filter_sort_page(self):
        for k in range(30): self.prospect(f'c{k:02d}.com', 30 + k, state='TX' if k % 2 else 'IL', segment='Healthcare' if k < 5 else 'Manufacturing')
        self.lead()
        r = self.ui('leads', sort='score', dir='desc', size=10)
        self.assertEqual((r['total'], r['pages'], len(r['rows'])), (31, 4, 10)); self.assertEqual(r['rows'][0]['score'], 59)
        self.assertIsNone(self.ui('leads', sort='score', dir='desc', page=4, size=10)['rows'][-1]['score'])        # the hand-added lead (no score) sorts last
        self.assertEqual(self.ui('leads', state='il')['total'], 15); self.assertEqual(self.ui('leads', industry='Healthcare')['total'], 5)
        self.assertEqual(self.ui('leads', q='c07')['total'], 1); self.assertEqual(self.ui('leads', stage='Qualified')['total'], 0)
        self.assertEqual(self.ui('leads', page=99, size=10)['page'], 4)
        self.assertEqual(r['states'], ['IL', 'TX']); self.assertIn('Healthcare', r['industries'])
    def test_dismissed_hidden(self):
        i = self.prospect('gone.com', 50, status='Dismissed'); self.prospect('here.com', 50)
        self.assertEqual([x['domain'] for x in self.ui('leads')['rows']], ['here.com'])
        self.assertEqual(self.ui('leads', dismissed=1)['total'], 2)

class Detail(Base):
    def test_prospect_detail(self):
        i = self.prospect('lone.com', 70)
        with d.db() as c:
            c.execute("insert into contacts(domain,email,role,rank,verified,active,created) values('lone.com','sales@lone.com','Generic inbox',4,1,1,?)", (self.now,))
            c.execute("insert into company_reports(domain,company,facts,assumptions,confidence,model,created,updated) values('lone.com','Lone',?,'[]','medium','qwen3.5:9b',?,?)",
                      (json.dumps([{'field': 'Products', 'value': 'Steel railings', 'source': 'https://lone.com/about'}]), self.now, self.now))
        r = self.ui('lead', key=f'p{i}')
        self.assertEqual(r['company'], 'Lone'); self.assertEqual(r['contacts'][0]['email'], 'sales@lone.com'); self.assertEqual(r['facts'][0]['source'], 'https://lone.com/about')
        self.assertEqual([t['step'] for t in r['timeline']], ['Discovered', 'Researched', 'Scored'])
        s = r['score']; self.assertEqual(sum(x['points'] for x in s['parts']), s['total'] if not s['caps'] else sum(x['points'] for x in s['parts']))
        self.assertEqual([x['label'].split(' (')[0] for x in s['parts']][:2], ['Industry fit', 'Published email'])
        self.assertEqual(s['parts'][1]['points'], dv.POINTS['email'])
    def test_lead_detail_and_unknown(self):
        lid = self.lead()
        r = self.ui('lead', key=f'l{lid}'); self.assertEqual((r['kind'], r['contacts'][0]['email']), ('lead', 'buyer@acme-co.com'))
        for bad in ('p999', 'x1', "p1' or 1=1", ''):
            with self.assertRaisesRegex(ValueError, 'Unknown lead'): self.ui('lead', key=bad)
    def test_notes(self):
        i = self.prospect('n.com', 50)
        self.ui('note', key=f'p{i}', note='Called, call back Monday')
        self.assertEqual(self.ui('lead', key=f'p{i}')['notes'][0]['note'], 'Called, call back Monday')
        with self.assertRaisesRegex(ValueError, 'Write a note'): self.ui('note', key=f'p{i}', note='  ')

class Connections(Base):
    def test_cards(self):
        r = self.ui('connections'); c = {x['key']: x for x in r['cards']}
        self.assertEqual(list(c), ['gmail', 'dns', 'calendar', 'booking', 'ollama', 'osm', 'venv', 'playwright', 'social', 'data'])
        self.assertEqual((c['gmail']['state'], c['dns']['state'], c['booking']['state']), ('Needs setup', 'Needs setup', 'Needs setup'))
        self.assertEqual({m['name']: m['state'] for m in c['ollama']['models']}, {'qwen3.5:4b': 'Installed', 'qwen3.5:9b': 'Loaded', 'qwen3-embedding:0.6b': 'Installed', 'qwen3.6:27b': 'Not installed'})
        self.assertEqual(c['ollama']['state'], 'Connected')
        with patch.object(mm, 'installed', side_effect=OSError('refused')): self.assertEqual({x['key']: x for x in self.ui('connections')['cards']}['ollama']['state'], 'Error')
    def test_social_enabled_is_not_misreported_as_api_connected(self):
        import marketing
        cid=d.action(dict(op='marketing',sub='save',profile=dict(name='Social check',website='https://example.com',industry='Software',services='CRM',audience='Owners',voice='Direct',platforms=['linkedin','instagram'])))['id']
        social={x['key']:x for x in self.ui('connections')['cards']}['social']
        self.assertEqual(social['state'],'Needs setup')
        self.assertEqual(len([p for p in social['platforms'] if p['company_id']==cid and p['enabled'] and not p['api_connected']]),2)
    def test_booking_link(self):
        self.ui('booking', url='https://cal.example.com/owner')
        self.assertEqual({x['key']: x for x in self.ui('connections')['cards']}['booking']['state'], 'Connected')
        for bad in ('http://x.com', 'javascript:alert(1)', 'https://x.com/"><script>'):
            with self.assertRaisesRegex(ValueError, 'https'): self.ui('booking', url=bad)
        self.ui('booking', url=''); self.assertEqual({x['key']: x for x in self.ui('connections')['cards']}['booking']['state'], 'Needs setup')
    def test_backup_listed(self):
        d.action(dict(op='backup'))
        c = {x['key']: x for x in self.ui('connections')['cards']}
        self.assertEqual(c['data']['state'], 'Connected'); self.assertTrue(c['data']['backups'][0]['path'].endswith('.sqlite'))

class DomainChecks(Base):
    def test_check_pass_fail_and_consumer(self):
        self.assertTrue(ui.domain_check('x.com', fake_txt(GOOD))['ok'])
        bad = dict(GOOD); bad['x.com'] = ['v=spf1 include:mailgun.org ~all']; del bad['_dmarc.x.com']
        r = ui.domain_check('x.com', fake_txt(bad)); self.assertFalse(r['ok']); self.assertFalse(r['spf']['ok']); self.assertTrue(r['dkim']['ok']); self.assertFalse(r['dmarc']['ok'])
        two = dict(GOOD); two['x.com'] = ['v=spf1 include:_spf.google.com ~all', 'v=spf1 -all']
        self.assertIn('exactly one', ui.domain_check('x.com', fake_txt(two))['spf']['detail'])
        self.assertTrue(ui.domain_check('gmail.com', fake_txt({}))['ok'])
        with self.assertRaisesRegex(ValueError, 'sending domain'): ui.domain_check('not a domain', fake_txt({}))
    def test_endpoint_saves_and_sending_needs_it(self):
        d.account = 'owner@x.com'; d.password = 'p' * 16; d.scan = d.now()
        with self.assertRaisesRegex(ValueError, 'domain check'): d.action(dict(op='toggle', on=True))
        with patch.object(extras, 'txt', side_effect=fake_txt({'x.com': ['v=spf1 -all']})): r = self.ui('domaincheck')
        self.assertFalse(r['ok'])
        with self.assertRaisesRegex(ValueError, 'Domain check failed: SPF, DKIM, DMARC'): d.action(dict(op='toggle', on=True))
        with patch.object(extras, 'txt', side_effect=fake_txt(GOOD)): self.assertTrue(self.ui('domaincheck', domain='x.com')['ok'])
        self.assertEqual(d.action(dict(op='toggle', on=True)), True); self.assertTrue(d.enabled)
        self.assertEqual({x['key']: x for x in self.ui('connections')['cards']}['dns']['state'], 'Connected')
        d.action(dict(op='toggle', on=False))
        with d.db() as c:
            r = json.loads(c.execute("select v from settings where k='domain_check'").fetchone()[0]); r['ts'] -= 2 * 86400
            c.execute("update settings set v=? where k='domain_check'", (json.dumps(r),))
        with self.assertRaisesRegex(ValueError, 'older than 24 hours'): d.action(dict(op='toggle', on=True))
        d.account = 'owner@other.com'
        with d.db() as c: self.assertEqual(ui.domain_ok(c, 'owner@other.com')[0], False)
    def test_txt_fallback_parses_nslookup(self):
        out = 'Server:  dns\nAddress:  10.0.0.1\n\nx.com\ttext =\n\n\t"v=spf1 include:_spf.google.com"\n\t" ~all"\n'
        with patch.dict(extras.HAVE, {'dns': None}), patch('subprocess.run') as run:
            run.return_value.stdout = out
            self.assertEqual(EXTRAS_TXT('x.com'), ['v=spf1 include:_spf.google.com ~all'])


class Reports(Base):
    def test_series_and_saved_reports(self):
        self.prospect('r.com', 75, discovered=self.now - 86400 * 2)
        with d.db() as c: c.execute("insert into reports12(period,start,end,data,created) values('daily',?,?,?,?)", (self.now - 86400, self.now, json.dumps({'found': 1, 'sent': 0}), self.now))
        r = self.ui('reports')
        self.assertEqual(len(r['series']['days']), 90); self.assertEqual(sum(r['series']['found']), 1); self.assertEqual(sum(r['series']['qualified']), 1)
        self.assertEqual((r['reports'][0]['period'], r['reports'][0]['data']['found']), ('daily', 1))

class Static(Base):
    def test_pages_and_static_files(self):
        srv = d.ThreadingHTTPServer(('127.0.0.1', 0), d.Handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close); self.addCleanup(srv.shutdown)
        u = 'http://127.0.0.1:' + str(srv.server_port)
        with patch.object(d, 'URL', u):
            with urllib.request.urlopen(u) as r:
                page = r.read().decode(); csp = r.headers['Content-Security-Policy']
            self.assertIn(d.TOKEN, page); self.assertIn('/static/js/app.js', page); self.assertIn("script-src 'self'", csp)
            for path, mime in (('/static/js/app.js', 'text/javascript'), ('/static/js/legacy.js', 'text/javascript'), ('/static/js/charts.js', 'text/javascript'), ('/static/css/app.css', 'text/css')):
                with urllib.request.urlopen(u + path) as r: self.assertTrue(r.headers['Content-Type'].startswith(mime)); self.assertNotIn(d.TOKEN.encode(), r.read())
            for bad in ('/static/js/../../desk.py', '/static/js/app.css', '/static/js/missing.js', '/desk.py', '/static/css/app.js', '/static/js/%2e%2e/desk.py'):
                with self.assertRaises(urllib.error.HTTPError, msg=bad) as e: urllib.request.urlopen(u + bad)
                e.exception.close()
            req = urllib.request.Request(u + '/api', json.dumps({'op': 'ui', 'sub': 'overview'}).encode(), {'Origin': u, 'X-Desk': d.TOKEN})
            with urllib.request.urlopen(req) as r: self.assertIn('kpis', json.loads(r.read()))
            req = urllib.request.Request(u + '/api', json.dumps({'op': 'ui', 'sub': 'nope'}).encode(), {'Origin': u, 'X-Desk': d.TOKEN})
            with self.assertRaises(urllib.error.HTTPError) as e: urllib.request.urlopen(req)
            with closing(e.exception) as err: self.assertEqual(json.loads(err.read())['error'], 'Unknown dashboard request')
    def test_no_internet_in_the_page(self):
        root = Path(d.__file__).parent
        for f in [root / 'index.html'] + sorted(x for x in (root / 'static').rglob('*.*') if x.suffix in ('.js', '.css', '.html', '.svg')):
            text = f.read_text(encoding='utf8')
            self.assertFalse(re.search(r'(?i)<script[^>]+src=["\']?https?:|<link[^>]+href=["\']?https?:|@import\s+url\(|fonts\.googleapis|//[a-z0-9.-]*cdn[a-z0-9.-]*\.[a-z]', text), f.name)

if __name__ == '__main__': unittest.main()
