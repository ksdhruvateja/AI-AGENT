"""Owner 13 Dec: qwen3.6:27b for proposal agents 11 and 18 with 9B fallback (out of memory or over 600 s), load only on demand,
unload right after and reload 4B/9B, every 27B call timed and shown on the Agents page. Ollama is faked: no model runs."""
import desk as d, models, agents, office
import tempfile, unittest, socket, io, json
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

class Fake:
    """Records every request to Ollama and answers like it would."""
    def __init__(self, big=None):
        self.calls = []; self.big = big
    def __call__(self, path, payload, timeout):
        self.calls.append((payload.get('model'), payload.get('keep_alive'), timeout, 'prompt' in payload))
        if payload.get('model') == models.LARGE and 'prompt' in payload and self.big: raise self.big
        if 'prompt' not in payload: return {}
        return dict(response='ok from ' + payload['model'], load_duration=28_500_000_000, eval_duration=15_000_000_000, eval_count=50, done=True)

class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        d.HOME = Path(tmp.name); d.init()
        self.recs = []
        for p in [patch.object(models, 'installed', return_value={models.LARGE, models.MEDIUM, models.SMALL}),
                  patch.object(models, 'loaded', return_value=[dict(name='qwen3.5:9b'), dict(name='qwen3.5:4b')]),
                  patch.object(models, 'recorder', self.store), patch.object(models, 'logger', None),
                  patch.object(models.time, 'sleep')]:
            p.start(); self.addCleanup(p.stop)
        models.large_log.clear(); models.events.clear()
        models.timed_out_prompts.clear()
    def store(self, r):
        self.recs.append(r)
        with d.db() as c:
            c.execute('insert into large_calls(ts,agent,model,used,outcome,seconds,load,gen,tokens,fallback) values(?,?,?,?,?,?,?,?,?,?)',
                      (r['ts'], r['agent'], r['model'], r['used'], r['outcome'], r['seconds'], r['load'], r['gen'], r['tokens'], r['fallback']))
    def go(self, fake, agent='11'):
        with patch.object(models, 'post', fake):
            return models.run(models.LARGE, dict(prompt='x', stream=False), 'generate', 180, agent)

class Large(Base):
    def test_27b_runs_with_600s_limit_then_unloads_and_reloads_4b_9b(self):
        f = Fake(); r = self.go(f)
        self.assertEqual(r['response'], 'ok from qwen3.6:27b')
        self.assertEqual(f.calls[0], (models.LARGE, '10m', 600, True))                   # the 27B call: 10 min limit
        self.assertEqual(f.calls[1], (models.LARGE, 0, 30, False))                       # unloaded right after
        self.assertEqual(f.calls[2:], [('qwen3.5:9b', '30m', 120, False), ('qwen3.5:4b', '30m', 120, False)])   # 4B and 9B back in memory
        rec = self.recs[0]
        self.assertEqual((rec['agent'], rec['used'], rec['outcome'], rec['load'], rec['gen'], rec['tokens']), ('11', models.LARGE, 'ok', 28.5, 15.0, 50))
    def test_over_600_seconds_falls_back_to_9b(self):
        f = Fake(big=socket.timeout('timed out')); r = self.go(f, '11')
        self.assertEqual(r['response'], 'ok from qwen3.5:9b')
        seq = [(m, k) for m, k, t, p in f.calls]
        self.assertEqual(seq[:3], [(models.LARGE, '10m'), (models.LARGE, 0), ('qwen3.5:9b', '30m')])   # cut off, unloaded, same request on 9B
        self.assertEqual(sum(1 for m, k in seq if m == models.LARGE and k == 0), 1)                     # unloaded once, not twice
        self.assertEqual(f.calls[2][2], 180)                                                           # 9B keeps the normal time limit
        self.assertEqual((self.recs[0]['outcome'], self.recs[0]['used']), ('over 600s', 'qwen3.5:9b'))
        self.assertIn('Retried with qwen3.5:9b', models.events[-1]['msg'])
        self.assertEqual(models.last, 'qwen3.5:9b')
    def test_out_of_memory_falls_back_to_9b(self):
        err = HTTPError('u', 500, 'err', {}, io.BytesIO(json.dumps({'error': 'model requires more system memory (18 GiB)'}).encode()))
        r = self.go(Fake(big=err), '18')
        self.assertEqual(r['response'], 'ok from qwen3.5:9b'); self.assertEqual(self.recs[0]['outcome'], 'out of memory')
    def test_no_retry_loop_on_27b(self):
        f = Fake(big=socket.timeout('timed out')); self.go(f)
        self.assertEqual(sum(1 for m, k, t, p in f.calls if m == models.LARGE and p), 1)       # one 27B try, not three
    def test_timed_out_proposal_prompt_is_9b_only_on_followup(self):
        self.go(Fake(big=socket.timeout('timed out')), '11')
        f = Fake(); r = self.go(f, '11')
        self.assertEqual(r['response'], 'ok from qwen3.5:9b')
        self.assertEqual([m for m, k, t, p in f.calls if p], ['qwen3.5:9b'])
    def test_small_gpu_work_is_always_picked_before_27b(self):
        big = dict(model=models.LARGE, agent='11', ts=0)
        small = dict(model=models.MEDIUM, agent='09', ts=0)
        models.waiting[:] = [big, small]
        try: self.assertIs(models.pick(), small)
        finally: models.waiting.clear()
    def test_stays_loaded_when_more_27b_work_is_waiting(self):
        f = Fake()
        models.waiting.append(dict(model=models.LARGE, agent='18', ts=0))
        try:
            with patch.object(models, 'pick', side_effect=lambda: next(t for t in models.waiting if t.get('agent') == '11')): self.go(f)
        finally: models.waiting.clear()
        self.assertEqual(len(f.calls), 1)                                                       # no unload, no reload in between
    def test_9b_fallback_failure_is_reported(self):
        class Both(Fake):
            def __call__(s, path, payload, timeout):
                if 'prompt' in payload: raise HTTPError('u', 400, 'bad', {}, io.BytesIO(b'{"error":"bad request"}'))
                return {}
        with self.assertRaises(HTTPError): self.go(Both())
        self.assertIn('Ollama call failed · qwen3.5:9b', models.events[-1]['msg'])
        self.assertEqual(self.recs[0]['used'], 'qwen3.5:9b')
    def test_not_installed_uses_9b_without_27b_steps(self):
        f = Fake()
        with patch.object(models, 'installed', return_value={models.MEDIUM, models.SMALL}): self.go(f)
        self.assertEqual([m for m, k, t, p in f.calls], ['qwen3.5:9b']); self.assertEqual(self.recs, [])
    def test_small_models_unchanged(self):
        f = Fake()
        with patch.object(models, 'post', f): models.run('qwen3.5:4b', dict(prompt='x'), 'generate', 90, '04')
        self.assertEqual(f.calls, [('qwen3.5:4b', '30m', 90, True)]); self.assertEqual(self.recs, [])

class Page(Base):
    def test_agents_page_shows_each_27b_call_time(self):
        self.go(Fake(), '11'); self.go(Fake(big=socket.timeout('t')), '11')
        with d.db() as c, patch.object(models, 'report', return_value={}):
            dash = agents.dashboard(d, c)
        self.assertEqual(len(dash['largeCalls']), 2)
        a11 = next(a for a in dash['agents'] if a['id'] == '11')
        self.assertEqual((a11['large']['calls'], a11['large']['fallbacks'], a11['large']['lastOutcome']), (2, 1, 'over 600s'))
        self.assertIsNone(next(a for a in dash['agents'] if a['id'] == '06')['large'])
        with d.db() as c: p = office.panel(d, c, '11')
        self.assertEqual(p['large']['calls'], 2)
        js = Path('static/js/legacy.js').read_text(encoding='utf8')
        self.assertIn('largeCallsTable(AG.largeCalls', js); self.assertIn('27B: last', js)
    def test_report_has_limit(self):
        self.assertEqual(models.report()['largeLimit'], 600)
    def test_proposals_use_27b_and_fast_replies_use_9b(self):
        self.assertEqual([r[0] for r in agents.REGISTRY if r[3] == models.LARGE], ['11', '18'])
        self.assertEqual(next(r[3] for r in agents.REGISTRY if r[0] == '09'), models.MEDIUM)

if __name__ == '__main__':
    unittest.main()
