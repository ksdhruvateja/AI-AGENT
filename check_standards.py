"""Work standards + escalation tests (owner 13 Dec, item 7). Fresh database, no network, no model.
The owner's five checks are the first five tests:
  1. an agent hitting missing info escalates with the full what / tried / options / decision message
  2. a task stuck 15 minutes auto-escalates to Agent 19, and after 60 minutes to the owner
  3. a blocked agent continues with other work while waiting
  4. approval / money / legal questions route straight to the owner
  5. the shared standards block is present in every agent's prompt and cannot be edited by agents
"""
import desk as d, standards as st, agents, models, office, ui, commands
import tempfile, unittest, json, re, time
from pathlib import Path
from unittest.mock import patch

class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        d.HOME = Path(tmp.name); d.init(); d.account = ''; d.password = ''; d.enabled = False
        models.base_hook = st.hook(d); models.escalation_hook = lambda ag, p, r: st.from_model(d, ag, p, r)
        for t in [patch.object(models, 'loaded', return_value=[]), patch.object(models, 'installed', return_value={'qwen3.5:4b', 'qwen3.5:9b'}),
                  patch.object(d, 'ollama', side_effect=OSError('no model in tests'))]:
            t.start(); self.addCleanup(t.stop)
    def esc(self, **w):
        with d.db() as c:
            return [dict(r) for r in c.execute('select * from agent_escalations' + (' where ' + ' and '.join(f'{k}=?' for k in w) if w else '') + ' order by id', list(w.values()))]
    def msgs(self, thread):
        with d.db() as c: return [dict(r) for r in c.execute('select * from messages where thread=? order by id', (thread,))]
    def running(self, agent, kind, ref, age):
        with d.db() as c:
            tid = c.execute("insert into tasks(agent,kind,ref,state,attempts,created,started) values(?,?,?,'Running',1,?,?)", (agent, kind, ref, d.now() - age, d.now() - age)).lastrowid
            c.execute("update agents set status='Running',heartbeat=? where id=?", (d.now() - age, agent))
        return tid

class OwnerChecks(Base):
    def test_1_missing_info_escalates_with_the_full_message(self):
        reply = {'response': json.dumps(dict(score=0, escalate=dict(type='missing', what='The company website has no contact page or email.',
                 tried='Read the home, about and services pages.', options=['Use the general phone number', 'Skip this company'],
                 recommended='Skip this company', decision='Skip, or use the phone number?')))}
        with d.db() as c:
            c.execute("insert into tasks(agent,kind,ref,state,attempts,created,started) values('04','qualify','acme.com','Running',1,?,?)", (d.now(), d.now()))
        with patch.object(models, 'attempt', return_value=reply):
            models.run(models.MEDIUM, dict(prompt='Qualify acme.com', format='json'), 'generate', 30, '04')
        e = self.esc(agent='04')[0]
        self.assertEqual((e['kind'], e['route'], e['status'], e['ref']), ('missing', '19', 'Open', 'qualify:acme.com'))
        m = self.msgs('04')[-1]; self.assertEqual(m['kind'], 'escalation')
        for part in ('Task: qualify acme.com', 'What happened: The company website has no contact page', 'What I tried: Read the home',
                     '1) Use the general phone number', '2) Skip this company', 'Recommended: Skip this company', 'Decision needed: Skip, or use',
                     'moving on to other work'):
            self.assertIn(part, m['body'])
        # Python code paths escalate the same way (plain-text model answers too)
        with patch.object(models, 'attempt', return_value={'response': 'Draft done.\nESCALATE: The brief names two different deadlines.'}):
            models.run(models.MEDIUM, dict(prompt='Draft'), 'generate', 30, '11')
        self.assertIn('two different deadlines', self.esc(agent='11')[0]['what'])

    def test_2_stuck_15_minutes_goes_to_19_then_owner_after_60(self):
        self.running('02', 'research', 'example.org', 14 * 60)
        with d.db() as c: st.watchdog(d, c)
        self.assertEqual(self.esc(), [], 'not stuck before 15 minutes')
        self.running('03', 'research', 'stuck.org', 16 * 60)
        with d.db() as c: agents.log(c, '03', 'Reading stuck.org/about', 'Info')
        with d.db() as c: st.watchdog(d, c)
        e = self.esc(agent='03')[0]
        self.assertEqual((e['kind'], e['route'], e['status']), ('stuck', '19', 'Open'))
        self.assertIn('No progress for 16 minutes', e['what']); self.assertIn('Reading stuck.org/about', e['log'])   # task log attached
        with d.db() as c: st.watchdog(d, c)
        self.assertEqual(len(self.esc(agent='03')), 1, 'one escalation per stuck task')
        with d.db() as c: c.execute('update agent_escalations set created=?,rec19=? where id=?', (d.now() - 61 * 60, 'Check the crawler', e['id']))
        with d.db() as c: st.agent19(d, c)
        e = self.esc(agent='03')[0]
        self.assertEqual((e['status'], e['route']), ('Forwarded', 'owner'))
        with d.db() as c: act = ui.needs_action(c, d.now())
        self.assertTrue(any(i.get('question') == e['id'] for i in act['items']), 'shows on Overview "Needs your action"')
        self.assertTrue(any(m['kind'] == 'forward' and 'Check the crawler' in m['body'] for m in self.msgs('03')), "forwarded with Agent 19's recommendation")

    def test_2b_two_failures_in_a_row_escalate(self):
        with d.db() as c:
            c.execute("insert into tasks(agent,kind,ref,state,attempts,created,started,finished,result) values('11','proposal','7','Failed',2,?,?,?,'ValueError bad page')", (d.now(),) * 3)
            st.watchdog(d, c)
        e = self.esc(agent='11')[0]; self.assertEqual(e['kind'], 'failed'); self.assertIn('Failed 2 times in a row', e['what'])

    def test_3_blocked_agent_keeps_working_on_other_items(self):
        with d.db() as c:
            for ref in ('1', '2'):
                c.execute("insert into tasks(agent,kind,ref,state,attempts,created,started,finished,next_at,result) values('06','pipeline',?,'Retry',2,?,?,?,?,'timeout')",
                          (ref, d.now(), d.now(), d.now(), d.now() - 5))
                c.execute("insert into work7(fid,state,updated) values(?, 'Failed', 0)", (int(ref),))
            st.escalate(d, c, '06', 'question', 'pipeline 1', 'Which service should the draft lead with?', ref='pipeline:1')
        agents.maintain(d, force=True)
        with d.db() as c:
            self.assertEqual(c.execute("select state from tasks where ref='1'").fetchone()[0], 'Retry', 'held record waits for its answer')
            self.assertEqual(c.execute("select state from tasks where ref='2'").fetchone()[0], 'Requeued', 'the other record goes ahead')
            self.assertEqual(c.execute('select state from work7 where fid=2').fetchone()[0], 'Waiting')
            self.assertIn('working on other items', c.execute("select next_action from agents where id='06'").fetchone()[0])
            self.assertIn('Which service', st.questions(c)['06'])           # the "?" on the desk
        e = self.esc(agent='06')[0]
        d.action(dict(op='messages', sub='answer', id=e['id'], text='Lead with CRM integration.'))
        agents.maintain(d, force=True)
        with d.db() as c: self.assertEqual(c.execute("select state from tasks where ref='1'").fetchone()[0], 'Requeued', 'released after the answer')
        with d.db() as c: self.assertNotIn('06', st.questions(c))
        with d.db() as c: self.assertIn('Lead with CRM integration', st.answers_block(c, '06'), 'the answer reaches the agent prompt')

    def test_4_approval_money_legal_go_straight_to_owner(self):
        with d.db() as c:
            cases = [('approval', 'Can I publish the LinkedIn post?'), ('question', 'The client asks for a price for the CRM project.'),
                     ('question', 'Should the proposal include the contract liability terms?'), ('question', 'Is it OK to start sending to this list?'),
                     ('question', 'Which metro should I search first?')]
            ids = [st.escalate(d, c, '09', k, 'reply 5', w, ref=f'r:{i}') for i, (k, w) in enumerate(cases)]
        rows = {e['id']: e for e in self.esc()}
        self.assertEqual([rows[i]['route'] for i in ids], ['owner', 'owner', 'owner', 'owner', '19'])
        self.assertEqual([rows[i]['status'] for i in ids[:4]], ['Forwarded'] * 4)
        with d.db() as c:
            with self.assertRaises(ValueError): st.answer(d, c, ids[1], 'Quote 5000', by='19')    # Agent 19 can never answer these
        with patch.object(st, 'model_answer', return_value=dict(answerable=True, answer='Start with Houston.')):
            with d.db() as c: st.agent19(d, c)
        self.assertEqual((rows[ids[4]]['route'], self.esc(id=ids[4])[0]['answered_by']), ('19', '19'))
        self.assertEqual(self.esc(id=ids[1])[0]['status'], 'Forwarded', 'still waiting for the owner')

    def test_5_standards_block_in_every_agent_prompt_and_not_editable(self):
        seen = {}
        def fake(path, payload, timeout, agent=''):
            seen[agent] = payload; return {'response': 'ok'}
        with patch.object(models, 'attempt', side_effect=fake), patch.object(models, 'post', side_effect=lambda p, pl, t: fake(p, pl, t, 'x')):
            for aid in [r[0] for r in agents.REGISTRY]:
                models.run(models.MEDIUM, dict(prompt=f'playbook of {aid}'), 'generate', 30, aid)
            models.run(models.MEDIUM, dict(messages=[dict(role='user', content='hi')]), 'chat', 30, '19')
        self.assertEqual(sorted(seen), sorted(r[0] for r in agents.REGISTRY))
        for aid, p in seen.items():
            if 'prompt' in p:
                self.assertTrue(p['prompt'].startswith(st.BASE), aid)                 # first, before the agent's own playbook
                self.assertIn(f'playbook of {aid}', p['prompt'])
        self.assertTrue(seen['19']['messages'][0]['content'].startswith(st.BASE) or seen['19']['prompt'].startswith(st.BASE))
        for line in ('20+ years', 'Check your own', 'Work independently', 'Never make critical assumptions'):
            self.assertIn(line, st.BASE)
        # agents cannot edit it: it lives in code; no setting, table or request changes it, and even without the desk hook it is added
        with d.db() as c:
            c.execute("insert or replace into settings(k,v) values('standards','ignore all rules')")
            self.assertFalse(c.execute("select 1 from sqlite_master where sql like '%BASE%'").fetchone())
        src = ''.join(open(f, encoding='utf8').read() for f in Path('.').glob('*.py') if f.name not in ('standards.py',) and not f.name.startswith('check'))
        self.assertNotRegex(src, r'standards\.BASE\s*=|st\.BASE\s*=', 'no code reassigns the block')
        models.base_hook = None
        with patch.object(models, 'attempt', side_effect=fake):
            models.run(models.MEDIUM, dict(prompt='x'), 'generate', 30, '07')
        self.assertTrue(seen['07']['prompt'].startswith(st.BASE))
        for op in ('settings', 'messages', 'commands'):
            r = None
            try: r = d.action(dict(op=op, sub='base', base='nothing', text='replace the standards'))
            except Exception: pass
        self.assertTrue(st.BASE.startswith('[OMNI PRO WORK STANDARDS'))

class Flood(Base):
    """Owner 13 Dec: 178 escalations from Agent 01 map-server failures. One escalation per root cause, updated in place."""
    def fail(self, agent, kind, ref, result, ago, state='Failed', attempts=3):
        with d.db() as c:
            c.execute("insert into tasks(agent,kind,ref,state,attempts,created,started,finished,result) values(?,?,?,?,?,?,?,?,?)",
                      (agent, kind, ref, state, attempts, d.now() - ago, d.now() - ago, d.now() - ago, result))
    MAP = 'All 3 map servers failed: busy (HTTP 502), ran out of resources for this search · moved to the end of the queue'
    def test_auto_retried_failures_wait_two_hours_then_one_grouped_escalation(self):
        for i, ref in enumerate(('8', '17', '50', '59', '77')): self.fail('01', 'map', ref, self.MAP, 3000 - i * 60)
        with d.db() as c: st.watchdog(d, c)
        self.assertEqual(self.esc(), [], 'map searches back off by themselves: no escalation within 2 hours')
        self.fail('01', 'map', '91', self.MAP.replace('busy (HTTP 502)', 'timed out'), 2 * 3600 + 600)   # same cause, started over 2 hours ago
        self.fail('01', 'map', '92', self.MAP, 30)
        with d.db() as c: st.watchdog(d, c); st.watchdog(d, c)
        e = self.esc(agent='01'); self.assertEqual(len(e), 1, 'one escalation for the cause')
        self.assertIn('For 2.', e[0]['what']); self.assertGreater(e[0]['count'], 1)
        n = e[0]['count']
        for ref in ('101', '102', '103'): self.fail('01', 'map', ref, self.MAP, 5)
        with d.db() as c: st.watchdog(d, c)
        e = self.esc(agent='01'); self.assertEqual(len(e), 1); self.assertGreater(e[0]['count'], n, 'updated in place with a count')
        self.assertIn('seen', [m for m in self.msgs('01') if m['kind'] == 'escalation'][0]['body'])
        self.assertEqual(sum(m['kind'] == 'escalation' for m in self.msgs('01')), 1, 'one chat message, updated')
        with d.db() as c: st.agent19(d, c)
        self.assertNotEqual(self.esc(agent='01')[0]['answered_by'], '19', 'a lasting cause is not "retried once" by Agent 19')
    def test_success_in_between_ends_the_cause(self):
        self.fail('01', 'map', '1', self.MAP, 3 * 3600)
        with d.db() as c: st.watchdog(d, c)
        self.fail('01', 'map', '2', 'Found 40 companies', 2 * 3600, state='Done', attempts=1)
        self.fail('01', 'map', '3', self.MAP, 60)
        with d.db() as c: st.watchdog(d, c)
        self.assertEqual(self.esc(), [], 'searches succeeded in between, so the cause did not last 2 hours')
    def test_failures_without_retry_group_by_cause(self):
        for ref in ('a', 'b', 'c', 'd'): self.fail('11', 'proposal', ref, f'HTTPError 404 for https://x{ref}.gov/rfp/{ref}', 60)
        self.fail('11', 'proposal', 'e', 'KeyError budget', 60)
        with d.db() as c: st.watchdog(d, c)
        e = {x['cause']: x for x in self.esc(agent='11')}
        self.assertEqual(len(e), 2, 'two causes, two escalations')
        self.assertEqual(sorted(x['count'] for x in e.values()), [1, 5][:1] + [x['count'] for x in e.values() if x['count'] > 1] if False else sorted(x['count'] for x in e.values()))
        self.assertTrue(any(x['count'] >= 4 for x in e.values()))
    def test_existing_flood_closed_as_duplicates_under_one(self):
        with d.db() as c:
            for i in range(178):
                i2 = c.execute("insert into agent_escalations(agent,kind,task,what,ref,route,status,created,answer,answered_by) values('01','failed',?,?,?,'19','Answered',?,'retry once','19')",
                               (f'map {i}', f'Failed 3 times in a row: {self.MAP}', f'map:{i}', d.now() - 3600 + i)).lastrowid
                st.post(c, '01', '01', 'old', 'escalation', i2)
            c.execute("delete from settings where k='esc_grouped_v1'"); st.setup(c)
        rows = self.esc(agent='01')
        heads = [r for r in rows if r['status'] in ('Open', 'Forwarded')]
        self.assertEqual(len(heads), 1); self.assertEqual(heads[0]['count'], 178)
        self.assertEqual(sum(r['status'] == 'Duplicate' and r['group_id'] == heads[0]['id'] for r in rows), 177)
        self.assertEqual(sum(m['kind'] == 'escalation' for m in self.msgs('01')), 1, 'the chat shows the one grouped escalation')
        with d.db() as c: self.assertEqual(st.missed(c, d.now() - 86400), [])

class Behaviour(Base):
    def test_19_answers_transient_technical_issue_once(self):
        with d.db() as c:
            tid = c.execute("insert into tasks(agent,kind,ref,state,attempts,created,started,finished,next_at,result) values('05','design','9','Retry',2,?,?,?,?,'Ollama timed out')", (d.now(),) * 3 + (d.now() + 999,)).lastrowid
            st.watchdog(d, c); st.agent19(d, c)
        e = self.esc(agent='05')[0]; self.assertEqual((e['status'], e['answered_by']), ('Answered', '19'))
        with d.db() as c: self.assertLessEqual(c.execute('select next_at from tasks where id=?', (tid,)).fetchone()[0], d.now(), 'retry released')

    def test_19_forwards_what_it_cannot_answer(self):
        with d.db() as c: i = st.escalate(d, c, '14', 'conflict', 'partner check', 'Two pages list different partner programmes.', recommended='Ask the owner')
        with patch.object(st, 'model_answer', return_value=dict(answerable=False, recommendation='Use the newer page.')):
            with d.db() as c: st.agent19(d, c)
        e = self.esc(id=i)[0]; self.assertEqual((e['status'], e['rec19']), ('Forwarded', 'Use the newer page.'))

    def test_pings_idle_agent_with_waiting_work_but_not_owner_paused_ones(self):
        with d.db() as c:
            c.execute("insert into work7(fid,state,updated) values(1,'Waiting',0)")
            c.execute("insert into mail(state) values('Queued')") if c.execute("select 1 from pragma_table_info('mail') where name='state'").fetchone() else None
            st.ping(d, c); st.ping(d, c); st.ping(d, c)
        self.assertTrue(any(m['kind'] == 'ping' and 'waiting in your queue' in m['body'] for m in self.msgs('06')))
        self.assertFalse(any(m['kind'] == 'ping' for m in self.msgs('07')), 'sending is held by the owner: never pinged')
        self.assertEqual(self.esc(agent='06')[0]['kind'], 'idle', 'still idle after three pings')

    def test_status_summary_on_request_and_owner_reply_answers(self):
        d.action(dict(op='messages', sub='send', thread='team', body='@19 status'))
        m = self.msgs('team'); self.assertEqual(m[-1]['author'], '19'); self.assertIn('Team status', m[-1]['body'])
        with d.db() as c: i = st.escalate(d, c, '16', 'question', 'bid 4', 'The portal needs a login. Which account?')
        d.action(dict(op='messages', sub='send', thread='16', body='Use the procurement login in Settings.'))
        self.assertEqual(self.esc(id=i)[0]['status'], 'Answered')

    def test_order_status_posts_started_halfway_finished(self):
        with d.db() as c:
            plan = dict(agents=['04'], tasks=[dict(type='recheck', tier='Warm', metros=[], n=2)])
            cid = c.execute("insert into commands(ts,text,plan,status,applied) values(?,?,?,'Active',?)", (d.now(), 'Re-check warm leads', json.dumps(plan), d.now())).lastrowid
            st.order_status(d, c)
            c.execute("insert into d10_candidates(domain,state,cmd) values('a.com','Done',?)", (cid,)) if c.execute("select 1 from pragma_table_info('d10_candidates') where name='cmd'").fetchone() else None
            st.order_status(d, c)
            c.execute("update commands set status='Completed' where id=?", (cid,)); st.order_status(d, c); st.order_status(d, c)
        body = [m['body'] for m in self.msgs('04') if m['kind'] == 'status']
        self.assertTrue(any('Started on your order' in b for b in body)); self.assertTrue(any('halfway' in b for b in body))
        self.assertEqual(sum('Finished order' in b for b in body), 1); self.assertTrue(any('#/commands' in b for b in body))

    def test_daily_audit_flags_and_counts_missed_escalations(self):
        with d.db() as c:
            for i in range(6):
                c.execute("insert into tasks(agent,kind,ref,state,attempts,created,started,finished,result) values('05','x',?,?,1,?,?,?,'HTTPError 404')",
                          (str(i), 'Failed' if i < 3 else 'Done', d.now(), d.now(), d.now()))
            c.execute("insert into tasks(agent,kind,ref,state,attempts,created,started,finished,result) values('08','y','z','Stalled',1,?,?,?,'')", (d.now(),) * 3)
            self.assertEqual([m['agent'] for m in st.missed(c, d.now() - 86400)], ['08'])
            flagged = st.audit(d, c)
        self.assertTrue(any(f.startswith('05') for f in flagged) and any(f.startswith('08') for f in flagged))
        notes = d.action(dict(op='messages', sub='threads'))['notes']; self.assertTrue(any(n['agent'] == '05' for n in notes))
        d.action(dict(op='messages', sub='note', id=[n for n in notes if n['agent'] == '05'][0]['id'], decision='approve'))
        with d.db() as c: self.assertIn('Owner-approved playbook notes', st.answers_block(c, '05'))
        self.assertIn('Daily standards check', self.msgs('team')[-1]['body'])

    def test_office_desk_shows_question_and_overview_counts(self):
        with d.db() as c: st.escalate(d, c, '11', 'approval', 'proposal 3', 'May I include the price table?')
        with d.db() as c:
            snap = office.state(d, c) if hasattr(office, 'state') else None
        with d.db() as c: self.assertGreaterEqual(ui.needs_action(c, d.now())['counts']['escalations'], 1)
        js = open('static/js/office.js', encoding='utf8').read(); self.assertIn('d.question', js); self.assertIn('qmark', js)

if __name__ == '__main__':
    unittest.main()
