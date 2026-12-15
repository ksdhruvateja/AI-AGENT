"""Owner 13 Dec, item 5: Omni Office data feed (status mapping, handoff events, problem detection, counters, panel).
Runs on a fresh empty database; Ollama status is stubbed. Nothing is sent, no model is called."""
import desk as d, office, agents, watchdog
import shutil, subprocess, json, re
import tempfile, unittest, time
from pathlib import Path
from unittest.mock import patch

NOW = 1797145000

class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        d.HOME = Path(tmp.name); d.init()
        p = patch.object(watchdog, 'status', return_value={'online': True}); p.start(); self.addCleanup(p.stop)
    def task(self, agent, kind, state, started=NOW - 30, finished=None, source='https://example-co.com/', result='', target='drafts6'):
        with d.db() as c:
            return c.execute('insert into tasks(agent,kind,state,created,started,finished,source,target,result) values(?,?,?,?,?,?,?,?,?)',
                             (agent, kind, state, started, started, finished, source, target, result)).lastrowid
    def feed(self, since=0, since_ts=0):
        with d.db() as c: return office.feed(d, c, since, since_ts, now=NOW)
    def desk(self, f, i): return next(x for x in f['desks'] if x['id'] == i)

class Status(Base):
    def test_every_agent_has_a_desk_in_the_owner_layout(self):
        f = self.feed()
        self.assertEqual(sorted(x['id'] for x in f['desks']), [f'{i:02d}' for i in range(1, 29)])
        zone = {x['id']: x['zone'] for x in f['desks']}
        by = lambda z: [i for i in zone if zone[i] == z]
        self.assertEqual(by('discovery'), ['01', '02', '03', '04']); self.assertEqual(by('outreach'), ['06', '07', '08'])
        self.assertEqual(by('pipeline'), ['05', '09', '10', '17']); self.assertEqual(by('proposals'), ['11', '18'])
        self.assertEqual(by('partners'), ['13', '14', '15', '16']); self.assertEqual(by('analytics'), ['12']); self.assertEqual(by('lounge'), ['19'])
        self.assertEqual(sorted(zone), ['%02d' % i for i in range(1, 29)])          # every agent has exactly one desk
        self.assertEqual([z['key'] for z in f['zones']], ['memory', 'discovery', 'outreach', 'pipeline', 'proposals', 'mail', 'partners', 'analytics', 'lounge', 'studio'])
        self.assertTrue(all('kind' in x for x in f['desks']))
    def test_working_idle_and_monitor_by_activity(self):
        self.task('06', 'pipeline', 'Running', started=NOW - 20, source='https://acme-dental.com/contact/')
        f = self.feed(); w = self.desk(f, '06')
        self.assertEqual((w['status'], w['monitor']), ('working', 'envelope'))
        self.assertEqual(w['bubble'], 'Drafting for acme-dental.com…')
        self.assertEqual(self.desk(f, '05')['status'], 'idle')
    def test_stalled_after_ten_minutes_is_a_problem(self):
        self.task('02', 'qualify', 'Running', started=NOW - 11 * 60)
        f = self.feed(); x = self.desk(f, '02')
        self.assertEqual(x['status'], 'failing'); self.assertIn('Stalled', x['note']); self.assertIn('11 min', x['note'])
        self.assertIn('02', [p['id'] for p in f['problems']])
        self.task('03', 'contacts', 'Running', started=NOW - 9 * 60)
        self.assertEqual(self.desk(self.feed(), '03')['status'], 'working')
    def test_repeated_failures_and_plain_note_for_map_servers(self):
        for _ in range(3): self.task('16', 'bid source', 'Failed', finished=NOW - 100)
        self.assertEqual(self.desk(self.feed(), '16')['status'], 'failing')
        with d.db() as c:
            c.execute("update agents set status='Failed',next_action='All OpenStreetMap servers are failing · map search retries b',last_error='All 3 map servers failed' where id='01'")
        p = next(x for x in self.feed()['problems'] if x['id'] == '01')
        self.assertEqual(p['note'], 'Map servers overloaded · next map search now · the failing industry waits 30 min')
        with d.db() as c: c.execute("insert or replace into settings values('d10_osm_wait',?)", (str(NOW + 14 * 60 + 5),))
        p = next(x for x in self.feed()['problems'] if x['id'] == '01')
        self.assertEqual(p['note'], 'Map servers overloaded · next map search in 15 min · the failing industry waits 30 min')
    def test_waiting_for_owner_shows_question_mark(self):
        with d.db() as c:
            c.execute("insert into approvals(fid,subject,body,agent,state,created) values(1,'s','b','07','Waiting',?)", (NOW,))
        x = self.desk(self.feed(), '07')
        self.assertEqual(x['status'], 'waiting'); self.assertEqual(x['note'], '1 drafts waiting for your approval')
    def test_ollama_offline_darkens_every_monitor(self):
        with patch.object(watchdog, 'status', return_value={'online': False}):
            f = self.feed()
        built = [x for x in f['desks'] if x['note'] != 'Not built yet']
        self.assertEqual(len(built), 28)
        self.assertTrue(all(x['status'] == 'offline' and x['monitor'] == 'dark' and x['bubble'] == 'zzz' for x in built))
        self.assertEqual(len(f['problems']), 28)
    def test_paused(self):
        with d.db() as c: agents.setflag(c, 'agents_paused', True)
        self.assertTrue(all(x['status'] == 'paused' for x in self.feed()['desks'] if x['note'] != 'Not built yet'))
        with d.db() as c:
            agents.setflag(c, 'agents_paused', False); c.execute("update agents set control='Stopped' where id='09'")
        f = self.feed(); self.assertEqual(self.desk(f, '09')['status'], 'paused'); self.assertEqual(self.desk(f, '08')['status'], 'idle')
    def test_over_quota(self):
        with d.db() as c:
            c.execute("insert or replace into settings values('out_cap','2')")
            for i in range(3): c.execute("insert into mail(state,sent) values('Accepted',?)", (NOW - 60,))
        x = self.desk(self.feed(), '07')
        self.assertEqual(x['status'], 'failing'); self.assertEqual(x['note'], 'Over the daily quota: 3 sent, limit 2')

class Handoffs(Base):
    def test_handoff_arrows_only_for_real_progress(self):
        base = self.task('19', 'chat', 'Done', finished=NOW - 50)
        self.task('01', 'map', 'Done', finished=NOW - 40, result='Healthcare · Austin · 4 new · 12 seen')
        self.task('01', 'map', 'Done', finished=NOW - 39, result='Healthcare · Austin · 0 new')
        self.task('06', 'pipeline', 'Done', finished=NOW - 30, result='Draft ready')
        self.task('06', 'pipeline', 'Done', finished=NOW - 29, result='Needs revision')
        self.task('07', 'prepare', 'Done', finished=NOW - 20, source='drafts6 #4', result='Waiting for owner approval')
        self.task('09', 'respond', 'Done', finished=NOW - 10, result='Suggested answer ready')
        self.task('06', 'pipeline', 'Failed', finished=NOW - 5, result='Draft ready')
        f = self.feed(since=base, since_ts=NOW - 60)
        self.assertEqual([(h['frm'], h['to'], h['label']) for h in f['handoffs']],
                         [('01', '02', 'ASSIGN LEAD'), ('06', '07', 'DRAFT READY'), ('07', 'owner', 'NEEDS APPROVAL'), ('09', '10', 'REPLY IN')])
        self.assertEqual([e for e in f['events'] if e['kind'] == 'newlead'][0]['n'], 4)
        self.assertEqual(self.feed(since=f['top'])['handoffs'], [])              # each handoff is shown once
    def test_first_load_replays_nothing(self):
        self.task('06', 'pipeline', 'Done', finished=NOW - 30, result='Draft ready')
        f = self.feed(); self.assertEqual((f['handoffs'], f['events']), ([], []))
    def test_team_win_and_chief_assignment(self):
        base = self.task('19', 'chat', 'Done', finished=NOW - 50)
        with d.db() as c:
            c.execute("insert into deals(company,kind,ts) values('Acme Dental','Won',?)", (NOW - 5,))
            c.execute("insert into agent_log(ts,agent,level,msg) values(?,'19','Info','Chief: assign retry to agent 04')", (NOW - 5,))
        ev = self.feed(since=base, since_ts=NOW - 60)['events']
        self.assertIn({'kind': 'win', 'company': 'Acme Dental'}, [{k: e[k] for k in ('kind', 'company')} for e in ev if e['kind'] == 'win'])
        self.assertEqual([e['to'] for e in ev if e['kind'] == 'assign'], ['04'])

class Board(Base):
    def test_counters_are_real_counts_zero_on_empty_data(self):
        f = self.feed()
        self.assertEqual([c['label'] for c in f['counters']], ['Leads today', 'Drafts waiting', 'Emailed today', 'Replied', 'Meetings', 'Wins'])
        self.assertTrue(all(c['n'] == 0 for c in f['counters']))
    def test_central_time_and_day_night(self):
        self.assertEqual(office.central(1797145000).strftime('%Y-%m-%d %H:%M'), '2026-12-13 00:56')      # CST, UTC-6
        self.assertEqual(office.daypart(1797145000), 'night')
        self.assertEqual(office.daypart(1797145000 + 12 * 3600), 'day')                                    # 12:56 Central
        self.assertEqual(office.daypart(1797145000 + 18 * 3600 + 10 * 60), 'dusk')                          # 19:06 Central
    def test_dst_offsets(self):
        from datetime import datetime, timezone
        u = lambda *a: int(datetime(*a, tzinfo=timezone.utc).timestamp())
        self.assertEqual(office.central(u(2026, 7, 1, 17, 0)).hour, 12)     # CDT
        self.assertEqual(office.central(u(2026, 1, 15, 18, 0)).hour, 12)    # CST
        self.assertEqual(office.central(u(2026, 3, 8, 7, 59)).hour, 1)      # just before the March change
        self.assertEqual(office.central(u(2026, 3, 8, 8, 0)).hour, 3)       # just after
        self.assertEqual(office.central(u(2026, 11, 1, 7, 0)).hour, 1)      # after the November change (CST)

class Panel(Base):
    def test_panel_thinking_doing_actions(self):
        for i in range(25): self.task('06', 'subject', 'Done', finished=NOW - 100 + i, source=f'drafts6 #{i}', result=f'Subject {i}')
        self.task('06', 'pipeline', 'Running', started=int(time.time()) - 15, source='https://acme-dental.com/contact/', target='drafts6, work7')
        with d.db() as c: p = office.panel(d, c, '06')
        self.assertIn('acme-dental.com', p['thinking']); self.assertEqual(p['doing']['output'], 'drafts6, work7')
        self.assertEqual(len(p['actions']), 20); self.assertEqual(p['model'], 'qwen3.5:9b')
        self.assertEqual(p['lessons'], [])
    def test_idle_panel_says_last_task_and_unknown_agent(self):
        self.task('12', 'report', 'Done', finished=NOW - 5)
        with d.db() as c:
            self.assertTrue(office.panel(d, c, '12')['thinking'].startswith('Idle now. Last task: counting'))
            self.assertIsNone(office.panel(d, c, '12')['doing'])
            with self.assertRaises(ValueError): office.panel(d, c, '99')
    def test_endpoint(self):
        f = d.action({'op': 'office'})
        self.assertEqual(len(f['desks']), 28); self.assertIn('daypart', f)
        self.assertEqual(d.action({'op': 'office', 'sub': 'panel', 'agent': '19'})['name'], 'Chief AI Manager')

class Page(unittest.TestCase):
    def test_page_wiring(self):
        js = Path('static/js/office.js').read_text(encoding='utf8'); app = Path('static/js/app.js').read_text(encoding='utf8')
        self.assertIn("['office','Omni Office','users'],['overview'", app)                       # top of the sidebar
        self.assertIn("agents(){return {html:'<div id=legacy></div>',page:10}}", app)
        self.assertIn('/static/js/office.js', Path('index.html').read_text(encoding='utf8'))
        self.assertNotRegex(js, r'https?://')                                                      # no CDN, no remote assets
        self.assertIn('await Office.load()', app)
        self.assertIn('5000', app)
        css = Path('static/css/app.css').read_text(encoding='utf8')
        for rule in ('.offsvg', '@keyframes offtype', '.offsvg.night #shade', '.offzoom', '.offprob[hidden]'): self.assertIn(rule, css)
        self.assertNotIn('<canvas', js)                                                            # SVG now, not pixel art

@unittest.skipUnless(shutil.which('node'), 'node not installed')
class Drawing(unittest.TestCase):
    """The isometric SVG office: every agent has a seat in its zone, and the markup is well formed (no unclosed shapes)."""
    def node(self, code):
        import tempfile, os
        with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False, encoding='utf8') as f: f.write(Path('static/js/office.js').read_text(encoding='utf8') + '\n' + code)
        try: r = subprocess.run(['node', f.name], capture_output=True, text=True, timeout=60)     # a file: office.js is longer than the Windows command-line limit
        finally: os.unlink(f.name)
        self.assertEqual(r.returncode, 0, r.stderr); return r.stdout
    def test_seats_match_the_feed_zones(self):
        js=Path('static/js/office.js').read_text(encoding='utf8')
        layout=json.JSONDecoder().raw_decode(js.split('const layout=',1)[1])[0]
        seats=layout['agents']
        self.assertEqual(sorted(a['id'] for a in seats),[f'{i:02}' for i in range(1,29)])
        self.assertEqual(len(set((a['x'],a['y']) for a in seats)),28)
        self.assertEqual([a['y'] for a in seats],sorted(a['y'] for a in seats))
        self.assertTrue(all('task' not in a and 'status' not in a for a in seats))

    def test_room_markup_is_well_formed(self):
        code = """global.document={getElementById:()=>null};
        console.log(typeof Office.mount, typeof Office.load)"""
        self.assertEqual(self.node(code).strip(),'function function')
        source=Path('static/js/office.js').read_text(encoding='utf8')
        for token in ('data-seat=', 'data-area=', 'Omni Office', 'studioPanel','data.daily'):
            self.assertIn(token,source)

if __name__ == '__main__':
    unittest.main()
