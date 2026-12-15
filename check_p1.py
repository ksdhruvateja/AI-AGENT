"""Phase 1 tests: Agents 01-04 on OpenStreetMap discovery. No network and no Ollama: map data, websites and models are simulated."""
import desk as d, discovery as dv, pipeline as p, scoring as sc, agents as ag, models as mm
import tempfile, unittest, json, time
from pathlib import Path
from unittest.mock import patch
import check10 as t10

REPORT = dict(products_services='CNC machining and metal fabrication for aerospace and energy customers.',
    digital_presence='Quote requests by email with drawings; PDF credit application sent by fax.',
    challenges=['Quotes arrive as email attachments and are tracked by hand', 'Paper credit applications', 'x', 'too many'],
    opportunities=['Online RFQ intake that feeds a CRM', 'Digital credit application'], relevance='Manual quote intake suggests a CRM fit.', confidence='medium')
def model(verdict=t10.VERDICT, report=REPORT, fail9=False):
    calls = []
    def run(name, prompt, limit=220, schema=None):
        calls.append(name)
        if name == 'qwen3.5:9b':
            if fail9: raise OSError('9B down')
            return json.dumps(report)
        return json.dumps(verdict)
    return run, calls

class Phase1(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        t10.mock_map_worker(self)
        d.HOME = Path(tmp.name); d.init(); dv.robots.clear(); dv.flip = False
        for t in [patch.object(dv.ev, 'request', side_effect=t10.fake_request), patch.object(dv, 'rendered', return_value=None),
                  patch.object(mm, 'loaded', return_value=[]), patch.object(mm, 'installed', return_value={'qwen3.5:4b', 'qwen3.5:9b'})]:
            t.start(); self.addCleanup(t.stop)
        d.action(dict(op='campaign', mode='d10', sub='toggle', on=True))
    def run10(self, **kw):
        fn, calls = model(**kw)
        osm = dict(elements=[dict(t10.OSMDATA['elements'][0], type='node', id=123456,
                   tags=dict(t10.OSMDATA['elements'][0]['tags'], email='orders@lonestar-precision.net'))])
        with patch.object(dv, 'overpass', return_value=osm): self.assertTrue(p.tick(d))
        with patch.object(d, 'ollama', side_effect=fn): self.assertTrue(p.tick(d))
        self.calls = calls
        r = d.action(dict(op='campaign', mode='d10', sub='list', tier=''))
        return r['prospects'][0] if r['prospects'] else None
    def tasks(self):
        with d.db() as c: return [tuple(r) for r in c.execute('select agent,kind,state from tasks order by id')]
    # ---- Agent 01
    def test_map_task_recorded(self):
        with patch.object(dv, 'overpass', return_value=t10.OSMDATA): p.tick(d)
        self.assertEqual(self.tasks(), [('01', 'map', 'Done')])
        with d.db() as c: self.assertEqual(c.execute("select last_success from agents where id='01'").fetchone()[0], 'Map fallback · New York, NY · 1 company sites · 1 new · filter 1/3 done')   # owner fix 12 Dec: one filter per query
    def test_map_failure_backs_off_without_agent_retry(self):
        # owner fix 12 Dec: one bad search is skipped (Done, other searches continue); Failed only when 3 searches in a row fail
        for k in range(3):
            with d.db() as c: c.execute("update settings set v='0' where k='d10_osm_wait'")
            with patch.object(dv, 'overpass', side_effect=ValueError('HTTP 504')): p.tick(d)
        self.assertEqual(self.tasks(), [('01', 'map', 'Done'), ('01', 'map', 'Done'), ('01', 'map', 'Failed')])
        with d.db() as c:
            self.assertEqual(c.execute("select next_action from agents where id='01'").fetchone()[0], 'Public map servers are failing; sales queue continues')
            self.assertGreaterEqual(int(dv.setting(c, 'd10_osm_wait')), d.now() + 890)
        self.assertNotIn('map', ag.RETRY)
    def test_no_sam_or_federal(self):
        self.assertTrue(dv.blocked('https://sam.gov/opp/123')); self.assertTrue(dv.blocked('https://www.gsa.gov/x'))
        self.assertTrue(dv.blocked('https://www.dallascounty.org/x')); self.assertTrue(dv.blocked('https://web.utdallas.edu/'))
    # ---- Agents 02, 03, 04 in one company run
    def test_agents_02_03_04_in_order(self):
        x = self.run10()
        self.assertEqual(self.tasks(), [('01', 'map', 'Done'), ('02', 'qualify', 'Done'), ('03', 'contacts', 'Done'), ('04', 'gate', 'Done')])  # by start
        self.assertEqual(self.calls, ['qwen3.5:4b', 'qwen3.5:9b'])            # business check before the 9B report
        self.assertEqual((x['track'], x['tier']), ('Prospect', 'Qualified'))
    def test_report_facts_have_source_and_date(self):
        x = self.run10(); r = d.action(dict(op='campaign', mode='d10', sub='report', id=x['id']))
        F, A = json.loads(r['report']['facts']), json.loads(r['report']['assumptions'])
        day = time.strftime('%Y-%m-%d')
        self.assertTrue(all(f['source'] and f['date'] for f in F))
        by = {f['field']: f for f in F}
        self.assertEqual(by['Published email']['source'], 'https://lonestarprecision.com/request-a-quote')
        self.assertEqual(by['Named person']['source'], 'https://lonestarprecision.com/about-us')
        self.assertEqual(by['Signal: IT hiring']['source'], 'https://lonestarprecision.com/careers')
        self.assertEqual(by['Quoted sentence']['source'], 'https://lonestarprecision.com/request-a-quote')
        self.assertEqual(by['Company name (OpenStreetMap)']['source'], 'https://www.openstreetmap.org/node/123456')
        self.assertEqual(by['Published email']['date'], day)
        self.assertEqual(by['Location']['value'], 'Garland, TX')
        # assumptions are separate, attributed to a model, and never mixed into facts
        self.assertTrue(A and all(a['by'] in ('qwen3.5:4b', 'qwen3.5:9b') for a in A))
        self.assertFalse({a['field'] for a in A} & {f['field'] for f in F})
        self.assertEqual(len([a for a in A if a['field'] == 'Possible challenge']), 3)
        self.assertEqual(r['report']['confidence'], 'medium')
    def test_report_without_9b(self):
        x = self.run10(fail9=True); r = d.action(dict(op='campaign', mode='d10', sub='report', id=x['id']))['report']
        self.assertIn('9B report unavailable', r['note']); self.assertTrue(json.loads(r['facts']))
        self.assertEqual({a['by'] for a in json.loads(r['assumptions'])}, {'qwen3.5:4b'})
    def test_contacts_ranked_one_active(self):
        x = self.run10(); r = d.action(dict(op='campaign', mode='d10', sub='report', id=x['id']))['contacts']
        self.assertEqual([c['rank'] for c in r if not c['active']], sorted(c['rank'] for c in r if not c['active']))
        active = [c for c in r if c['active']]; self.assertEqual(len(active), 1)
        self.assertEqual(active[0]['email'], 'sales@lonestarprecision.com')    # no executive email published → generic inbox
        maria = next(c for c in r if c['name'] == 'Maria Delgado')
        self.assertEqual((maria['rank'], maria['role'], maria['verified']), (1, 'Owner or executive', 0))
        self.assertIn('No published email', maria['issues'])
        osm = next(c for c in r if c['role'] == 'OpenStreetMap listing')
        self.assertEqual((osm['verified'], osm['active']), (0, 0)); self.assertIn('not used for outreach', osm['issues'])
        self.assertEqual((x['contact_email'], x['contact_role']), ('sales@lonestarprecision.com', 'Generic inbox · sales@'))
        with d.db() as c:
            with self.assertRaises(Exception): c.execute("update contacts set active=1 where domain='lonestarprecision.com'")
    def test_contact_rules(self):
        x = dict(people=[dict(name='Tom Reyes', title='Operations Manager'), dict(name='Ana Diaz', title='Owner'), dict(name='Lee Park', title='Estimator')],
                 emails=['treyes@acme-fab.com', 'info@acme-fab.com', 'sales@acme-fab.com', 'ana.diaz@gmail.com', 'lee@acme-fab.com'], phones=['2145550100'])
        pages = {'https://acme-fab.com/': 'Tom Reyes Ana Diaz Lee Park treyes@acme-fab.com info@acme-fab.com sales@acme-fab.com ana.diaz@gmail.com lee@acme-fab.com'}
        cand = dict(snippet='OpenStreetMap', title='Acme')
        r = dv.contacts_for(pages, x, cand, 'https://acme-fab.com/')
        self.assertEqual([(c['name'] or c['email'], c['rank']) for c in r],
            [('Ana Diaz', 1), ('Tom Reyes', 2), ('Lee Park', 3), ('sales@acme-fab.com', 4), ('info@acme-fab.com', 4)])
        ana = r[0]; self.assertEqual((ana['email'], ana['verified'], ana['active']), ('ana.diaz@gmail.com', 0, 0))
        self.assertIn('Email domain differs', ana['issues'][0])
        self.assertEqual(next(c for c in r if c['active'])['name'], 'Tom Reyes')     # best rank with a verified email
        self.assertEqual(sum(c['active'] for c in r), 1)
        self.assertTrue(dv.matches('mdelgado', 'Maria Delgado') and dv.matches('maria.delgado', 'Maria Delgado') and not dv.matches('sales', 'Maria Delgado'))
    def test_no_verified_contact_not_promoted(self):
        page = t10.SITE['https://lonestarprecision.com/request-a-quote'].replace('sales@lonestarprecision.com', 'lonestar.shop@gmail.com')
        with patch.dict(t10.SITE, {'https://lonestarprecision.com/request-a-quote': page}): x = self.run10()
        self.assertIsNone(x['contact_email']); self.assertIsNone(x['fid'])
        with self.assertRaisesRegex(ValueError, 'No verified email'): d.action(dict(op='campaign', mode='d10', sub='promote', id=x['id']))
        self.assertLess(x['score'], 70)   # owner recalibration 12 Dec: without a published email a prospect cannot reach the drafting threshold
    def test_promotion_carries_active_contact_and_no_intent(self):
        x = self.run10(); self.assertEqual(x['status'], 'In pipeline')
        with d.db() as c: ev = c.execute('select evidence from finds where id=?', (x['fid'],)).fetchone()[0]
        self.assertIn('Active contact (Agent 03): sales@ · sales@lonestarprecision.com'.replace('sales@ · ', 'Generic inbox · sales@ · '), ev)
        self.assertIn('no published buying intent', ev); self.assertFalse(d.action(dict(op='state'))['mail'])
    def test_not_business_saves_nothing(self):
        self.assertIsNone(self.run10(verdict=dict(t10.VERDICT, kind='directory')))
        with d.db() as c:
            self.assertEqual(c.execute('select count(*) from contacts').fetchone()[0], 0)
            self.assertEqual(c.execute('select count(*) from company_reports').fetchone()[0], 0)
        self.assertEqual(self.calls, ['qwen3.5:4b'])                           # no 9B call for a directory
    def test_ollama_down(self):
        with patch.object(dv, 'overpass', return_value=t10.OSMDATA): p.tick(d)
        with patch.object(d, 'ollama', side_effect=OSError('down')): p.tick(d)
        self.assertIn(('04', 'gate', 'Failed'), self.tasks()); self.assertIn(('02', 'qualify', 'Done'), self.tasks())
        x = d.action(dict(op='campaign', mode='d10', sub='list', tier=''))['prospects'][0]
        self.assertEqual(x['status'], 'Needs AI check'); self.assertLessEqual(x['score'], 55)
    def test_stopping_03_blocks_research(self):
        with patch.object(dv, 'overpass', return_value=t10.OSMDATA): p.tick(d)
        d.action(dict(op='agents', sub='stop', agent='03'))
        with patch.object(dv, 'qualify') as q: p.tick(d); q.assert_not_called()
    def test_export_has_contact(self):
        self.run10(); csv = d.action(dict(op='campaign', mode='d10', sub='export'))
        self.assertIn('active_contact', csv.splitlines()[0]); self.assertIn('Prospect (no published buying intent)', csv)
    # ---- Agent 04 · two tracks
    def test_opportunity_full_marks(self):
        text = ('Request for Proposals: CRM implementation. Budget: not to exceed $85,000. Proposals due ' +
                time.strftime('%B %d, %Y', time.localtime(time.time() + 10 * 86400)) + '. Contact: Jane Smith, jsmith@acme-logistics.com')
        s = sc.opportunity(dict(intent='request', service='CRM implementation'), text, 'https://www.acme-logistics.com/rfp', time.time() - 2 * 86400)
        self.assertEqual((s['total'], s['cls'], s['track']), (100, 'Critical opportunity', 'Opportunity'))
        self.assertEqual([f['max'] for f in s['factors']], [30, 20, 15, 10, 10, 10, 5])
    def test_opportunity_partial(self):
        s = sc.opportunity(dict(intent='partner', service='workflow automation'), 'We are seeking subcontractors. Estimated $40,000. Write to team@other.org', 'https://bigco.com/partners')
        f = {x['factor']: x['points'] for x in s['factors']}
        self.assertEqual(f, {'Explicit buying intent': 20, 'Service compatibility': 12, 'Budget evidence': 7, 'Decision-maker availability': 6,
                             'Opportunity freshness': 3, 'Project urgency': 0, 'Contact verification': 2})
        self.assertEqual((s['total'], s['cls']), (50, 'Further research required'))
        self.assertEqual([sc.classify(n) for n in (90, 89, 75, 74, 60, 59, 40, 39)],
            ['Critical opportunity', 'High priority', 'High priority', 'Qualified lead', 'Qualified lead', 'Further research required', 'Further research required', 'Low priority'])
    def test_prospect_track_has_no_intent_points(self):
        x = self.run10()
        with d.db() as c:
            f = c.execute('select * from finds where id=?', (x['fid'],)).fetchone()
            s = sc.evaluate(c, dict(intent='local', service='workflow automation'), 'We will contact you to schedule', f)
        self.assertEqual((s['track'], s['total'], s['cls'], s['factors']), ('Prospect', x['score'], 'Qualified', []))
        self.assertIn('No published buying intent', s['note'])
    def test_board_shows_track(self):
        with d.db() as c:
            c.execute("insert into finds(id,channel,title,url,evidence,added,score,why,stage) values(9,'Direct','RFP','https://acme.com/rfp','x',1,1,'','Review')")
            c.execute("insert into work7(fid,track,state,info,updated) values(9,'Direct','Draft ready',?,1)", (json.dumps(dict(score=dict(track='Opportunity', total=82, cls='High priority'))),))
            c.execute("insert into finds(id,channel,title,url,evidence,added,score,why,stage) values(10,'Direct','Old','https://acme.com/old','x',1,1,'','Review')")
            c.execute("insert into work7(fid,track,state,info,updated) values(10,'Direct','Waiting','',2)")
        jobs = {j['fid']: j for j in d.action(dict(op='radar'))['pilot']['jobs']}
        self.assertEqual((jobs[9]['strack'], jobs[9]['stotal'], jobs[9]['scls']), ('Opportunity', 82, 'High priority'))
        self.assertIsNone(jobs[10]['strack'])
    def test_registry_phase1(self):
        a = {x['id']: x for x in d.action(dict(op='agents', sub='dashboard'))['agents']}
        self.assertEqual({k: a[k]['build'] for k in ('01', '02', '03', '04')}, {k: 'Built' for k in ('01', '02', '03', '04')})

if __name__ == '__main__': unittest.main()
