"""Fixes before Phase 2: own-voice evidence quotes, search-engine campaigns off, 24-hour discovery report. No network or Ollama."""
import desk as d, discovery as dv, pipeline as p, agents as ag, models as mm
import tempfile, unittest, json, time
from pathlib import Path
from unittest.mock import patch
import check10 as t10

class Fixes(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        t10.mock_map_worker(self)
        d.HOME = Path(tmp.name); d.init(); dv.robots.clear(); dv.flip = False
        for t in [patch.object(dv.ev, 'request', side_effect=t10.fake_request), patch.object(dv, 'rendered', return_value=None),
                  patch.object(mm, 'loaded', return_value=[]), patch.object(mm, 'installed', return_value={'qwen3.5:4b', 'qwen3.5:9b'})]:
            t.start(); self.addCleanup(t.stop)
        d.action(dict(op='campaign', mode='d10', sub='toggle', on=True))
    def run10(self, verdict, site=None):
        def fake(name, prompt, limit=220, schema=None):
            return json.dumps(verdict) if name == 'qwen3.5:4b' else json.dumps(dict(products_services='x', digital_presence='x', challenges=[], opportunities=[], relevance='x', confidence='low'))
        with patch.dict(t10.SITE, site or {}):
            with patch.object(dv, 'overpass', return_value=t10.OSMDATA): p.tick(d)
            with patch.object(d, 'ollama', side_effect=fake): p.tick(d)
        return d.action(dict(op='campaign', mode='d10', sub='list', tier=''))['prospects']
    # ---- 1. evidence quotes
    def test_testimonial_rules(self):
        bad = ['"It\'s the best place to buy what your looking for. Refinished and new steel drums."',
               'They did a great job on our roof and were very professional.', 'I would highly recommend this shop to anyone.',
               'Five stars, fast and friendly service every time.']
        good = ['Send your drawings and quantities and our estimating team will reply with pricing.',
                'From a single signature estate to a full production calendar, we deliver kitchens on the dates we commit to.',
                'Lone Star Precision serves aerospace and energy customers across Texas.', 'Call us today to schedule a free estimate.']
        for q in bad: self.assertFalse(dv.own_voice(q), q)
        for q in good: self.assertTrue(dv.own_voice(q), q)
        page = 'What our customers say Our crew fixed the leak the same day and we love it. - Maria G. We install and repair roofs across Dallas.'
        self.assertFalse(dv.own_voice('Our crew fixed the leak the same day and we love it.', page))   # review block with attribution
        self.assertTrue(dv.testimonial('We are seeking a reliable partner.', 'Our customer said: “We are seeking a reliable partner.”'))
        self.assertEqual(dv.pick_quote(page), 'We install and repair roofs across Dallas.')
        self.assertFalse(dv.own_voice('Lone Star Precision is a family-owned company.') and dv.testimonial('Lone Star Precision is a family-owned company.'))
    def test_model_testimonial_replaced_by_company_sentence(self):
        page = t10.SITE['https://lonestarprecision.com/request-a-quote'].replace('</p>', '</p><h2>Reviews</h2><p>“Best machine shop in Texas, they were great.” - Jim R.</p>', 1)
        x = self.run10(dict(t10.VERDICT, quote='Best machine shop in Texas, they were great.'), {'https://lonestarprecision.com/request-a-quote': page})[0]
        self.assertTrue(x['quote']); self.assertNotIn('Best machine shop', x['quote']); self.assertTrue(dv.own_voice(x['quote']))
    def test_invented_quote_not_replaced(self):
        x = self.run10(dict(t10.VERDICT, quote='We lose many leads every week because our phones are overwhelmed.'))[0]
        self.assertEqual(x['quote'], ''); self.assertLessEqual(x['score'], 55)
    def test_recheck_saved_prospects(self):
        self.run10(t10.VERDICT)
        with d.db() as c:
            c.execute("update d10_prospects set quote=?,score=72,tier='Qualified',fid=null,status='New'", ('"It\'s the best place to buy what your looking for."',))
            c.execute("update company_reports set facts=?", (json.dumps([dict(field='Quoted sentence', value='x', source='s', date='d'), dict(field='Website', value='w', source='s', date='d')]),))
            c.execute("delete from settings where k='p2_quotes'")
            dv.setup(c)
            x = c.execute('select * from d10_prospects').fetchone(); r = c.execute('select * from company_reports').fetchone()
            self.assertEqual((x['quote'], x['score'], x['tier']), ('', 55, 'Nurture'))
            self.assertEqual([f['field'] for f in json.loads(r['facts'])], ['Website']); self.assertIn('testimonial', r['note'])
            self.assertEqual(dv.setting(c, 'p2_quotes'), '1')
        self.assertEqual(dv.promote_ready(d), 0)
    def test_pipeline_rejects_testimonial(self):
        text = 'Acme Roofing. Reviews: “They were great and booked our estimate fast.” - Ann. Call us to schedule a free estimate.'
        out = json.dumps(dict(buyer='Acme Roofing', quote='They were great and booked our estimate fast.', service=8, intent='local', reason='x'))
        with patch.object(d, 'ollama', return_value=out):
            with self.assertRaisesRegex(ValueError, 'testimonial'): p.screen(d, 'Local', text)
    # ---- 2. search-engine campaigns off
    def test_search_campaigns_off(self):
        with d.db() as c:
            rows = c.execute('select query,active from campaigns7').fetchall()
            self.assertTrue(rows and all(r['active'] == 0 for r in rows))
            c.execute("insert into campaigns7(channel,track,query,active) values('Direct','Organization','RSS:https://example.org/feed',1)")
            c.execute("update campaigns7 set active=1 where query not like 'RSS:%'")   # even if re-enabled in the database
        with patch.object(p, 'scan') as s, patch.object(dv, 'tick', return_value=False):
            p.tick(d); self.assertTrue(s.call_args[0][1]['query'].startswith('RSS:'))
        with self.assertRaisesRegex(ValueError, 'Search-engine'): d.action(dict(op='campaign', mode='add', track='Local', query='roofers dallas'))
        with d.db() as c: kid = c.execute("select id from campaigns7 where query not like 'RSS:%' limit 1").fetchone()[0]
        with self.assertRaisesRegex(ValueError, 'Search-engine'): d.action(dict(op='campaign', mode='once', id=kid))
        d.action(dict(op='campaign', mode='off', id=0)); d.action(dict(op='campaign', mode='on', id=0))
        with d.db() as c: self.assertEqual(c.execute("select count(*) from campaigns7 where active=1").fetchone()[0], 1)
        d.action(dict(op='campaign', mode='directory', track='Local', url='https://chamber.example.org/members', term='Members'))
    # ---- 4. discovery report
    def test_report24(self):
        self.run10(t10.VERDICT)
        with d.db() as c:
            c.execute("insert into d10_candidates(domain,url,title,snippet,segment,metro,via,added) values('x.com','https://x.com/','X','','Manufacturing','Dallas TX','OpenStreetMap · Manufacturing · Dallas TX',?)", (d.now(),))
            c.execute("update d10_candidates set state='Skipped',note='Not a readable company site' where domain='x.com'")
            c.execute("insert into tasks(agent,kind,state,created,started,finished,result) values('01','map','Failed',?,?,?,'HTTP 504 · Gateway Timeout')", (d.now(),) * 3)
            c.execute("insert into tasks(agent,kind,state,created,started,finished,result) values('04','gate','Failed',?,?,?,'Local model unavailable · URLError')", (d.now(),) * 3)
            c.execute("insert into tasks(agent,kind,state,created,started,finished,result) values('04','gate','Failed',?,?,?,'old')", (1,) * 3)
        r = d.action(dict(op='agents', sub='dashboard'))['discovery']
        self.assertEqual((r['found'], r['skipped'], r['qualified'], r['checked']), (2, 1, 1, 2))
        self.assertEqual(r['reasons'], [dict(reason='Not a readable company site', n=1)])
        self.assertEqual(sum(r['buckets'].values()), 1); self.assertEqual(r['tiers']['Qualified'], 1); self.assertEqual([k for k, n in r['buckets'].items() if n], ['70-79'])   # recalibrated score (owner, 12 Dec)
        self.assertEqual(r['segments'], [dict(name='Manufacturing', n=1)]); self.assertEqual(r['cities'][0]['name'], 'Garland, TX')
        self.assertEqual((r['reached'], r['promoted']), (1, 1))
        self.assertEqual([e['error'] for e in r['osmErrors']], ['HTTP 504 · Gateway Timeout'])
        self.assertEqual([e['error'] for e in r['ollamaErrors']], ['Local model unavailable · URLError'])
        self.assertEqual(r['sources'][0], dict(via='OpenStreetMap', n=2))

if __name__ == '__main__': unittest.main()
