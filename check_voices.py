"""Voice Library tests (owner 13 Dec). Fresh database; the voice worker is replaced by a fake that writes real WAV files,
so no model runs here. Covers: library size and licences, same 10-second sample, presets and tuning, defaults per company +
platform + video type, agent suggestions need the owner, no cloning without written permission and approval, the GPU hand-off
(Ollama unloaded while voice models run), Agent 25's audio and script checks, and the audio route whitelist."""
import desk as d, marketing as mk, voices as vo, models, agents
import tempfile, unittest, json, base64, wave, array, math, re
from pathlib import Path
from unittest.mock import patch

PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAIAAAD91JpzAAAAFklEQVR4nGNgYGD4z8DAwMDAwMDAAAANAAH/2Dp6NwAAAABJRU5ErkJggg==')

def tone(path, seconds=10.5, sr=24000, amp=0.2, gaps=(), pop_at=None, clip=False):
    """Speech-like test signal: a 180 Hz tone with syllable envelope; optional silent gaps, a pop or clipping."""
    n = int(seconds * sr); a = array.array('h')
    for i in range(n):
        t = i / sr; env = 0.55 + 0.45 * math.sin(2 * math.pi * 3 * t)
        v = amp * env * math.sin(2 * math.pi * 180 * t) if not any(g0 <= t < g1 for g0, g1 in gaps) else 0.0
        if clip: v *= 6
        if t > seconds - 0.3: v = 0.0                       # ends in silence, like real speech
        a.append(int(max(-1, min(1, v)) * 32767))
    if pop_at is not None: k = int(pop_at * sr); a[k] = 20000; a[k + 1] = -18000
    with wave.open(str(path), 'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(a.tobytes())

def fake_worker(jobs, timeout=0):
    out = []
    for j in jobs:
        if j['op'] == 'tts': Path(j['out']).parent.mkdir(parents=True, exist_ok=True); tone(j['out'], 2.0); out.append(dict(out=j['out'], ok=True))
        else: out.append(dict(out=j['out'], ok=True, f0=230.0, spread=3.5))
    return out

class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        d.HOME = Path(tmp.name); d.init(); d.account = ''; d.password = ''; d.enabled = False
        self.unloaded = []
        for t in [patch.object(models, 'loaded', return_value=[dict(name='qwen3.5:9b', vram_gb=7.0, expires='')]),
                  patch.object(models, 'installed', return_value={'qwen3.5:4b', 'qwen3.5:9b'}),
                  patch.object(models, 'unload', side_effect=lambda m: self.unloaded.append(m)),
                  patch.object(d, 'ollama', side_effect=OSError('no model in tests')), patch.object(vo, 'run_worker', side_effect=fake_worker),
                  patch.object(vo, '_ffmpeg', return_value='')]:
            t.start(); self.addCleanup(t.stop)
    def act(self, **kw): return d.action(dict(op='voices', **kw))
    def company(self):
        cid = d.action(dict(op='marketing', sub='save', profile=dict(name='OmniDesk', website='example.invalid', industry='Software',
                       services='Custom software, CRM integration', audience='Businesses', voice='Professional', platforms=['instagram', 'youtube', 'linkedin']))).get('id')
        d.action(dict(op='marketing', sub='asset', company=cid, kind='logo', name='logo.png', data=base64.b64encode(PNG).decode()))
        d.action(dict(op='marketing', sub='approve_company', company=cid)); return cid

class Library(Base):
    def test_at_least_20_female_and_4_to_5_male_main_voices(self):
        v = self.act(sub='view'); main = [x for x in v['voices'] if not x['backup']]
        self.assertGreaterEqual(sum(x['gender'] == 'female' for x in v['voices']), 20)
        self.assertGreaterEqual(sum(x['gender'] == 'female' for x in main), 20)
        self.assertIn(sum(x['gender'] == 'male' for x in main), (4, 5))
        for x in v['voices']:
            self.assertTrue(x['name'] and x['tags'] and x['license'], x['key'])
        self.assertTrue(all(t in v['tags'] for t in ['warm', 'sweet', 'enthusiastic', 'calm', 'professional', 'young-sounding', 'mature', 'American', 'British']))

    def test_only_commercially_licensed_voices(self):
        banned = ('lessac', 'ryan', 'hfc_', 'amy', 'alan', 'semaine', 'southern_english', 'libritts_r', 'arctic', 'bryce', 'kusal', 'jenny')
        for x in vo.CATALOG + [dict(model=m) for m in vo.MULTI]:
            self.assertFalse(any(b in x['model'] for b in banned), x['model'])
        for x in vo.CATALOG:
            self.assertRegex(x['license'], r'Apache-2\.0|MIT|CC0|Public domain|CC BY 4\.0', x['key'])

    def test_same_sample_for_every_preview_about_10_seconds(self):
        self.act(sub='view'); calls = []
        with patch.object(vo, 'run_worker', side_effect=lambda jobs, timeout=0: calls.extend(jobs) or fake_worker(jobs)):
            vo.render(d, [dict(key=k, text=vo.SAMPLE, out=str(vo.preview_path(d, k))) for k in ('k-af_heart', 'c-bella', 'p-kristin')])
        texts = {j['text'] for j in calls if j['out'].endswith('.raw.wav')}
        self.assertEqual(texts, {vo.SAMPLE}); self.assertTrue(24 <= len(vo.SAMPLE.split()) <= 32)   # about 10 s at a natural pace
        cb = [j for j in calls if j['engine'] == 'chatterbox'][0]; self.assertTrue(cb['ref'].endswith('k-af_bella.wav'), 'expressive voice styled on a built-in voice')

    def test_tags_favourites_and_tuning_limits(self):
        self.act(sub='view')
        self.assertEqual(self.act(sub='tags', voice='k-af_bella', tags=['sweet', 'enthusiastic', 'American', 'sweet']), ['sweet', 'enthusiastic', 'American'])
        with self.assertRaises(Exception): self.act(sub='tags', voice='k-af_bella', tags=['<script>'])
        self.act(sub='favorite', voice='k-af_bella', on=True)
        b = [x for x in self.act(sub='view')['voices'] if x['key'] == 'k-af_bella'][0]
        self.assertTrue(b['favorite']); self.assertEqual(b['tags'][0], 'sweet')
        pid = self.act(sub='preset', name='Bright Host 2', voice='k-af_bella', speed=3, energy=0.9, pitch=-9)['id']
        p = [x for x in self.act(sub='view')['presets'] if x['id'] == pid][0]
        self.assertEqual((p['speed'], p['energy'], p['pitch']), (1.35, 0.5, -4.0))        # Kokoro has no energy control
        pid2 = self.act(sub='preset', name='Warm Explainer 2', voice='c-heart', speed=0.95, energy=0.8, pitch=1)['id']
        self.assertEqual([x for x in self.act(sub='view')['presets'] if x['id'] == pid2][0]['energy'], 0.8)
        self.assertEqual({p['name'] for p in self.act(sub='view')['presets'] if p['starter']}, {'Bright Host', 'Warm Explainer'})

class Analysis(Base):
    def test_documented_gender_wins_over_the_pitch_estimate(self):
        self.act(sub='view')
        with d.db() as c:
            for k in ('am_michael', 'af_kore'): vo.set_meta(c, 'k-' + k, preview=1)
        with patch.object(vo, 'run_worker', side_effect=lambda jobs, timeout=0: [dict(out=j['out'], ok=True, f0=143.0, spread=3.0) for j in jobs]):
            vo.analyse_job(d)
        v = {x['key']: x for x in self.act(sub='view')['voices']}
        self.assertEqual((v['k-af_kore']['gender'], v['k-af_kore']['gender_est']), ('female', ''))     # a low female voice stays female
        self.assertIn('mature', v['k-af_kore']['auto_tags']); self.assertNotIn('mature', v['k-am_michael']['auto_tags'])

class Defaults(Base):
    def test_default_per_company_platform_kind_and_suggestions_need_owner(self):
        cid = self.company(); pid = self.act(sub='view')['presets'][0]['id']
        self.act(sub='default', company=cid, platform='instagram', kind='Reels', preset=pid)
        with self.assertRaises(Exception): self.act(sub='default', company=cid, platform='instagram', kind='Podcasts', preset=pid)
        with d.db() as c:
            with self.assertRaises(ValueError): vo.set_default(c, cid, 'youtube', 'Tutorials', pid, actor='agent 28')
        self.assertEqual(self.act(sub='view')['defaults'][cid]['instagram|Reels'], pid)
        with d.db() as c:
            iid = c.execute("insert into content(company_id,platform,ctype,caption,media,hashtags,cta,scheduled,status) values(?,?,?,?,?,?,?,?,?)",
                            (cid, 'youtube', 'video', 'Tutorial', '[]', '', '', 0, 'DRAFT')).lastrowid
            x = c.execute('select * from content where id=?', (iid,)).fetchone()
            self.assertIsNone(vo.approved_voice(c, x), 'no YouTube default yet')
            sid = vo.suggest(c, cid, iid, pid, reason='Friendly tutorial tone', agent='28')
            self.assertIsNone(vo.approved_voice(c, c.execute('select * from content where id=?', (iid,)).fetchone()), 'a suggestion alone is not approval')
            with self.assertRaises(ValueError): vo.decide_suggestion(c, sid, 'approve', actor='agent 25')
        self.act(sub='decide', id=sid, decision='approve')
        with d.db() as c: self.assertEqual(vo.approved_voice(c, c.execute('select * from content where id=?', (iid,)).fetchone()), f'preset:{pid}')

class Consent(Base):
    def test_no_cloning_without_written_permission_and_approval(self):
        rec = base64.b64encode(b'RIFF' + b'\0' * 30000).decode(); perm = base64.b64encode(b'%PDF' + b'\0' * 2000).decode()
        with self.assertRaises(Exception): self.act(sub='consent', label='Maya', speaker='Maya R', statement='ok', audio_name='m.wav', audio=rec, perm_name='p.pdf', perm=perm)
        with self.assertRaises(Exception): self.act(sub='consent', label='Maya', speaker='Maya R', statement='I give permission to create a synthetic voice from my recording.', audio_name='m.wav', audio=rec, perm_name='', perm='')
        cid = self.act(sub='consent', label='Maya', speaker='Maya R', statement='I give OmniDesk permission to create a synthetic voice from my recording.',
                       audio_name='m.wav', audio=rec, perm_name='p.pdf', perm=perm)['id']
        self.assertFalse(any(x['key'] == f'consent-{cid}' for x in self.act(sub='view')['voices']), 'not usable before approval')
        self.act(sub='consent_decide', id=cid, decision='approve')
        self.assertTrue(any(x['key'] == f'consent-{cid}' for x in self.act(sub='view')['voices']))
        self.act(sub='consent_decide', id=cid, decision='revoke')
        with d.db() as c:
            with self.assertRaises(ValueError): vo.voice(c, f'consent-{cid}')
        self.assertFalse(any(x['key'] == f'consent-{cid}' for x in self.act(sub='view')['voices']))
        # Chatterbox references are only built-in voices or approved consent recordings
        for x in vo.CATALOG:
            if x['engine'] == 'chatterbox': self.assertTrue(x['ref'] is None or x['ref'].startswith('k-'), x['key'])

class Gpu(Base):
    def test_ollama_unloaded_and_blocked_while_voice_models_run(self):
        seen = {}
        def worker(jobs, timeout=0):
            seen['busy'] = models.busy is not None and models.media is not None; seen['unloaded'] = list(self.unloaded); return fake_worker(jobs)
        with patch.object(vo, 'run_worker', side_effect=worker):
            r = vo.render(d, [dict(key='k-af_heart', text='Hello there!', out=str(Path(d.HOME) / 'x.wav'))])
        self.assertTrue(r[0]['ok']); self.assertEqual(seen['unloaded'], ['qwen3.5:9b']); self.assertTrue(seen['busy'])
        self.assertIsNone(models.busy); self.assertIsNone(models.media)               # released afterwards
        self.assertNotIn('import torch', open('voices.py', encoding='utf8').read())     # models run only in the separate media process

class Agent25Checks(Base):
    def test_audio_check_finds_pops_clipping_silence_and_volume(self):
        p = Path(d.HOME)
        tone(p / 'ok.wav'); tone(p / 'pop.wav', gaps=[(2.0, 2.4)], pop_at=2.2); tone(p / 'clip.wav', clip=True)
        tone(p / 'gap.wav', gaps=[(4.0, 6.5)]); tone(p / 'quiet.wav', amp=0.004)
        s = vo.SAMPLE
        bad = lambda f: [k['label'] for k in vo.audio_check(p / f, s, 'OmniDesk') if not k['ok']]
        self.assertEqual(bad('ok.wav'), [])
        self.assertTrue(any('pops' in b for b in bad('pop.wav')))
        self.assertTrue(any('clipping' in b for b in bad('clip.wav')))
        self.assertTrue(any('silences' in b for b in bad('gap.wav')))
        self.assertTrue(any('Volume' in b for b in bad('quiet.wav')))
        self.assertTrue(any('Company name missing' in k['label'] and not k['ok'] for k in vo.audio_check(p / 'ok.wav', 'Hello there, friend!', 'OmniDesk')))

    def test_script_check_wants_spoken_style(self):
        self.assertEqual(vo.script_check(vo.SAMPLE), [])
        long = 'Our organization provides comprehensive enterprise software development services and integration solutions for a broad range of customers across many industries in the region.'
        p = vo.script_check(long + ' Visit https://example.invalid #software')
        self.assertTrue(any('long' in x for x in p) and any('address' in x for x in p) and any('Symbols' in x for x in p) and any('contractions' in x.lower() or 'enthusiasm' in x for x in p))

    def test_manager_review_checks_voiceover_and_voice_approval(self):
        cid = self.company(); pid = self.act(sub='view')['presets'][0]['id']
        tone(Path(d.HOME) / 'vo.wav', gaps=[(5, 7.5)])
        with d.db() as c:
            aid = mk.add_asset(d, c, cid, 'voiceover', 'vo.wav', (Path(d.HOME) / 'vo.wav').read_bytes())
            c.execute("update agents set build='Built' where id='22'")
            iid = mk.submit(c, '22', cid, 'instagram', dict(ctype='reel', caption=vo.SAMPLE, media=[aid], hashtags='#software'))
        with d.db() as c:
            mk.manager_review(d, c, cid, iid)
            x = c.execute('select * from content where id=?', (iid,)).fetchone(); checks = json.loads(x['checks'])
        labels = {k['label']: k['ok'] for k in checks}
        self.assertFalse(labels['Voice approved by the owner (default for this platform or an approved suggestion)'])
        self.assertTrue(any(l.startswith('Voiceover: No long silences') and not ok for l, ok in labels.items()))
        self.assertEqual(x['status'], 'MODIFICATIONS_REQUIRED')

class Route(Base):
    def test_audio_route_serves_only_voice_files(self):
        self.act(sub='view'); vo.preview_path(d, 'k-af_heart').write_bytes(b'RIFF')
        self.assertIsNotNone(vo.audio_file(d, 'k-af_heart.wav'))
        for bad in ('../desk.sqlite', 'k-af_heart.wav/../../x', '..%2fdesk.sqlite', 'desk.sqlite', 'k-AF.wav', 'consent-1/recording.wav'):
            self.assertIsNone(vo.audio_file(d, bad), bad)

if __name__ == '__main__':
    unittest.main()
