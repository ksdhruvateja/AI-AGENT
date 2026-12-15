"""Owner discovery fixes (12 Dec): score recalibration, no invented problems, OpenStreetMap locations, metro rotation.
No network, Ollama or Gmail."""
import places
import desk as d, discovery as dv, pipeline as p, intelligence as il, outreach as o, models as mm
import tempfile, unittest, json, time
from pathlib import Path
from unittest.mock import patch, MagicMock
import check10 as t10

def x_(signals=(), emails=('a@b.com',), phones=('2145550100',), people=(), state='TX'):
    return dict(signals=[dict(key=k, weight=0, evidence='e') for k in signals], emails=list(emails), phones=list(phones), people=list(people), state=state)

class Scoring(unittest.TestCase):
    def test_calibration_bands(self):
        good = dv.score(x_(['Quote request']), True, True, True)
        self.assertTrue(65 <= good <= 75, good)                                                      # email + intake + fit
        self.assertTrue(65 <= dv.score(x_(['Appointment request', 'Systems in use'], people=['x']), True, True, True) <= 76)
        self.assertLess(dv.score(x_([], emails=()), True, False, True), 50)                         # phone only, no intake
        self.assertLess(dv.score(x_(['Builder website', 'Dated website', 'Not mobile ready', 'Growth'], emails=(), people=['x']), True, False, True), 50)
        self.assertLess(dv.score(x_(['Quote request'], emails=()), True, False, True), 70)          # no email -> never drafts
        self.assertLess(dv.score(x_([]), True, True, True), 70)                                     # no intake step -> never drafts
        self.assertLessEqual(dv.score(x_(['Quote request', 'IT hiring'], people=['x']), False, True, True), 64)   # no industry fit
    def test_threshold_unchanged(self):
        with tempfile.TemporaryDirectory() as t:
            d.HOME = Path(t); d.init()
            with d.db() as c: self.assertEqual(dv.setting(c, 'd10_promote', '70'), '70')
    def test_no_chat_absence_signal_gone(self):
        self.assertNotIn('No chat', Path(dv.__file__).read_text(encoding='utf8').split('def extract')[1].split('def score')[0])

class Reasons(unittest.TestCase):
    def test_http_218_is_plain_english(self):
        self.assertEqual(dv.plain_error('HTTP 218'), 'Site returned a response that does not contain a readable page')
    def test_deficit_words(self):
        for s in ('The company lacks a CRM.', 'Lacking automation tools.', 'Their site is missing a chat.', 'They need a new website.', 'This needs work.',
                  'They struggle with leads.', 'Inefficient intake.', 'Outdated site.', 'The clinic likely requires custom software.',
                  'They would benefit from automation.', 'It requires a CRM.'):
            self.assertTrue(dv.deficit(s), s)
        for s in ('Their site asks customers to email drawings for quotes; an online quote form could feed a CRM.', 'Their site says "Whatever you need, call us."'):
            self.assertFalse(dv.deficit(s), s)
    def test_honest_reason(self):
        r = dv.honest_reason([dict(key='Quote request')], 'Email your drawings for a quote.', 'Manufacturing')
        self.assertEqual(r, 'Their site asks customers to request a quote. An online quote form could feed a CRM with automatic follow-up.')
        r = dv.honest_reason([], 'We machine parts for oil and gas.', 'Manufacturing'); self.assertTrue(r.startswith('Their site says "We machine parts'))
        for k in dv.SHOWS: self.assertFalse(dv.deficit(dv.honest_reason([dict(key=k)], '', 'Logistics')), k)
    def test_email_review_rejects_deficit(self):
        v = dict(intent='local', approach='Walkthrough')
        probs = il.review(MagicMock(), v, 'Hello Maria,\n\nYour site lacks an online form. Could I show you an example?')
        self.assertTrue(any('lacks' in q for q in probs))
        self.assertTrue(any('lacks' in q for q in o.review_followup(MagicMock(), 'Following up: your team needs a faster way to answer quote requests, and we can show a short example of an online quote form this week if useful to you.', [], None, '')))
        self.assertIn('Never say what the company lacks', Path(p.__file__).read_text(encoding='utf8'))

class Live(unittest.TestCase):
    """Through the real discovery pipeline with the check10 fixtures."""
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        t10.mock_map_worker(self)
        d.HOME = Path(tmp.name); d.init(); dv.robots.clear(); dv.flip = False; dv.turn=0
        for t in [patch.object(dv.ev, 'request', side_effect=t10.fake_request), patch.object(dv, 'rendered', return_value=None),
                  patch.object(mm, 'loaded', return_value=[]), patch.object(mm, 'installed', return_value={'qwen3.5:4b', 'qwen3.5:9b'})]:
            t.start(); self.addCleanup(t.stop)
        d.action(dict(op='campaign', mode='d10', sub='toggle', on=True))
    def run10(self, verdict):
        def fake(name, prompt, limit=220, schema=None, ctx=4096):
            if name == 'qwen3.5:4b': return json.dumps(verdict)
            return json.dumps(dict(products_services='x', digital_presence='x', challenges=[], opportunities=[], relevance='x', confidence='low'))
        with patch.object(dv, 'overpass', return_value=t10.OSMDATA):
            p.tick(d)
            for _ in range(200):
                with d.db() as c:
                    if c.execute('select 1 from d10_candidates limit 1').fetchone():break
                time.sleep(.01)
        with patch.object(dv, 'relocate_once', return_value=False), patch.object(d, 'ollama', side_effect=fake): p.tick(d)
        return d.action(dict(op='campaign', mode='d10', sub='list', tier=''))['prospects'][0]
    def test_model_reason_with_lacks_is_rewritten(self):
        x = self.run10(dict(t10.VERDICT, reason='The shop lacks an online system and struggles with quote requests.'))
        self.assertFalse(dv.deficit(x['reason'])); self.assertTrue(x['reason'].startswith('Their site'))
        self.assertGreaterEqual(x['score'], 65)
    def test_qualification_accepts_literal_controls_in_json_strings(self):
        x = {'text': t10.QUOTE, 'signals': []}
        verdict = dict(t10.VERDICT, reason='Add a quote form.\nConnect it to the CRM.')
        raw = json.dumps(verdict).replace(r'\n', '\n')
        with patch.object(d, 'ollama', return_value=raw):
            got = dv.judge(d, x, 'Manufacturing', 'https://lonestarprecision.com/')
        self.assertTrue(got['business'])
        self.assertEqual(got['reason'], 'Add a quote form. Connect it to the CRM.')

    def test_truncated_verdict_uses_larger_model(self):
        x = {'text': t10.QUOTE, 'signals': []}
        with patch.object(d, 'ollama', side_effect=['{', json.dumps(t10.VERDICT)]) as ask:
            result = dv.judge(d, x, 'Manufacturing', 'https://example.org/')
        self.assertTrue(result['business'])
        self.assertEqual([call.args[0] for call in ask.call_args_list], ['qwen3.5:4b', 'qwen3.5:9b'])

    def test_osm_location_wins(self):
        data = json.loads(json.dumps(t10.OSMDATA))
        for e in data['elements']:
            e['tags'].update({'addr:city': 'Irving', 'addr:state': 'TX', 'addr:postcode': '75038'}); e['lat'], e['lon'] = 32.8998, -96.9867
        rows = dv.osm_rows(data)
        self.assertIn('postcode: 75038', rows[0][2]); self.assertIn('lat: 32.89980', rows[0][2])
        with patch.object(t10, 'OSMDATA', data): x = self.run10(t10.VERDICT)
        with d.db() as c: r = c.execute('select city,state,postcode,lat,lon,loc_source from d10_prospects').fetchone()
        self.assertEqual(tuple(r), ('Irving', 'TX', '75038', 32.8998, -96.9867, 'OpenStreetMap'))

class Locations(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        d.HOME = Path(tmp.name); d.init()
    def add(self, dom, city, state, metro, snippet='', lat=None):
        with d.db() as c:
            c.execute("insert into d10_prospects(domain,company,city,state,metro,segment,signals,emails,phones,people,score,quote,status,loc_source,lat,lon) values(?,?,?,?,?,'Manufacturing','[]','[]','[]','[]',30,'','New','pending',?,?)",
                      (dom, dom, city, state, metro, lat, lat and -73.8))
            c.execute("insert into d10_candidates(domain,url,title,snippet,segment,metro,via,added) values(?,?,?,?,'Manufacturing',?,'OpenStreetMap',1)", (dom, 'https://' + dom, dom, snippet, metro))
    def test_clean_city_and_state_fit(self):
        self.assertEqual(dv.clean_city('Ludlow St New York'), 'New York'); self.assertEqual(dv.clean_city('St. Jersey City'), 'Jersey City')
        self.assertEqual(dv.clean_city('Forest Hills'), 'Forest Hills')
        self.assertFalse(dv.state_fits('VT', 'New York NY')); self.assertTrue(dv.state_fits('NJ', 'New York NY'))
    def test_relocate_osm_tags_then_boundaries_then_metro(self):
        self.add('a.com', 'Jamaica', 'VT', 'New York NY', 'OpenStreetMap · osm: node/1')
        self.add('b.com', 'Ludlow St New York', 'NY', 'New York NY')
        self.add('c.com', '', '', 'Dallas TX')
        def fake(q):
            if 'node(id:1)' in q: return dict(elements=[dict(type='node', id=1, lat=40.702, lon=-73.789, tags={})])
            return dict(elements=[dict(type='area', tags={'admin_level': '4', 'ISO3166-2': 'US-NY', 'name': 'New York'}), dict(type='area', tags={'admin_level': '5', 'name': 'City of New York'}),
                                  dict(type='area', tags={'admin_level': '7', 'name': 'Queens'}), dict(type='node', tags={'place': 'neighbourhood', 'name': 'Jamaica'}),
                                  dict(type='node', tags={'addr:postcode': '11432'})])
        # owner fix 12 Dec: OSM API and Nominatim come first; with them unreachable the Overpass fallback must still work
        with patch.object(dv, 'overpass', side_effect=fake), patch.object(dv.ev, 'request', side_effect=OSError('no network in tests')):
            for _ in range(5):
                with d.db() as c: c.execute("delete from settings where k='d10_loc_wait'")     # skip the 8-second OpenStreetMap pacing
                dv.relocate_once(d)
        with d.db() as c: r = {x['domain']: tuple(x)[1:] for x in c.execute('select domain,city,state,postcode,loc_source from d10_prospects')}
        self.assertEqual(r['a.com'], ('Jamaica, Queens', 'NY', '11432', 'OpenStreetMap boundaries'))
        self.assertEqual(r['b.com'], ('New York', 'NY', '', 'website'))
        self.assertEqual(r['c.com'], ('Dallas', 'TX', '', 'metro (approximate)'))
    def test_relocate_failure_does_not_block(self):
        self.add('a.com', 'Jamaica', 'VT', 'New York NY', 'OpenStreetMap · osm: node/7')
        self.add('b.com', '', '', 'Dallas TX')
        with patch.object(dv, 'overpass', side_effect=ValueError('HTTP 502')), patch.object(dv.ev, 'request', side_effect=ValueError('HTTP 503')):
            self.assertTrue(dv.relocate_once(d))
            with d.db() as c:
                self.assertEqual(c.execute("select loc_source from d10_prospects where domain='a.com'").fetchone()[0], 'retry1')
                self.assertGreater(int(dv.setting(c, 'd10_loc_wait', '0')), d.now()); self.assertEqual(dv.setting(c, 'd10_osm_wait', '0'), '0')   # map searches not delayed
            self.assertFalse(dv.relocate_once(d))                                                    # own 60-second pause
            for _ in range(4):
                with d.db() as c: c.execute("delete from settings where k='d10_loc_wait'")
                dv.relocate_once(d)
        with d.db() as c: r = {x[0]: tuple(x)[1:] for x in c.execute('select domain,city,state,loc_source from d10_prospects')}
        self.assertEqual(r['b.com'], ('Dallas', 'TX', 'metro (approximate)'))                    # the next prospect was not stuck behind a.com
        self.assertEqual(r['a.com'], ('New York', 'NY', 'metro (approximate)'))                  # 3 failures: VT does not fit New York, metro used
    def test_osm_api_fallback(self):
        self.add('a.com', '', '', 'New York NY', 'OpenStreetMap · osm: node/9')
        api = json.dumps(dict(elements=[dict(type='node', id=9, lat=40.70, lon=-73.79, tags={'addr:city': 'Jamaica', 'addr:state': 'NY', 'addr:postcode': '11432'})])).encode()
        with patch.object(dv, 'overpass', side_effect=ValueError('HTTP 502')), patch.object(dv.ev, 'request', return_value=(api, 'x')) as req:
            dv.relocate_once(d)
        self.assertIn('api.openstreetmap.org/api/0.6/node/9.json', req.call_args.args[0])
        with d.db() as c: self.assertEqual(tuple(c.execute('select city,state,postcode,loc_source from d10_prospects').fetchone()), ('Jamaica', 'NY', '11432', 'OpenStreetMap'))

class Rotation(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        d.HOME = Path(tmp.name); d.init()
    def test_plan_alternates_metros(self):
        with d.db() as c: pl = dv.plan(c, d.now(), 25)
        metros = list(dv.METROS)
        self.assertEqual([x['segment'] for x in pl[:10]], ['Manufacturing'] * 10)
        self.assertEqual([x['metro'] for x in pl[:10]], [places.metro(m) for m in metros[:10]])   # owner fix 12 Dec: 'City, ST'
        self.assertEqual([x['segment'] for x in pl[10:20]], ['Healthcare'] * 10)
        self.assertEqual(pl[20]['segment'], 'Logistics')
        with d.db() as c: rep = dv.report24(c)
        self.assertEqual(len(rep['plan']), 20); self.assertIn('before', rep['recalibration'])
    def test_rescore_saved(self):
        with d.db() as c:
            c.execute("""insert into d10_prospects(domain,company,industry,segment,signals,emails,phones,people,state,score,quote,reason,status)
                values('m.com','Metal Works','metal fabrication','Manufacturing',?, '["sales@m.com"]','["2145550100"]','[]','TX',40,'We fabricate steel parts.','The company lacks a CRM and live chat.','New')""",
                      (json.dumps([dict(key='Quote request', weight=8, evidence='request a quote'), dict(key='No chat or AI assistant', weight=3, evidence='no chat widget')]),))
            c.execute("insert into contacts(domain,email,role,rank,verified,active) values('m.com','sales@m.com','Generic inbox',4,1,1)")
            c.execute("delete from settings where k='p6_rescore'"); dv.setup(c)
            r = c.execute("select * from d10_prospects").fetchone()
            rep = json.loads(dv.setting(c, 'p6_rescore'))
        self.assertGreaterEqual(r['score'], 65); self.assertFalse(dv.deficit(r['reason'])); self.assertNotIn('No chat', r['signals'])
        self.assertEqual((rep['before']['40-49'], rep['rewritten'], rep['reached'] + rep['after']['60-69']), (1, 1, 1))

if __name__ == '__main__': unittest.main()
