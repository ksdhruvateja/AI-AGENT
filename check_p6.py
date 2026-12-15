"""Phase 6 tests: Agent 19 Chief AI Manager. No network, Ollama or Gmail."""
import desk as d, chief as ch, agents as ag, models as mm, discovery as dv
import tempfile, unittest, json, time
from pathlib import Path
from unittest.mock import patch, MagicMock

class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        d.HOME = Path(tmp.name); d.init()
        for t in [patch.object(mm, 'loaded', return_value=[]), patch.object(mm, 'installed', return_value={'qwen3.5:4b', 'qwen3.5:9b'}),
                  patch.object(d, 'ollama', side_effect=OSError('no model in tests'))]:
            t.start(); self.addCleanup(t.stop)
        now = d.now()
        with d.db() as c:
            for agent, kind, state, res in (('04', 'gate', 'Done', 'Prospect 72'), ('04', 'gate', 'Failed', 'Ollama URLError · site back in the queue'), ('04', 'gate', 'Done', 'Prospect 40'),
                                            ('16', 'bid source', 'Failed', 'Failed · Site refused automated reading (HTTP 403/401/429)'), ('07', 'prepare', 'Done', 'Waiting for owner')):
                c.execute('insert into tasks(agent,kind,ref,state,created,started,finished,result) values(?,?,?,?,?,?,?,?)', (agent, kind, '7' if agent == '04' else '1', state, now - 100, now - 100, now - 90, res))
    def ask(self, q): return d.action(dict(op='chief', sub='ask', q=q))

class Intents(unittest.TestCase):
    def test_rules(self):
        a = MagicMock(); a.ollama.side_effect = OSError('down')
        for q, want in {'show me everything the agents did today': 'today', 'what failed overnight?': 'failures', 'pause outgoing mail': 'control',
                        'how is agent 04 doing': 'agent', 'any bids due soon?': 'bids', 'top prospects': 'prospects', 'what needs my decision': 'decisions',
                        'how long will the backlog take': 'discovery', 'which models are loaded': 'models', 'meetings this week': 'meetings', 'xyzzy': 'help'}.items():
            self.assertEqual(ch.classify(a, q)[0], want, q)
        self.assertEqual(ch.classify(a, 'turn on sending now')[0], 'refuse'); self.assertEqual(ch.classify(a, 'approve the proposal')[0], 'refuse')
    def test_model_only_picks_a_label(self):
        a = MagicMock(); a.ollama.return_value = '{"intent":"drop table leads"}'
        self.assertEqual(ch.classify(a, 'hmm'), ('help', 'fallback'))
        a.ollama.return_value = '{"intent":"bids"}'; self.assertEqual(ch.classify(a, 'hmm'), ('bids', 'qwen3.5:9b'))

class Answers(Base):
    def test_today_from_database(self):
        r = self.ask('Show me everything the agents did today')
        self.assertEqual(r['intent'], 'today')
        self.assertIn('Today: 3 tasks done, 2 failed, 1 recovered', r['answer'])
        self.assertIn('04 Lead Qualifier: 2 done, 1 failed, 1 recovered', r['answer']); self.assertIn('16 ', r['answer'])
        with d.db() as c: self.assertEqual(c.execute('select intent from chief_chat').fetchone()[0], 'today')
    def test_read_only_connection(self):
        c = ch.ro(d)
        with self.assertRaises(Exception): c.execute("delete from leads")
        c.close()
    def test_every_intent_answers(self):
        for q in ('what failed', 'top prospects', 'discovery backlog', 'emails sent', 'replies', 'what needs my decision', 'meetings', 'proposals', 'bids',
                  'performance metrics', 'models', 'agent 04 status', 'help'):
            r = self.ask(q); self.assertTrue(r['answer'], q)
    def test_backlog_eta(self):
        with d.db() as c:
            for i in range(30): c.execute("insert into d10_candidates(domain,url,title,snippet,segment,metro,via,added) values(?,?,?,'','x','y','z',1)", (f'd{i}.com', 'u', 't'))
            c.execute("update tasks set created=?,finished=? where agent='04'", (d.now() - 3600, d.now()))
            eta = ch.backlog_eta(c, d.now())
        self.assertEqual((eta['waiting'], eta['perHour'], eta['queueHours']), (30, 3.0, 10.0))
        self.assertEqual(eta['sites'], 30 + eta['searches'] * dv.OSM_TAKE); self.assertGreater(eta['searches'], 0)
        self.assertEqual(eta['hours'], round(eta['sites'] / 3.0, 1))
    def test_refusal(self):
        r = self.ask('turn on sending and send all drafts')
        self.assertEqual(r['intent'], 'refuse'); self.assertIsNone(r['action']); self.assertIn('stay with you', r['answer'])

class Controls(Base):
    def test_pause_mail_needs_confirm(self):
        r = self.ask('pause outgoing mail'); self.assertEqual(r['action']['control'], 'pause_mail')
        with self.assertRaisesRegex(ValueError, 'Confirm'): d.action(dict(op='chief', sub='control', control='pause_mail'))
        d.action(dict(op='chief', sub='control', control='pause_mail', confirm=True))
        with d.db() as c: self.assertTrue(ag.mail_held(c))
    def test_pause_resume_agent_and_all(self):
        r = self.ask('pause agent 04'); self.assertEqual((r['action']['control'], r['action']['agent']), ('stop', '04'))
        d.action(dict(op='chief', sub='control', confirm=True, **{k: r['action'][k] for k in ('control', 'agent')}))
        self.assertFalse(ag.allowed(d, '04'))
        r = self.ask('resume agent 04'); d.action(dict(op='chief', sub='control', confirm=True, control=r['action']['control'], agent='04'))
        self.assertTrue(ag.allowed(d, '04'))
        d.action(dict(op='chief', sub='control', confirm=True, control='pause_all'))
        with d.db() as c: self.assertTrue(ag.paused(c))
        d.action(dict(op='chief', sub='control', confirm=True, control='resume_all'))
        with d.db() as c: self.assertFalse(ag.paused(c))
    def test_research_only_and_retry(self):
        self.assertEqual(self.ask('research only please')['action']['control'], 'research_only')
        d.action(dict(op='chief', sub='control', confirm=True, control='research_only'))
        with d.db() as c: self.assertTrue(ag.mail_held(c))
        self.assertEqual(self.ask('retry the failed tasks')['action']['control'], 'retry')
    def test_nothing_else(self):
        for k in ('send', 'autonomy', 'mailresume', 'emergency', 'delete'):
            with self.assertRaisesRegex(ValueError, 'can only run'): d.action(dict(op='chief', sub='control', control=k, confirm=True))
        r = self.ask('resume sending mail'); self.assertIsNone(r['action']); self.assertIn('cannot turn mail', r['answer'])

class Daily(Base):
    def test_daily_summary_once(self):
        with d.db() as c: c.execute('update tasks set created=created-86400')
        self.assertEqual(ch.tick(d), 1); self.assertEqual(ch.tick(d), 0)
        r = d.action(dict(op='chief', sub='status'))['daily'][0]
        self.assertIn('3 tasks done, 2 failed, 1 recovered', r['text'])
    def test_registry_all_built(self):
        a = {z['id']: z for z in d.action(dict(op='agents', sub='dashboard'))['agents']}
        self.assertEqual({k: v['build'] for k, v in a.items()},
                         {f'{i:02d}': 'Built' for i in range(1, 29)})

if __name__ == '__main__': unittest.main()
