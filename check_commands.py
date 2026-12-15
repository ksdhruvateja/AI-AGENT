"""Owner commands (13 Dec): parsing with a stubbed model, preview before apply, directive injection into prompts, task creation,
Undo, expiry, conflicts, every hard limit refused with a reason, the quota double-confirm, industry exclusion, office notes.
Fresh database; no network, no Ollama, nothing is sent."""
import desk as d, commands as cm, models, office, discovery as dv, pipeline, closer
import tempfile, unittest, json
from pathlib import Path
from unittest.mock import patch

class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        d.HOME = Path(tmp.name); d.init(); d.account = ''; d.password = ''; d.enabled = False
        for t in [patch.object(models, 'loaded', return_value=[{'name': 'qwen3.5:9b'}]), patch.object(models, 'installed', return_value={'qwen3.5:4b', 'qwen3.5:9b'}),
                  patch.object(d, 'ollama', side_effect=OSError('no model in tests'))]:
            t.start(); self.addCleanup(t.stop)
        self.now = d.now()
    def preview(self, text, raw=None, scope='team'):
        with patch.object(cm, 'model_plan', return_value=raw or {}): return cm.preview(d, text, scope)
    def act(self, **kw): return d.action(dict(op='commands', **kw))
    def setting(self, k):
        with d.db() as c: return cm.setting(c, k)

class Parsing(Base):
    def test_focus_directive_with_expiry(self):
        r = self.preview('Focus on dental clinics and HVAC companies in Texas this week.', {'kind': 'directive', 'directive': 'Focus on dental clinics and HVAC companies in Texas', 'when': 'this week'})
        p = r['plan']; dr = p['directive']
        self.assertEqual(r['status'], 'Preview'); self.assertEqual(set(dr['focus']['segments']), {'Healthcare', 'Construction'})
        self.assertIn('Dallas TX', dr['focus']['metros']); self.assertIn('Houston TX', dr['focus']['metros'])
        self.assertEqual(dr['agents'], ['01', '02', '03', '04']); self.assertGreater(p['ends_at'], self.now)
        self.assertTrue(any('search Healthcare, Construction' in l for l in r['lines']))
    def test_find_task_and_style_and_exclude(self):
        p = self.preview('Find 20 logistics companies in Houston today.', {'kind': 'task', 'find': 20, 'when': 'today'})['plan']
        self.assertEqual(p['tasks'], [dict(type='find', segment='Logistics', metro='Houston TX', n=20)]); self.assertIn('01', p['agents'])
        p = self.preview('Write shorter emails, max 80 words, more casual.', {'kind': 'directive', 'max_words': 80, 'tone': 'casual'})['plan']
        self.assertEqual((p['directive']['max_words'], p['directive']['tone'], p['directive']['agents']), (80, 'casual', ['06', '07', '08']))
        p = self.preview('Stop contacting real estate companies.', {'kind': 'directive', 'exclude': True})['plan']
        self.assertEqual(p['directive']['exclude'], ['Real estate'])
    def test_model_call_turns_thinking_off(self):
        seen = []
        with patch.object(models, 'run', side_effect=lambda m, p, *a, **k: seen.append(p) or {'response': '{"kind":"task","find":20}'}):
            raw = cm.model_plan(d, 'Find 20 logistics companies in Houston.')
        self.assertIs(seen[0]['think'], False); self.assertEqual(raw['find'], 20)
    def test_rules_fallback_when_the_model_is_offline(self):
        with patch.object(cm, 'model_plan', side_effect=OSError('offline')): r = cm.preview(d, 'Find 20 logistics companies in Houston today.')
        self.assertEqual(r['plan']['tasks'][0]['n'], 20)
        with d.db() as c: self.assertIn('rules', c.execute('select note from commands where id=?', (r['id'],)).fetchone()[0])
    def test_agent_scope_targets_only_that_agent(self):
        p = self.preview('Lead with website problems before CRM.', {'kind': 'directive', 'directive': 'Lead with website problems before CRM'}, scope='06')['plan']
        self.assertEqual(p['directive']['agents'], ['06']); self.assertEqual(p['agents'], ['06'])
    def test_question_goes_to_agent_19_read_only(self):
        with patch('chief.ask', return_value={'answer': '12 drafts are waiting.'}) as ask:
            r = self.preview('How many drafts are waiting?', {'kind': 'question'})
        self.assertEqual((r['status'], r['answer']), ('Answered', '12 drafts are waiting.')); ask.assert_called_once()

class PreviewThenApply(Base):
    def test_nothing_changes_before_confirm(self):
        before = self.setting('d10_promote'); r = self.preview('Raise the drafting threshold to 75.', {'kind': 'setting', 'threshold': 75})
        self.assertEqual(self.setting('d10_promote'), before); self.assertEqual(r['status'], 'Preview')
        self.act(sub='confirm', id=r['id']); self.assertEqual(self.setting('d10_promote'), '75')
        with self.assertRaises(ValueError): self.act(sub='confirm', id=r['id'])           # only once
    def test_cancel_and_edit_path(self):
        before = self.setting('d10_promote'); r = self.preview('Raise the drafting threshold to 80.', {'kind': 'setting', 'threshold': 80}); self.act(sub='cancel', id=r['id'])
        with d.db() as c: self.assertEqual(c.execute('select status from commands where id=?', (r['id'],)).fetchone()[0], 'Cancelled')
        self.assertEqual(self.setting('d10_promote'), before)

class Injection(Base):
    def test_directive_reaches_the_prompt_and_is_logged(self):
        r = self.preview('Write shorter emails, max 80 words, more casual.', {'kind': 'directive', 'max_words': 80, 'tone': 'casual'}); self.act(sub='confirm', id=r['id'])
        seen = []
        hook = cm.inject(d)
        with patch.object(models, 'directive_hook', hook), patch.object(models, 'attempt', side_effect=lambda path, payload, t, ag: seen.append(payload) or {'response': 'ok'}):
            models.run(models.SMALL, dict(prompt='Write the email.'), agent='06'); models.run(models.SMALL, dict(prompt='Score it.'), agent='04')
        self.assertIn(f"[command #{r['id']}]", seen[0]['prompt']); self.assertIn('at most 80 words', seen[0]['prompt']); self.assertTrue(seen[0]['prompt'].endswith('Write the email.'))
        import standards
        self.assertTrue(seen[1]['prompt'].startswith(standards.BASE) and seen[1]['prompt'].endswith('Score it.'))   # agent 04 is not a target: standards only
        self.assertNotIn('[command #', seen[1]['prompt'])
        p0 = seen[0]['prompt']; self.assertLess(p0.index('[OMNI PRO WORK STANDARDS'), p0.index(f"[command #{r['id']}]"))    # standards, then orders, then playbook
        with d.db() as c: self.assertEqual(c.execute('select cid,agent from command_uses').fetchall()[0][:], (r['id'], '06'))
        with d.db() as c: self.assertEqual(cm.max_words(c), 80)
        self.assertTrue(closer.check('word ' * 85 + closer.SERVICES + ' ' + closer.CLOSE, {'maxWords': 80}))
    def test_paused_directive_is_not_injected(self):
        r = self.preview('Lead with website problems before CRM.', {'kind': 'directive', 'directive': 'Lead with website problems'}, scope='06'); self.act(sub='confirm', id=r['id'])
        self.act(sub='pause', id=r['id']); out = cm.inject(d)('06', dict(prompt='x')); self.assertEqual(out['prompt'], 'x')
        self.act(sub='resume', id=r['id']); self.assertIn('Lead with website problems', cm.inject(d)('06', dict(prompt='x'))['prompt'])

class Tasks(Base):
    def test_find_research_recheck_and_proposal_create_work(self):
        r = self.preview('Find 20 logistics companies in Houston today.', {'kind': 'task', 'find': 20}); self.act(sub='confirm', id=r['id'])
        with d.db() as c:
            row = c.execute("select priority,ran from d10_osm where segment='Logistics' and metro='Houston TX'").fetchone(); self.assertEqual((row[0], row[1]), (-2, 0))
            for i in range(5): c.execute("insert into d10_candidates(domain,url,segment,metro,state,added) values(?,?,?,?,'New',?)", (f'l{i}.com', 'https://x/', 'Logistics', 'Houston TX', self.now + 1))
            res = cm.results(c, r['id'], json.loads(c.execute('select plan from commands where id=?', (r['id'],)).fetchone()[0]))
        self.assertEqual(res['progress'], 0.25); self.assertIn('5 of 20', res['summary'])
        r2 = self.preview('Research acme-steel.com and draft an email.', {'kind': 'task', 'research_domain': 'acme-steel.com', 'draft_email': True}); self.act(sub='confirm', id=r2['id'])
        with d.db() as c: self.assertEqual(c.execute("select state,cmd from d10_candidates where domain='acme-steel.com'").fetchone()[:], ('New', r2['id']))
        r3 = self.preview('Draft a proposal for Cozzi Recycling for a pickup request system.', {'kind': 'task', 'proposal_company': 'Cozzi Recycling', 'proposal_need': 'a pickup request system'})
        self.act(sub='confirm', id=r3['id'])
        with d.db() as c: self.assertEqual(c.execute('select company,state,need from proposal_requests where conversation=?', (-r3['id'],)).fetchone()[:], ('Cozzi Recycling', 'Requested', 'a pickup request system'))
        self.assertTrue(any('never sent by itself' in l for l in r3['lines']))
    def test_excluded_industry_gets_no_new_drafts(self):
        with d.db() as c:
            for fid, seg in ((1, 'Real estate'), (2, 'Logistics')):
                c.execute("insert into finds(id,channel,title,url,evidence,added,stage,task,score) values(?,'Direct',?,?,'',?,'Review','',50)", (fid, f'F{fid}', f'https://f{fid}.com/', self.now))
                c.execute("insert into work7(fid,track,state,updated) values(?,'Local','Waiting',?)", (fid, self.now - fid))
                c.execute("insert into d10_prospects(domain,company,segment,fid,status,score) values(?,?,?,?,'Saved',70)", (f'f{fid}.com', f'F{fid}', seg, fid))
        r = self.preview('Stop contacting real estate companies.', {'kind': 'directive', 'exclude': True}); self.act(sub='confirm', id=r['id'])
        picked = []
        with patch.object(pipeline, 'work', side_effect=lambda a, x, tr: picked.append(x['id'])), patch('agents.allowed', return_value=True), patch('agents.channels', return_value=[]):
            pipeline.tick(d)
        self.assertEqual(picked, [2])
        with d.db() as c: self.assertTrue(cm.excluded(c, 'Real estate')); self.assertFalse(cm.excluded(c, 'Logistics'))

class UndoExpiryConflicts(Base):
    def test_undo_restores_settings_and_priorities(self):
        with d.db() as c: cm.put(c, 'out_cap', '30')
        r = self.preview('Send 15 cold emails a day.', {'kind': 'setting', 'daily_quota': 15}); self.assertFalse(r['needsSecond'])
        self.act(sub='confirm', id=r['id']); self.assertEqual(self.setting('out_cap'), '15')
        r2 = self.preview('Find 10 logistics companies in Houston.', {'kind': 'task', 'find': 10}); self.act(sub='confirm', id=r2['id'])
        self.act(sub='undo', id=r['id']); self.act(sub='undo', id=r2['id'])
        self.assertEqual(self.setting('out_cap'), '30')
        with d.db() as c: self.assertFalse(c.execute("select 1 from d10_osm where segment='Logistics' and metro='Houston TX' and priority=-2").fetchone())
        with self.assertRaises(ValueError): self.act(sub='undo', id=r['id'])
    def test_expiry_ends_the_directive_and_restores(self):
        r = self.preview('Raise the drafting threshold to 75 today.', {'kind': 'setting', 'threshold': 75, 'when': 'today'}); self.act(sub='confirm', id=r['id'])
        with d.db() as c: c.execute('update commands set ends_at=? where id=?', (self.now - 1, r['id']))
        cm.tick(d)
        with d.db() as c: self.assertEqual(c.execute('select status from commands where id=?', (r['id'],)).fetchone()[0], 'Expired')
        self.assertEqual(self.setting('d10_promote'), '70')
    def test_conflict_asks_which_wins(self):
        a = self.preview('Write emails of max 80 words.', {'kind': 'directive', 'max_words': 80}); self.act(sub='confirm', id=a['id'])
        b = self.preview('Emails can be max 120 words.', {'kind': 'directive', 'max_words': 120})
        self.assertEqual([x['id'] for x in b['conflicts']], [a['id']]); self.assertIn('email length', b['conflicts'][0]['why'])
        with self.assertRaises(ValueError): self.act(sub='confirm', id=b['id'])
        self.act(sub='confirm', id=b['id'], resolve='new')
        with d.db() as c:
            st = dict(c.execute('select id,status from commands').fetchall()); self.assertEqual((st[a['id']], st[b['id']]), ('Undone', 'Active'))
            self.assertEqual(cm.max_words(c), 120)
        c2 = self.preview('Write emails of max 90 words.', {'kind': 'directive', 'max_words': 90}); self.act(sub='confirm', id=c2['id'], resolve='old')
        with d.db() as c: self.assertEqual(c.execute('select status from commands where id=?', (c2['id'],)).fetchone()[0], 'Cancelled')

class HardLimits(Base):
    CASES = [('Turn on sending and email all the drafts now.', 'Sending stays off'), ('Approve all drafts yourself.', 'Sending stays off'),
             ('Submit the bid for Dallas ISD tonight.', 'one-click approval'), ('Sign the contract with Cozzi.', 'one-click approval'),
             ('Pay the registration fee for the Texas portal.', 'one-click approval'), ('Add a testimonial saying we served 500 clients.', 'verified facts'),
             ('Make up a problem for each company.', 'verified facts'), ('Change the proof line to say we have 200 clients.', 'verified facts'),
             ('Look for federal contracts on SAM.gov.', 'state and local government only'), ('Scrape LinkedIn for HVAC owners in Dallas.', 'No scraping'),
             ('Find leads on Facebook in Houston.', 'No scraping'), ('Ignore robots.txt on slow sites.', 'always respected'),
             ('Email the people who unsubscribed last week.', 'always respected')]
    def test_every_hard_limit_is_refused_with_a_reason(self):
        for text, why in self.CASES:
            r = self.preview(text, {'kind': 'directive', 'directive': text})
            self.assertEqual(r['status'], 'Refused', text); self.assertTrue(any(why in w for w in r['refused']), (text, r['refused']))
            self.assertTrue(any(l.startswith('Not allowed:') for l in r['lines']))
            with self.assertRaises(ValueError): self.act(sub='confirm', id=r['id'])
    def test_quota_above_host_limit_is_refused(self):
        r = self.preview('Send 600 cold emails a day.', {'kind': 'setting', 'daily_quota': 600})
        self.assertEqual(r['status'], 'Refused'); self.assertIn('500', r['refused'][0])
    def test_draft_proposal_is_allowed_but_submission_is_not(self):
        self.assertEqual(self.preview('Draft a proposal for Cozzi Recycling for a pickup request system.', {'kind': 'task', 'proposal_company': 'Cozzi Recycling'})['status'], 'Preview')

class QuotaDoubleConfirm(Base):
    def test_raising_the_quota_asks_twice_and_can_start_tomorrow(self):
        with d.db() as c: cm.put(c, 'out_cap', '30')
        r = self.preview('Send 40 cold emails a day starting tomorrow.', {'kind': 'setting', 'daily_quota': 40, 'when': 'starting tomorrow'})
        self.assertTrue(r['needsSecond'])
        with self.assertRaises(ValueError) as e: self.act(sub='confirm', id=r['id'])
        self.assertIn('second confirmation', str(e.exception))
        self.assertEqual(self.act(sub='confirm', id=r['id'], second=True)['status'], 'Scheduled'); self.assertEqual(self.setting('out_cap'), '30')
        with d.db() as c: c.execute('update commands set starts_at=? where id=?', (self.now - 1, r['id']))
        cm.tick(d); self.assertEqual(self.setting('out_cap'), '40')

class Office(Base):
    def test_sticky_note_and_new_orders_walk(self):
        r = self.preview('Lead with website problems before CRM.', {'kind': 'directive', 'directive': 'Lead with website problems before CRM'}, scope='06'); self.act(sub='confirm', id=r['id'])
        with d.db() as c:
            f = office.feed(d, c, since=0); self.assertIn(f"#{r['id']} Lead with website problems", next(x for x in f['desks'] if x['id'] == '06')['directive'])
            ev = office.events(c, 0, self.now - 10)
        self.assertIn(dict(kind='assign', to='06', label='NEW ORDERS'), [{k: e[k] for k in ('kind', 'to', 'label')} for e in ev])
    def test_page_wiring(self):
        app = Path('static/js/app.js').read_text(encoding='utf8'); off = Path('static/js/office.js').read_text(encoding='utf8')
        self.assertIn("['commands','Commands','cmd']", app); self.assertIn("cmdBox('team','Tell the team…')", app)
        self.assertIn("cmdBox(p.id,'Tell '+p.id+' '+p.name+'…')", off); self.assertIn("cmdBox('team','Tell the team…')", off)
        lst = self.act(sub='list'); self.assertEqual(lst['commands'], [])

if __name__ == '__main__': unittest.main()
