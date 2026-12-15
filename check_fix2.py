"""Owner priority fix (12 Dec): Discovery drafting gate, OpenStreetMap search splitting, Ollama error logging and the Agent 04
context fix, City, ST names, plain-English skip reasons. No network, Ollama or Gmail."""
import desk as d, discovery as dv, pipeline as pl, intelligence as il, models as mm, chief, places, ui
import tempfile, unittest, json, io
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

GOOD = ('Hi Pat,\n\nI saw on your site: "Email your drawings and quantities for a quote." I also saw the "Request a quote" step.\n\n'
        'At OmniDesk, we could build a short online request form connected to a simple CRM.\n\n'
        'For example, a business customer could send a request through a sample form, and our demo would show it arriving as a new record.\n\n'
        'Would you like to see that example?')
CALLS = []
def model(name, prompt, limit=220, schema=None, ctx=4096):
    CALLS.append(prompt[:120])
    if name.startswith('qwen3-embedding'): return [0.0] * 8
    if schema is il.SCHEMA or schema == 'json': return json.dumps({'pass': True, 'reason': 'Factual and specific.'})
    if 'Classify a public page' in prompt: raise AssertionError('pipeline.screen must not run for Discovery prospects')
    if 'Internal planning' in prompt or 'advising owner' in prompt: return 'Offer one example of an online quote form feeding a CRM.'
    if 'email body' in prompt or 'greeting' in prompt: return GOOD
    return 'Customer: could a sample quote request be shown? Staff: who reviews requests? Decision maker: would one example help?'

class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        d.HOME = Path(tmp.name); d.init(); CALLS.clear()
        for t in [patch.object(d, 'ollama', side_effect=model), patch.object(pl, 'search', return_value=[]),
                  patch.object(dv.ev, 'request', side_effect=OSError('no network in tests'))]:
            t.start(); self.addCleanup(t.stop)
    def prospect(self, domain='harbor.com', score=72, quote='Email your drawings and quantities for a quote.', city='Dallas', state='TX', segment='Manufacturing', contact=True):
        with d.db() as c:
            i = c.execute("""insert into d10_prospects(domain,company,website,segment,industry,city,state,metro,score,tier,quote,reason,status,discovered,updated,signals,emails,phones,people,via,source_url,competitor)
                values(?,?,?,?,'steel fabrication',?,?,'Dallas TX',?,?,?,?,'New',?,?,?,?,'[]','[]','OpenStreetMap',?,0)""",
                (domain, 'Harbor Fab', 'https://' + domain + '/', segment, city, state, score, dv.tier(score), quote,
                 'Their site asks customers to request a quote. An online quote form could feed a CRM with automatic follow-up.', d.now(), d.now(),
                 json.dumps([{'key': 'Quote request', 'weight': 8, 'evidence': 'Request a quote'}]), json.dumps(['sales@' + domain]), 'https://' + domain + '/')).lastrowid
            if contact:
                c.execute("insert into contacts(domain,prospect_id,name,email,role,rank,source_url,verified,active,created) values(?,?,'Pat Lee',?,'Sales',1,?,1,1,?)",
                          (domain, i, 'sales@' + domain, 'https://' + domain + '/contact', d.now()))
            return c.execute('select * from d10_prospects where id=?', (i,)).fetchone()

class DraftingGate(Base):
    def test_discovery_prospect_at_70_gets_reviewed_draft(self):
        p = self.prospect()
        with d.db() as c: self.assertEqual(dv.promote(d, c, p), 1); fid = c.execute('select fid from d10_prospects where id=?', (p['id'],)).fetchone()[0]
        with d.db() as c: x = c.execute('select f.*,w.track from work7 w join finds f on f.id=w.fid where f.id=?', (fid,)).fetchone()
        pl.work(d, x, x['track'])
        with d.db() as c:
            w = c.execute('select state,info from work7 where fid=?', (fid,)).fetchone(); body = c.execute('select body from drafts6 where fid=?', (fid,)).fetchone()
            rev = c.execute('select result from reviews8 where fid=?', (fid,)).fetchone()
        info = json.loads(w['info'])
        self.assertEqual(w['state'], 'Draft ready', info.get('error') or info.get('issues'))
        self.assertEqual((info['qualifier'], info['intent'], info['intake'], info['contacts']), ('discovery', 'local', 'Request a quote', ['sales@harbor.com']))
        self.assertEqual(rev['result'], '[]')                                   # passed the unchanged senior review
        self.assertIn('Email your drawings and quantities for a quote', body['body'])   # owner 13 Dec closer: quote shown without its final period
        self.assertFalse(any('Classify a public page' in p for p in CALLS))      # screen() never ran
    def test_bids_still_use_screen(self):
        with d.db() as c:
            c.execute("insert into finds(url,title,evidence,channel,stage,task,score,why,added,published) values('https://city.example.org/rfp','RFP','x','Public sector','Review','',50,'',?,0)", (d.now(),))
            x = c.execute('select * from finds').fetchone()
        with patch.object(pl, '_qualify', side_effect=ValueError('Verify buyer intent')) as q: pl.work(d, x, 'Government')
        q.assert_called_once()
    def test_brief_refuses_missing_facts(self):
        with d.db() as c:
            with self.assertRaisesRegex(ValueError, 'No verified contact'): pl.prospect_brief(c, self.prospect('a.com', contact=False))
            with self.assertRaisesRegex(ValueError, 'No usable quote'): pl.prospect_brief(c, self.prospect('b.com', quote='Hi'))
    def test_scrub_and_template_keep_only_published_facts(self):
        raw = ('Hi X team,\n\nI saw on your site the "Get a quote" step. It works with your current tools and saves time.\n\n'
               'At OmniDesk, we could build a form. Requests arrive instantly.\n\nHow do you handle this today?')
        out = pl.scrub(raw)
        self.assertNotIn('current tools', out); self.assertNotIn('instantly', out); self.assertTrue(out.endswith(pl.CLOSE)); self.assertEqual(out.count('?'), 1)
        self.assertEqual(pl.scrub('Hi X team,\n\nYour current tools are slow.\n\nHow do you handle it?'), '')      # no offer left -> another attempt
        kept = pl.scrub('Hi X team,\n\nI saw on your site the step.\n\nAt OmniDesk, we could build a form.\n\nWould you like a demo?', dict(buyer='X', segment='Healthcare'))
        self.assertIn('For example, ', kept); self.assertIn('a customer', kept)                                      # "that example" always exists
        v = dict(buyer='Harbor Fab', quote='Email your drawings for a quote', intake='Request a quote', service='lead capture and follow-up', segment='Manufacturing')
        t = pl.discovery_template(v)
        self.assertIsNone(pl.GUESS.search(t)); self.assertIn('"Email your drawings for a quote."', t); self.assertEqual(t.count('?'), 1)
        self.assertEqual(pl.buyer_statements(t, 'Harbor Fab').count('Omni Pro'), 0)   # supplier offer goes to the editorial pass only
        self.assertIn('I also saw', pl.buyer_statements(t, 'Harbor Fab'))
        for opener in pl.OBSERVED[:3]:                                                     # their own words are never scrubbed away
            body = f'Hi X team,\n\n{opener}: "We answer quickly, today and every day."\n\nAt OmniDesk, we could build a form.\n\nWould you?'
            self.assertIn(opener, pl.scrub(body, dict(buyer='X', segment='Healthcare')))
        self.assertNotIn('their workflow', pl.scrub('Hi X team,\n\nI saw on your site the step.\n\nAt OmniDesk, we could build a form. It shows where a request lands in their workflow.\n\nOk?'))
        self.assertEqual(pl.draft_flaw('Hi X team,\n\nAt OmniDesk, we could build a form.\n\nOk?'), 'no observation of their site')
        self.assertEqual(pl.draft_flaw(t), '')

class OpenStreetMap(Base):
    def test_query_shape(self):
        q = dv.overpass_query(32.7, -96.8, '["healthcare"]')
        self.assertIn('around:15000', q); self.assertIn('[timeout:25]', q); self.assertTrue(q.endswith('out tags center 100;')); self.assertEqual(q.count('nwr('), 1)
    def osm_row(self, seg='Healthcare', metro='Dallas TX'):
        with d.db() as c: return c.execute('select * from d10_osm where segment=? and metro=?', (seg, metro)).fetchone()
    def test_one_filter_per_run_and_resume(self):
        r = self.osm_row()
        with patch.object(dv, 'overpass', return_value={'elements': []}) as op:
            self.assertEqual(dv.osm_run(d, r), ''); self.assertEqual(self.osm_row()['part'], 1); self.assertEqual(self.osm_row()['ran'], 0)
            self.assertIn('["amenity"', op.call_args.args[0]); self.assertNotIn('["healthcare"]', op.call_args.args[0])
            self.assertEqual(dv.osm_run(d, self.osm_row()), ''); self.assertGreater(self.osm_row()['ran'], 0); self.assertEqual(self.osm_row()['part'], 0)
    def test_two_failures_move_to_end_and_failed_only_when_all_fail(self):
        bad = ValueError('overpass-api.de ValueError HTTP 502; overpass.kumi.systems TimeoutError timed out')
        with patch.object(dv, 'overpass', side_effect=bad):
            r = self.osm_row(); err = dv.osm_run(d, r)
            self.assertFalse(err.startswith('ALL')); self.assertIn('All 2 map servers failed: busy (HTTP 502), timed out', err)
            self.assertEqual(self.osm_row()['tile'], 1)                          # owner fix 13 Dec: the whole search is split into 8 km areas first
            with d.db() as c: c.execute("update settings set v='0' where k='d10_osm_fails'")
            err = dv.osm_run(d, self.osm_row())                                  # area 1 fails once
            self.assertEqual(self.osm_row()['fails'], 1)
            err = dv.osm_run(d, self.osm_row())
            with d.db() as c: top = c.execute('select max(priority) from d10_osm').fetchone()[0]
            self.assertEqual(self.osm_row()['priority'], top); self.assertIn('Moved to the end', self.osm_row()['result']); self.assertFalse(err.startswith('ALL'))
            err = dv.osm_run(d, self.osm_row('Manufacturing'))
            self.assertTrue(err.startswith('ALL · '))                            # third failure in a row: every server is failing
        with patch.object(dv, 'overpass', return_value={'elements': []}):
            dv.osm_run(d, self.osm_row('Logistics'))
        with d.db() as c: self.assertEqual(dv.setting(c, 'd10_osm_fails'), '0')
    def test_backlog_counts_searches_queries_and_days(self):
        with d.db() as c:
            e = chief.backlog_eta(c, d.now())
            n = c.execute('select count(*) from d10_osm').fetchone()[0]
            self.assertEqual(e['searches'], n); self.assertGreater(e['queries'], n); self.assertIsNone(e['days'])
            for k in range(6): c.execute("insert into tasks(agent,kind,state,created,finished) values('04','gate','Done',?,?)", (d.now() - 3600 + k * 600, d.now() - 3600 + k * 600 + 60))
            c.execute("update d10_osm set ran=?,result='40 company sites · 12 new' where id in (select id from d10_osm limit 3)", (d.now(),))
            e = chief.backlog_eta(c, d.now())
            self.assertEqual((e['searches'], e['perSearch']), (n - 3, 12.0)); self.assertEqual(e['days'], round(e['hours'] / 24, 1))

class Ollama(Base):
    def err(self, code=400, body='{"error":"the prompt is longer than the context length currently available to the model; shorten the prompt"}'):
        return HTTPError('http://127.0.0.1:11434/api/generate', code, 'Bad Request', {}, io.BytesIO(body.encode()))
    def test_describe_and_log(self):
        e = self.err()
        self.assertEqual(mm.describe(e)[:60], 'HTTP 400 · the prompt is longer than the context length curr'); self.assertTrue(mm.context_too_long(e))
        self.assertFalse(mm.context_too_long(self.err(500, '{"error":"model runner crashed"}')))
        logged = []
        with patch.object(mm, 'post', side_effect=self.err()), patch.object(mm, 'logger', lambda m, l: logged.append(m)):
            with self.assertRaises(HTTPError): mm.run('qwen3.5:4b', dict(prompt='x'), 'generate', 5, '04')
        self.assertTrue(any('HTTP 400 · the prompt is longer' in m and 'agent 04' in m for m in logged), logged)
    def test_agent04_prompt_fits_and_retries_shorter(self):
        x = dict(text='Dichte Seite ' * 2000, signals=[dict(key='Quote request', evidence='x' * 500)] * 20)
        sizes = []
        def fake(name, prompt, limit=220, schema=None, ctx=4096):
            sizes.append(len(prompt))
            if len(sizes) == 1: raise self.err()
            return json.dumps(dict(kind='company', industry='displays', reason='Their site lists exhibition systems.', quote='', competitor=False, size='small'))
        with patch.object(d, 'ollama', side_effect=fake): v = dv.judge(d, x, 'Manufacturing', 'https://dense.example.com/')
        self.assertTrue(v['business']); self.assertEqual(len(sizes), 2); self.assertLess(sizes[1], sizes[0])
        self.assertLess(sizes[0], 3300 * 2.6)                                    # fitted before the first call

class Places(unittest.TestCase):
    def test_city_names(self):
        for raw, st, precise, shown in [('Red Hook, Brooklyn', 'NY', 'Red Hook, Brooklyn', 'Brooklyn, NY'), ('BRONX', 'NY', 'Bronx', 'Bronx, NY'),
                                        ('Dean St. Brooklyn', 'NY', 'Brooklyn', 'Brooklyn, NY'), ('Astoria', 'NY', 'Astoria', 'Queens, NY'),
                                        ('Van Nest, The Bronx', 'NY', 'Van Nest, Bronx', 'Bronx, NY'), ('Ludlow St New York', 'NY', 'New York', 'New York, NY'),
                                        ('LILBURN', 'GA', 'Lilburn', 'Lilburn, GA'), ('NW Atlanta', 'GA', 'Atlanta', 'Atlanta, GA'), ('Jamaica', 'VT', 'Jamaica', 'Jamaica, VT')]:
            self.assertEqual((places.clean(raw, st), places.label(raw, st)), (precise, shown), raw)
        self.assertEqual(places.metro('New York NY'), 'New York, NY')

class Cleanup(Base):
    def test_plain_reasons(self):
        for t in ('ValueError HTTP 403', 'ValueError Too many redirects', 'ValueError Use a public HTTPS link without credentials', 'KeyError x', 'gaierror [Errno 11001]'):
            self.assertNotRegex(dv.plain_error(t), r'Error\b|Exception', t)
    def test_reports_group_boroughs(self):
        for k, city in enumerate(('Red Hook, Brooklyn', 'Brooklyn', 'Astoria', 'Dallas')): self.prospect(f'c{k}.com', city=city, state='TX' if city == 'Dallas' else 'NY', contact=False)
        with d.db() as c: rows = {r['place']: r for r in ui.cities(c)}
        self.assertEqual((rows['Brooklyn, NY']['n'], rows['Queens, NY']['n'], rows['Dallas, TX']['n']), (2, 1, 1))
        self.assertEqual(rows['Brooklyn, NY']['places'], [{'place': 'Red Hook, Brooklyn', 'n': 1}])

class LocationRepair(Base):
    def test_api_first_and_reverse(self):
        calls = []
        def req(url, limit=0, timeout=0):
            calls.append(url)
            if 'api.openstreetmap.org/api/0.6/node/1' in url: return json.dumps({'elements': [{'lat': 40.67, 'lon': -73.99, 'tags': {}}]}).encode(), url
            if 'nominatim' in url: return json.dumps({'address': {'neighbourhood': 'Red Hook', 'borough': 'Brooklyn', 'city': 'New York', 'state': 'New York', 'ISO3166-2-lvl4': 'US-NY', 'postcode': '11231'}}).encode(), url
            raise OSError('unexpected ' + url)
        p = self.prospect('rh.com', city='Jamaica', state='VT')
        with d.db() as c:
            c.execute("update d10_prospects set loc_source='pending',lat=null,lon=null where id=?", (p['id'],))
            c.execute("insert into d10_candidates(domain,url,segment,metro,state,snippet,added) values('rh.com','https://rh.com/','Manufacturing','New York NY','Done','OpenStreetMap · osm: node/1',?)", (d.now(),))
        with patch.object(dv.ev, 'request', side_effect=req), patch.object(dv, 'overpass', side_effect=AssertionError('Overpass not needed')):
            self.assertTrue(dv.relocate_once(d))
        with d.db() as c: r = c.execute('select city,state,postcode,loc_source from d10_prospects where id=?', (p['id'],)).fetchone()
        self.assertEqual(tuple(r), ('Red Hook, Brooklyn', 'NY', '11231', 'OpenStreetMap boundaries'))
        self.assertIn('api.openstreetmap.org', calls[0])

if __name__ == '__main__': unittest.main()
