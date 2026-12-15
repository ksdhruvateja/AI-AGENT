"""Phase 0 tests: data folder, agent registry, tasks, retries, stalls, controls, model manager, restore.
No network and no Ollama: SMTP, Ollama and web requests are simulated."""
import desk as d, agents as ag, models as mm, storage, research, discovery as dv, pipeline as p
import tempfile, unittest, sqlite3, json, os, time, threading, hashlib
from pathlib import Path
from contextlib import closing
from unittest.mock import patch, MagicMock
from urllib.error import HTTPError
import io

def fresh(t):
    d.HOME = Path(t.name); d.init()
    d.account = 'sender@example.org'; d.password = 'dummy'; d.enabled = False; d.auto_since = 0
    d.action(dict(op='settings', postal='1 Main St, Dallas TX 75201'))

class Storage(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name); self.old = root/'Local'/'OmniProDesk'; self.new = root/'Data'
        self.old.mkdir(parents=True)
        with closing(sqlite3.connect(self.old/'desk.sqlite')) as c, c:
            c.execute('create table leads(id integer primary key,email text)'); c.executemany('insert into leads(email) values(?)', [('a@x.com',), ('b@y.com',)])
            c.execute('create table events(id integer primary key,msg text)'); c.execute("insert into events(msg) values('hi')")
        (self.old/'ResearchInbox').mkdir(); (self.old/'ResearchInbox'/'note.txt').write_text('x')
        (self.old/'calendar.json').write_text('{}')
        env = patch.dict(os.environ, {'LOCALAPPDATA': str(root/'Local'), 'OMNI_DATA': str(self.new)}); env.start(); self.addCleanup(env.stop)
    def digest(self): return hashlib.sha256((self.old/'desk.sqlite').read_bytes()).hexdigest()
    def test_migrate_once_and_verify(self):
        self.assertEqual(storage.current(), self.old)
        before = self.digest(); out = []
        self.assertEqual(storage.migrate(out.append), self.new)
        self.assertEqual(storage.counts(self.new/'desk.sqlite'), {'events': 1, 'leads': 2})
        self.assertTrue((self.new/'ResearchInbox'/'note.txt').exists() and (self.new/'calendar.json').exists())
        self.assertIn('counts verified', (self.new/'MIGRATED-FROM.txt').read_text())
        self.assertEqual(self.digest(), before)                  # old folder untouched
        self.assertEqual(storage.current(), self.new)
        with closing(sqlite3.connect(self.new/'desk.sqlite')) as c, c: c.execute("insert into leads(email) values('c@z.com')")
        self.assertEqual(storage.migrate(out.append), self.new)   # second start: no copy over newer data
        self.assertEqual(storage.counts(self.new/'desk.sqlite')['leads'], 3)
    def test_failed_verification_keeps_old(self):
        real = storage.counts
        with patch.object(storage, 'counts', side_effect=lambda p: {**real(p), 'leads': 99} if 'migrating' in str(p) else real(p)):
            out = []; self.assertEqual(storage.migrate(out.append), self.old)
        self.assertIn('row counts differ', out[-1])
        self.assertFalse((self.new/'desk.sqlite').exists()); self.assertFalse((self.new/'desk.sqlite.migrating').exists())
        self.assertEqual(storage.current(), self.old)
    def test_new_install(self):
        (self.old/'desk.sqlite').unlink()
        self.assertEqual(storage.current(), self.new); self.assertEqual(storage.migrate(lambda m: None), self.new)

class Agents(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); fresh(self.tmp)
        for t in [patch.object(mm, 'loaded', return_value=[]), patch.object(mm, 'installed', return_value={'qwen3.5:4b', 'qwen3.5:9b', 'qwen3-embedding:0.6b'})]:
            t.start(); self.addCleanup(t.stop)
        self.smtp = MagicMock(); s = patch.object(d, 'smtp', return_value=self.smtp); s.start(); self.addCleanup(s.stop)
        import outreach   # Phase 2 business-hours and fresh-inbox rules are tested in check_p2.py
        for k, v in (('next_open', lambda t, z: t), ('inbox_fresh', lambda a: True)): q = patch.object(outreach, k, v); q.start(); self.addCleanup(q.stop)
    def dash(self): return d.action(dict(op='agents', sub='dashboard'))
    def agent(self, i): return next(a for a in self.dash()['agents'] if a['id'] == i)
    def test_registry_and_unknown_agent(self):
        a = self.dash()['agents']; self.assertEqual([x['id'] for x in a], [f'{i:02d}' for i in range(1, 29)])   # 01-19 sales, 20-28 marketing (13 Dec)
        for x in a:
            if x['build'] == 'Not built':
                self.assertEqual(x['state'], 'Not built'); self.assertIsNone(x['done']); self.assertIsNone(x['pending'])
        self.assertEqual({x['id'] for x in a if x['build'] == 'Not built'}, {r[0] for r in ag.REGISTRY if r[4] == 'Not built'})   # shrinks as phases are built
        self.assertNotIn('35b', json.dumps(ag.REGISTRY))
        proposal = self.agent('11')
        self.assertEqual((proposal['model'], proposal['assigned']), ('qwen3.6:27b', 'qwen3.5:9b'))
        self.assertTrue(all(x['build'] == 'Built' for x in a))
        with self.assertRaisesRegex(ValueError, 'Unknown agent'):
            d.action(dict(op='agents', sub='stop', agent='99'))
    def test_memory_tables(self):
        with d.db() as c:
            for t in ('agents', 'tasks', 'agent_log', 'errors', 'meetings', 'partnerships', 'deals', 'owner_prefs'): self.assertTrue(ag.has(c, t), t)
        self.assertEqual(len(ag.MEMORY), 15)
    def test_task_success_and_average(self):
        with ag.task(d, '02', 'study', ref=5, source='https://acme.com', target='finds.report', label='Brief') as t:
            self.assertEqual(self.agent('02')['state'], 'Running'); self.assertEqual(ag.current(), '02'); t.ok('saved')
        x = self.agent('02')
        self.assertEqual((x['state'], x['done'], x['failed'], x['last_success']), ('Idle', 1, 0, 'Brief · saved'))
        self.assertEqual((x['source'], x['target']), ('https://acme.com', 'finds.report')); self.assertEqual(ag.current(), '')
    def test_failure_retry_with_backoff(self):
        with d.db() as c: c.execute("insert into d10_candidates(domain,url,state,added) values('acme.com','https://acme.com/','Skipped',1)")
        with self.assertRaises(TimeoutError):
            with ag.task(d, '04', 'qualify', ref='acme.com'): raise TimeoutError('ollama')
        with d.db() as c:
            t = c.execute('select * from tasks').fetchone(); self.assertEqual(t['state'], 'Retry')
            self.assertGreaterEqual(t['next_at'], d.now() + 119)
            self.assertEqual(c.execute('select count(*) from errors').fetchone()[0], 1)
        x = self.agent('04'); self.assertEqual(x['state'], 'Recovering'); self.assertIn('Automatic retry 2/3', x['next_action'])
        self.assertEqual(ag.maintain(d, True), 0)                  # not due yet
        with d.db() as c: c.execute('update tasks set next_at=0')
        self.assertEqual(ag.maintain(d, True), 1)
        with d.db() as c:
            self.assertEqual(c.execute("select state from d10_candidates").fetchone()[0], 'New')
            self.assertEqual(c.execute("select state from tasks").fetchone()[0], 'Requeued')
        with ag.task(d, '04', 'qualify', ref='acme.com') as t: t.ok()
        with d.db() as c: self.assertEqual(c.execute("select attempts from tasks order by id desc").fetchone()[0], 2)
        self.assertEqual(self.agent('04')['retries'], 1)
    def test_manual_retry_keeps_scheduler_failures_visible(self):
        with ag.task(d, '01', 'map', ref='1') as task:
            task.fail('Busy')
        self.assertEqual(self.dash()['retryable'], 0)
        self.assertEqual(d.action(dict(op='agents', sub='retry', agent='01')), 0)
        with d.db() as c:
            self.assertEqual(c.execute("select state from tasks where kind='map'").fetchone()[0], 'Failed')

    def test_retry_gives_up_after_three(self):
        for i in range(3):
            with ag.task(d, '04', 'qualify', ref='x.com') as t: t.fail('down')
        with d.db() as c: self.assertEqual(c.execute("select state,attempts from tasks order by id desc").fetchone()[:], ('Failed', 3))
        self.assertIn('Waiting for owner', self.agent('04')['next_action'])
        self.assertEqual(d.action(dict(op='agents', sub='retry', agent='04')), 1)
    def test_stalled_task_reset(self):
        with d.db() as c:
            c.execute("insert into tasks(agent,kind,ref,state,attempts,created,started) values('06','pipeline','7','Running',1,1,1)")
            c.execute("update agents set status='Running',heartbeat=1 where id='06'")
            c.execute("insert into work7(fid,track,state,updated) values(7,'Local','Running',1)")
        self.assertEqual(ag.maintain(d, True), 2)                 # reset, then retried in the same pass
        with d.db() as c:
            self.assertEqual(c.execute('select state from tasks').fetchone()[0], 'Requeued')
            self.assertTrue(c.execute("select 1 from agent_log where msg like 'Stalled task reset%'").fetchone())
            self.assertEqual(c.execute('select state from work7').fetchone()[0], 'Waiting')
    def test_restart_marks_interrupted_tasks(self):
        with d.db() as c: c.execute("insert into tasks(agent,kind,state,created,started) values('01','map','Running',1,1)")
        with d.db() as c: ag.setup(c); self.assertEqual(c.execute('select state from tasks').fetchone()[0], 'Stalled')
    def test_stop_agent_skips_its_work(self):
        d.action(dict(op='campaign', mode='d10', sub='toggle', on=True))
        with d.db() as c: c.execute("insert into d10_candidates(domain,url,state,added,segment,metro,via) values('acme.com','https://acme.com/','New',1,'Manufacturing','Dallas TX','x')")
        d.action(dict(op='agents', sub='stop', agent='04')); d.action(dict(op='agents', sub='stop', agent='01'))
        self.assertEqual(self.agent('04')['state'], 'Stopped')
        with patch.object(dv, 'qualify') as q, patch.object(dv, 'searx') as s: self.assertFalse(p.tick(d)); q.assert_not_called(); s.assert_not_called()
        d.action(dict(op='agents', sub='start', agent='04'))
        with patch.object(dv, 'qualify', return_value='Low') as q: self.assertTrue(p.tick(d)); q.assert_called_once()
        self.assertEqual(self.agent('02')['done'], 1)   # Phase 1: Agent 02 owns per-company research; 04 runs inside it
    def test_stopped_channel_watch_not_scanned(self):
        with d.db() as c: c.execute("update watches set active=0"); c.execute("insert into watches(channel,source,active,due) values('Public sector','https://bids.example.org/feed',1,0)")
        d.action(dict(op='agents', sub='stop', agent='16'))
        with patch.object(research, 'fetch') as f, patch.object(p, 'tick', return_value=False): research.tick(d); f.assert_not_called()
    def queue_mail(self):
        d.action(dict(op='add', email='buyer@acme-fab.com', company='Acme', need='web'))
        d.action(dict(op='queue', id=1, subject='Hello', body='Hi there'))
        with d.db() as c: c.execute('update mail set due=0')
    def test_send_recorded_and_not_retried(self):
        self.queue_mail(); d.deliver()
        self.smtp.send_message.assert_called_once()
        with d.db() as c: t = dict(c.execute("select * from tasks where agent='07'").fetchone())
        self.assertEqual((t['kind'], t['state'], t['target']), ('send', 'Done', 'buyer@acme-fab.com'))
        self.assertNotIn('send', ag.RETRY)
    def test_research_only_holds_mail(self):
        self.queue_mail(); d.enabled = True
        d.action(dict(op='agents', sub='researchonly'))
        self.assertFalse(d.enabled)
        d.deliver(); self.smtp.send_message.assert_not_called()
        with self.assertRaisesRegex(ValueError, 'held'): d.action(dict(op='toggle', on=True))
        d.action(dict(op='agents', sub='mailresume')); self.assertFalse(d.enabled)      # lifting the hold never enables sending
        d.deliver(); self.smtp.send_message.assert_called_once()
    def test_pause_all_and_emergency(self):
        self.queue_mail(); d.enabled = True
        d.action(dict(op='agents', sub='pauseall'))
        d.deliver(); self.smtp.send_message.assert_not_called()
        self.assertFalse(ag.allowed(d, '01')); self.assertEqual(self.agent('01')['state'], 'Paused')
        d.action(dict(op='agents', sub='resume')); self.assertTrue(ag.allowed(d, '01'))
        d.action(dict(op='agents', sub='emergency'))
        x = self.dash(); self.assertTrue(x['paused'] and x['mailHold']); self.assertFalse(d.enabled)
        with d.db() as c: self.assertTrue(c.execute("select 1 from events where msg like 'EMERGENCY STOP%'").fetchone())
    def test_stop_outreach_agent(self):
        self.queue_mail(); d.enabled = True
        d.action(dict(op='agents', sub='stop', agent='07')); d.deliver(); self.smtp.send_message.assert_not_called()
    def test_reply_analysis_task(self):
        with d.db() as c: c.execute("insert into conversations(lid,token,sender,subject,body,received) values(1,'t','sender@example.org','Re: hi','Not interested',1)")
        with patch.object(d, 'ollama', side_effect=['Declined', [0.1, 0.2]]): self.assertTrue(d.analyze())
        with d.db() as c: self.assertEqual(c.execute("select agent,kind,state from tasks").fetchone()[:], ('09', 'reply', 'Done'))
    def test_backup_and_restore(self):
        name = Path(d.action(dict(op='agents', sub='backup'))).name
        d.action(dict(op='add', email='later@acme-fab.com', company='Later', need='x'))
        with self.assertRaises(ValueError): d.action(dict(op='agents', sub='restore', name=name, confirm='yes'))
        with self.assertRaises(ValueError): d.action(dict(op='agents', sub='restore', name='../desk.sqlite', confirm='RESTORE'))
        safety = d.action(dict(op='agents', sub='restore', name=name, confirm='RESTORE'))
        self.assertTrue((d.HOME/safety).exists())
        x = d.action(dict(op='state')); self.assertEqual(x['leads'], [])
        dash = self.dash(); self.assertTrue(dash['paused'] and dash['mailHold'])
    def test_desk_ollama_goes_through_manager(self):
        seen = []
        def post(path, payload, timeout): seen.append((path, payload['model'])); return {'response': 'ok', 'done_reason': 'stop'}
        with patch.object(mm, 'post', side_effect=post):
            with ag.task(d, '04', 'test'): self.assertEqual(d.ollama('qwen3.5:4b', 'hi'), 'ok')
        self.assertEqual(seen, [('generate', 'qwen3.5:4b')]); self.assertEqual(mm.last, 'qwen3.5:4b')

class ModelManager(unittest.TestCase):
    def setUp(self):
        mm.waiting.clear(); mm.busy = None; mm.last = ''; mm.events.clear(); mm._noted.clear()
        t = patch.object(mm, 'installed', return_value={'qwen3.5:4b', 'qwen3.5:9b'}); t.start(); self.addCleanup(t.stop)
    def ticket(self, model, age=0): t = dict(model=model, agent='', ts=time.time() - age); mm.waiting.append(t); return t
    def test_groups_by_loaded_model(self):
        mm.last = 'qwen3.5:4b'; nine = self.ticket('qwen3.5:9b'); four = self.ticket('qwen3.5:4b')
        self.assertIs(mm.pick(), four)
        mm.waiting.remove(four); self.assertIs(mm.pick(), nine)
    def test_large_only_when_alone_and_no_starvation(self):
        big = self.ticket('qwen3.6:27b', 5); small = self.ticket('qwen3.5:9b')
        self.assertIs(mm.pick(), small); mm.waiting.remove(small); self.assertIs(mm.pick(), big)
        mm.waiting.clear(); mm.last = 'qwen3.5:4b'; old = self.ticket('qwen3.5:9b', 61); self.ticket('qwen3.5:4b')
        self.assertIs(mm.pick(), old)
    def test_missing_large_falls_back(self):
        self.assertEqual(mm.choose('qwen3.6:27b'), 'qwen3.5:9b'); self.assertIn('not installed', mm.events[-1]['msg'])
        self.assertEqual(mm.choose('qwen3.5:4b'), 'qwen3.5:4b')
    def test_oom_falls_back_to_9b(self):
        calls = []
        def post(path, payload, timeout):
            if 'prompt' in payload: calls.append(payload['model'])     # model requests only (unload/reload calls carry no prompt)
            if payload['model'] == 'qwen3.6:27b': raise HTTPError('u', 500, 'err', {}, io.BytesIO(b'{"error":"CUDA error: out of memory"}'))
            return {'response': 'fine'}
        with patch.object(mm, 'installed', return_value={'qwen3.6:27b', 'qwen3.5:9b'}), patch.object(mm, 'post', side_effect=post):
            self.assertEqual(mm.run('qwen3.6:27b', {'prompt': 'x'}, agent='11')['response'], 'fine')
        self.assertEqual(calls, ['qwen3.6:27b', 'qwen3.5:9b']); self.assertTrue(any('out of memory' in e['msg'] and 'Retried with qwen3.5:9b' in e['msg'] for e in mm.events))
        self.assertEqual(mm.last, 'qwen3.5:9b')
    def test_serialized(self):
        active = []; peak = []
        def post(path, payload, timeout):
            active.append(1); peak.append(len(active)); time.sleep(0.05); active.pop(); return {'response': 'ok'}
        with patch.object(mm, 'post', side_effect=post):
            th = [threading.Thread(target=mm.run, args=(m, {'prompt': 'x'})) for m in ['qwen3.5:4b', 'qwen3.5:9b', 'qwen3.5:4b', 'qwen3.5:9b']]
            [t.start() for t in th]; [t.join() for t in th]
        self.assertEqual(max(peak), 1); self.assertEqual(sum(v['calls'] for v in mm.stats.values()) >= 4, True)
    def test_errors_propagate(self):
        with patch.object(mm, 'post', side_effect=OSError('refused')):
            with self.assertRaises(OSError): mm.run('qwen3.5:4b', {'prompt': 'x'})
        self.assertIsNone(mm.busy)

if __name__ == '__main__': unittest.main()
