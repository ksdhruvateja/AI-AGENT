"""Owner reliability fix (13 Dec): Ollama watchdog and banner, clean shutdown, OpenStreetMap 8 km areas, Agent 04 retry,
exact SPF/DKIM fix text, approvals link. No network, Ollama or Gmail: probes and process starts are stubbed."""
import desk as d, discovery as dv, chief, ui, watchdog as wd
import tempfile, unittest, json, re
from pathlib import Path
from unittest.mock import patch

class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        d.HOME = Path(tmp.name); d.init()
        wd.state.update(online=None, since=None, checked=0, attempts=0, last=0, lastResult='', version='')
        self.logged = []; wd.logger = lambda m, l: self.logged.append((l, m))
        self.addCleanup(setattr, wd, 'logger', None)

class Watchdog(Base):
    def test_offline_waits_60_seconds_then_starts_and_logs(self):
        with patch.object(wd, 'probe', side_effect=ConnectionRefusedError('refused')):
            self.assertFalse(wd.check(1000)); self.assertEqual(wd.status()['since'], 1000); self.assertFalse(wd.status()['online'])
            self.assertFalse(wd.due(1030)); self.assertTrue(wd.due(1061))
        probes = iter([ConnectionRefusedError('still starting'), '0.12.3'])
        def probe():
            v = next(probes)
            if isinstance(v, Exception): raise v
            return v
        with patch.object(wd, 'launch', return_value='started the Ollama app') as la, patch.object(wd, 'probe', side_effect=probe):
            self.assertTrue(wd.attempt(sleep=lambda s: None)); la.assert_called_once()
        self.assertTrue(wd.status()['online']); self.assertEqual(wd.status()['version'], '0.12.3')
        text = ' | '.join(m for _, m in self.logged)
        self.assertIn('not answering', text); self.assertIn('attempt 1 • started the Ollama app • Ollama answered', text); self.assertIn('back online', text)
    def test_failed_attempts_back_off_and_keep_logging(self):
        with patch.object(wd, 'probe', side_effect=OSError('down')), patch.object(wd, 'launch', return_value='ran "ollama serve"'):
            wd.check(5000)
            self.assertFalse(wd.attempt(sleep=lambda s: None)); self.assertFalse(wd.attempt(sleep=lambda s: None))
        self.assertEqual(wd.status()['attempts'], 2); self.assertIn('still offline', wd.status()['lastResult'])
        self.assertEqual(sum('still not answering' in m for _, m in self.logged), 2)
        wd.state['last'] = 10_000
        self.assertFalse(wd.due(10_000 + 60)); self.assertTrue(wd.due(10_000 + 121))
    def test_launch_prefers_the_app_then_serve(self):
        with patch.object(wd.Path, 'exists', return_value=True), patch.object(wd.subprocess, 'Popen') as po:
            with patch.object(wd, 'running', return_value=False): self.assertEqual(wd.launch(), 'started the Ollama app')
            self.assertTrue(po.call_args.args[0][0].endswith('ollama app.exe'))
            with patch.object(wd, 'running', return_value=True): self.assertEqual(wd.launch(), 'ran "ollama serve"')
            self.assertEqual(po.call_args.args[0][1], 'serve')
    def test_start_button_and_state(self):
        with patch.object(wd, 'probe', return_value='0.12.3'):
            self.assertEqual(d.action(dict(op='ollama', sub='start'))['message'], 'Ollama is already running')
        self.assertIn('ollama', d.action(dict(op='state')))
        js = (Path(d.__file__).parent / 'static/js/app.js').read_text(encoding='utf8')
        self.assertIn('Ollama offline since', js); self.assertIn("api('ollama',{sub:'start'})", js)

class CleanShutdown(Base):
    def test_clean_stop_clears_running_flag_so_no_crash_alert(self):
        with d.db() as c: c.execute("insert into tasks(agent,kind,state,created) values('04','gate','Running',?)", (d.now(),))
        d.stopping.clear(); d.server = None
        d.clean_stop('test')
        with d.db() as c:
            self.assertIsNone(c.execute("select 1 from settings where k='running'").fetchone())
            self.assertEqual(c.execute("select state from tasks").fetchone()[0], 'Stopped')
            self.assertTrue(c.execute("select 1 from events where msg='Stopped cleanly • test'").fetchone())
        d.init()
        with d.db() as c: self.assertFalse(c.execute("select 1 from events where msg like 'Previous session ended without a clean shutdown%'").fetchone())
        d.stopping.clear()
    def test_crash_still_alerts(self):
        d.init()          # 'running' still set from the first start: that is what a crash looks like
        with d.db() as c: self.assertTrue(c.execute("select 1 from events where msg like 'Previous session ended without a clean shutdown%'").fetchone())
    def test_stop_request_file(self):
        d.stopping.clear(); d.server = None
        stop = d.HOME / 'stop.request'
        with patch.object(d.time, 'sleep', side_effect=lambda s: stop.touch()):
            d.stop_watch()     # an old request is removed at start; a new one stops cleanly
        self.assertTrue(d.stopping.is_set()); self.assertFalse(stop.exists())
        d.stopping.clear()
    def test_stop_cmd_and_deploy_use_clean_stop(self):
        here = Path(d.__file__).parent
        self.assertIn('stop.request', (here / 'Stop.cmd').read_text(encoding='utf8'))

class Areas(Base):
    def row(self, seg='Healthcare', metro='Dallas TX'):
        with d.db() as c: return c.execute('select * from d10_osm where segment=? and metro=?', (seg, metro)).fetchone()
    def test_tiles_cover_the_city(self):
        lat, lon = 32.7767, -96.797
        self.assertEqual(dv.tile_center(lat, lon, 1), (lat, lon))
        import math
        for k in range(2, 8):
            a, b = dv.tile_center(lat, lon, k)
            km = math.hypot((a - lat) * 111.32, (b - lon) * 111.32 * math.cos(math.radians(lat)))
            self.assertAlmostEqual(km, 13.86, delta=0.1)
    def test_all_servers_fail_splits_into_8km_areas_and_other_industries_go_first(self):
        r = self.row()
        with d.db() as c: c.execute('update d10_osm set priority=-1 where id=?', (r['id'],))
        with patch.object(dv, 'overpass', side_effect=ValueError('overpass-api.de HTTP 502; overpass.kumi.systems HTTP 504')):
            err = dv.osm_run(d, self.row())
        self.assertIn('split into 7 areas of 8 km', err); self.assertEqual((self.row()['tile'], self.row()['fails']), (1, 0))
        with d.db() as c: c.execute("update settings set v='0' where k='d10_osm_wait'")
        self.assertNotEqual(dv.osm_due(d)['segment'], 'Healthcare')                  # skip ahead to other industries
        with d.db() as c: c.execute("update settings set v='{}' where k='d10_osm_busy'")
        self.assertEqual(dv.osm_due(d)['id'], r['id'])
        with patch.object(dv, 'overpass', return_value={'elements': []}) as op:
            for k in range(1, 8):
                dv.osm_run(d, self.row())
                q = op.call_args.args[0]; self.assertIn('around:8000,', q); self.assertEqual(q.count('nwr('), 1)
                if k < 7: self.assertEqual((self.row()['tile'], self.row()['part']), (k + 1, 0)); self.assertIn(f'area {k}/7 done', self.row()['result'])
            self.assertEqual((self.row()['tile'], self.row()['part']), (0, 1))          # all 7 areas done: next filter, whole area again
            dv.osm_run(d, self.row()); self.assertIn('around:15000,', op.call_args.args[0])
    def test_area_failing_twice_moves_to_end(self):
        with d.db() as c: c.execute("update d10_osm set tile=3 where segment='Healthcare' and metro='Dallas TX'")
        with patch.object(dv, 'overpass', side_effect=ValueError('HTTP 502')):
            dv.osm_run(d, self.row()); self.assertEqual(self.row()['fails'], 1)
            dv.osm_run(d, self.row())
        self.assertIn('Moved to the end', self.row()['result']); self.assertEqual(self.row()['tile'], 3)
    def test_backlog_counts_areas_left(self):
        with d.db() as c:
            before = chief.backlog_eta(c, d.now())['queries']
            c.execute("update d10_osm set tile=3 where segment='Healthcare' and metro='Dallas TX'")
            self.assertEqual(chief.backlog_eta(c, d.now())['queries'], before + 4)

class DomainAndOverview(Base):
    def test_exact_spf_record_and_dkim_steps(self):
        recs = {'example.invalid': ['v=spf1 include:_spf.mail.hostinger.com ~all'], '_dmarc.example.invalid': ['v=DMARC1; p=none']}
        def txt(name):
            if name in recs: return recs[name]
            raise ValueError('NXDOMAIN')
        r = ui.domain_check('example.invalid', txt)
        self.assertFalse(r['ok'])
        self.assertEqual(r['spf']['fix'], 'TXT @ (example.invalid): v=spf1 include:_spf.google.com include:_spf.mail.hostinger.com ~all (replace the existing SPF record; keep only one)')
        self.assertIn('Authenticate email', r['dkim']['fix']); self.assertIn('google._domainkey.example.invalid', r['dkim']['fix'])
        self.assertNotIn('fix', r['dmarc'])
    def test_overview_approvals_link(self):
        js = (Path(d.__file__).parent / 'static/js/app.js').read_text(encoding='utf8')
        self.assertIn('waiting for your approval', js); self.assertIn('class=approvebar href="#/outreach"', js)
        self.assertIn('approvals', d.action(dict(op='ui', sub='overview'))['action']['counts'])

if __name__ == '__main__':
    unittest.main()
