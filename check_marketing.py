"""Marketing foundation (step 1) tests: unlimited companies and onboarding, the three-stage approval gate (no publish without every
stage, edits invalidate approval), delegation, pauses, overrides, no cross-company access, the gateway as the only platform caller,
the credentials vault (agents can never read secrets), calendar, media tools, website import, Agent 19 and the office.
Fresh database; in-memory stand-in for Windows Credential Manager; no network; nothing is published."""
import desk as d, marketing as mk, gateway as gw, vault, agents, office, chief, models
import tempfile, unittest, json, re, base64, time
from pathlib import Path
from unittest.mock import patch

PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAIAAAD91JpzAAAAFklEQVR4nGNgYGD4z8DAwMDAwMDAAAANAAH/2Dp6NwAAAABJRU5ErkJggg==')

class FakeVault:
    def __init__(self): self.store = {}
    def set_password(self, s, k, v): self.store[(s, k)] = v
    def get_password(self, s, k): return self.store.get((s, k))
    def delete_password(self, s, k): self.store.pop((s, k), None)

class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        d.HOME = Path(tmp.name); d.init(); d.account = ''; d.password = ''; d.enabled = False
        for t in [patch.object(models, 'loaded', return_value=[]), patch.object(models, 'installed', return_value={'qwen3.5:4b', 'qwen3.5:9b'}),
                  patch.object(d, 'ollama', side_effect=OSError('no model in tests')), patch.object(vault, 'backend', FakeVault()), patch.dict(gw.CONNECTORS, {}, clear=True)]:
            t.start(); self.addCleanup(t.stop)
    def act(self, **kw): return d.action(dict(op='marketing', **kw))
    def company(self, name='OmniDesk', plats=('linkedin', 'instagram'), approve=True):
        cid = self.act(sub='save', profile=dict(name=name, website='example.invalid', industry='Software and automation', services='CRM, automation',
                                                audience='Small and mid-size businesses', voice='Plain, helpful, direct', platforms=list(plats)))['id']
        self.act(sub='asset', company=cid, kind='logo', name='logo.png', data=base64.b64encode(PNG).decode())
        if approve: self.act(sub='approve_company', company=cid)
        return cid
    def submit(self, cid, platform='linkedin', **kw):
        with d.db() as c:
            return mk.submit(c, mk.SPECIALIST[platform], cid, platform, dict(dict(caption='Three ways a small team answers every enquiry within an hour.', hashtags='#smallbusiness #automation', cta='Book a 15-minute call',
                                                                              objective='enquiries', audience='owners', reason='customer questions this week', scheduled=int(time.time()) - 60), **kw))
    def row(self, cid, iid):
        with d.db() as c: return c.execute('select * from content where id=? and company_id=?', (iid, cid)).fetchone()
    def quality_review(self, cid, iid):
        cats=('visual_realism voice_naturalness facial_consistency lip_sync emotional_connection storytelling hook audience_relevance brand_consistency cta factual_accuracy originality technical platform_compliance commercial_rights').split()
        self.act(sub='quality_review',company=cid,content_id=iid,scores={k:95 for k in cats},human_calibrated=True)
    def manager(self, cid, iid):
        self.quality_review(cid, iid)
        with d.db() as c: return mk.manager_review(d, c, cid, iid)
    def publish(self, cid, iid):
        with d.db() as c: return gw.publish(d, c, self.row(cid, iid))

class Companies(Base):
    def test_unlimited_companies_same_machinery_and_logo_required(self):
        ids = [self.company(f'Company {i}', approve=False) for i in range(12)]          # no fixed number of companies
        self.assertEqual(len(set(ids)), 12)
        with d.db() as c:
            self.assertEqual(c.execute("select count(*) from company_platforms where enabled=1").fetchone()[0], 24)
            for i in ids: self.assertTrue((d.HOME / 'companies' / str(i) / 'logo').is_dir())
        nl = self.act(sub='save', profile=dict(name='No Logo Co', website='x.com', industry='a', services='b', audience='c', voice='d', platforms=['x']))['id']
        with self.assertRaises(ValueError) as e: self.act(sub='approve_company', company=nl)
        self.assertIn('logo', str(e.exception))
    def test_agents_start_only_after_approval_and_stop_when_paused_or_archived(self):
        cid = self.company(approve=False)
        with d.db() as c: self.assertFalse(mk.may_work(c, '21', cid, 'linkedin'))
        with self.assertRaises(ValueError): self.submit(cid)
        self.act(sub='approve_company', company=cid)
        with d.db() as c: self.assertTrue(mk.may_work(c, '21', cid, 'linkedin')); self.assertFalse(mk.may_work(c, '26', cid, 'x'))     # X not enabled
        iid = self.submit(cid)
        self.act(sub='company_state', company=cid, state='Paused', reason='test')
        with d.db() as c: self.assertFalse(mk.may_work(c, '21', cid, 'linkedin')); self.assertIn('paused', mk.gate(c, self.row(cid, iid)).lower())
        self.act(sub='company_state', company=cid, state='Archived', reason='test')
        with d.db() as c: self.assertEqual(c.execute('select count(*) from content where company_id=?', (cid,)).fetchone()[0], 1)        # data kept
        with self.assertRaises(ValueError): self.act(sub='save', profile=dict(id=cid, name='Changed'))
    def test_logo_colors_are_picked_and_editable(self):
        try: import PIL  # noqa
        except ImportError: self.skipTest('Pillow not installed in this Python')
        from PIL import Image
        import io
        buf = io.BytesIO(); im = Image.new('RGBA', (60, 60), (255, 255, 255, 0)); im.paste((70, 90, 180, 255), (10, 10, 50, 50)); im.save(buf, 'PNG')
        cid = self.company(approve=False); self.act(sub='asset', company=cid, kind='logo', name='real.png', data=base64.b64encode(buf.getvalue()).decode())
        o = self.act(sub='overview'); co = next(x for x in o['companies'] if x['id'] == cid)
        self.assertTrue(co['colors']); self.assertTrue(co['logoData'].startswith('data:image/png'))
        self.act(sub='save', profile=dict(id=cid, name=co['name'], website=co['website'], industry=co['industry'], services=co['services'], audience=co['audience'], voice=co['voice'], colors=['#112233']))
        self.assertEqual(next(x for x in self.act(sub='overview')['companies'] if x['id'] == cid)['colors'], ['#112233'])
    def test_stock_needs_a_license_and_bad_files_are_refused(self):
        cid = self.company()
        with self.assertRaises(ValueError): self.act(sub='asset', company=cid, kind='stock', name='a.jpg', data=base64.b64encode(PNG).decode())
        with self.assertRaises(ValueError): self.act(sub='asset', company=cid, kind='photo', name='run.exe', data=base64.b64encode(b'MZ').decode())
        self.act(sub='asset', company=cid, kind='stock', name='a.jpg', data=base64.b64encode(PNG).decode(), license='Pexels License', source_url='https://www.pexels.com/photo/1')
    def test_import_from_website_prefills_and_saves_nothing(self):
        import discovery as dv
        pages = {'https://example.invalid/': '<h1>OmniDesk</h1><p>' + 'We build CRM and automation for small businesses in Texas. ' * 10 + 'Call 555-0100 or hello@example.invalid</p>'}
        with patch.object(dv, 'crawl', return_value=pages), patch.object(models, 'run', return_value={'response': json.dumps(dict(name='OmniDesk', industry='Software', services='CRM, automation', status='Approved'))}):
            p = self.act(sub='import', url='https://example.invalid/')
            self.assertIs(models.run.call_args[0][1]['think'], False)
        self.assertEqual((p['name'], p['services']), ('OmniDesk', 'CRM, automation')); self.assertIn('hello@example.invalid', p['emails'])
        self.assertNotIn('status', p)
        with d.db() as c: self.assertEqual(c.execute('select count(*) from companies').fetchone()[0], 0)

class AgentWorkVisibility(Base):
    def test_specific_agent_status_question_uses_live_task_records(self):
        import agents
        with agents.task(d,'22','marketing draft',source='test assignment',target='content',label='Test Reel') as t:t.ok('Created draft #7')
        d.action(dict(op='messages',sub='send',thread='22',body='What are you doing?'))
        reply=d.action(dict(op='messages',sub='thread',thread='22'))['messages'][-1]
        self.assertEqual((reply['author'],reply['kind']),('22','status'))
        self.assertIn('Idle right now',reply['body'])
        self.assertIn('marketing draft · Done · Created draft #7',reply['body'])

    def test_marketing_drafts_are_queued_and_tracked_until_done(self):
        cid=self.company('Exotics Work Queue',plats=('instagram',))
        with patch.object(models,'run',return_value={'response':json.dumps({'caption':'A careful sourcing story.','ctype':'post','hashtags':'','cta':'Ask for sourcing details.','objective':'education','audience':'collectors','reason':'Owner requested an educational script.'})}):
            job=self.act(sub='draft',company=cid,platform='instagram',format='reel',brief='Do not imply specific inventory.')
            self.assertEqual(job['status'],'Queued')
            with d.db() as c: row=dict(c.execute('select * from marketing_jobs where id=?',(job['id'],)).fetchone())
            self.assertTrue(mk._draft_lock.acquire(False))
            mk._run_draft_job(d,row)
        with d.db() as c:
            row=c.execute('select * from marketing_jobs where id=?',(job['id'],)).fetchone()
            content=c.execute('select ctype,agent,status from content where id=?',(row['content_id'],)).fetchone()
            task=c.execute("select state,result from tasks where agent='22' and kind='marketing draft' order by id desc limit 1").fetchone()
        self.assertEqual((row['status'],content['ctype'],content['agent']),('Done','reel','22'))
        self.assertEqual(task['state'],'Done')
        self.assertIn(f"Created draft #{row['content_id']}",task['result'])

    def test_successful_marketing_retry_clears_matching_stale_escalation(self):
        import standards
        cid=self.company('Exotics Retry',plats=('instagram',))
        with patch.object(models,'run',return_value={'response':json.dumps({'caption':'A careful sourcing story.','ctype':'post','hashtags':'','cta':'Ask for sourcing details.','objective':'education','audience':'collectors','reason':'Owner requested an educational script.'})}):
            job=self.act(sub='draft',company=cid,platform='instagram',format='reel',brief='Avoid unverified inventory claims.')
            with d.db() as c:
                c.execute("update agents set failed=2,last_error='URLError: transient local connection failure',last_error_ts=? where id='22'",(int(time.time()),))
                eid=standards.escalate(d,c,'22','failed',f'marketing draft {job["id"]}','URLError: transient local connection failure',ref=f'marketing draft:{job["id"]}')
                self.assertEqual(c.execute('select route from agent_escalations where id=?',(eid,)).fetchone()['route'],'19')
                row=dict(c.execute('select * from marketing_jobs where id=?',(job['id'],)).fetchone())
            self.assertTrue(mk._draft_lock.acquire(False))
            mk._run_draft_job(d,row)
        with d.db() as c:
            escalation=c.execute('select status,answered_by from agent_escalations where id=?',(eid,)).fetchone()
            agent=c.execute("select status,failed,last_error,next_action from agents where id='22'").fetchone()
        self.assertEqual((escalation['status'],escalation['answered_by']),('Answered','19'))
        self.assertEqual((agent['status'],agent['failed'],agent['last_error']),('Idle',2,''))
        self.assertFalse(agent['next_action'].startswith('Waiting for an answer'))

class Gate(Base):
    def setUp(self):
        super().setUp(); self.cid = self.company(); self.published = []
        gw.CONNECTORS['linkedin'] = lambda a, x, assets: self.published.append(x['id']) or {'url': 'https://www.linkedin.com/feed/update/1'}
    def test_manager_review_is_blocked_until_independent_calibrated_qa_passes(self):
        iid=self.submit(self.cid)
        with d.db() as c: self.assertFalse(mk.manager_review(d,c,self.cid,iid))
        self.assertIn('Independent quality review',self.row(self.cid,iid)['manager_note'])
    def test_no_publish_without_every_approval_stage(self):
        iid = self.submit(self.cid)
        self.assertFalse(self.publish(self.cid, iid)['ok'])                                       # nothing approved
        self.assertTrue(self.manager(self.cid, iid))
        r = self.publish(self.cid, iid); self.assertFalse(r['ok']); self.assertIn('Owner final approval', r['why'])   # manager only
        self.act(sub='decide', company=self.cid, id=iid, decision='approve')
        self.assertTrue(self.publish(self.cid, iid)['ok']); self.assertEqual(self.published, [iid])
        x = self.row(self.cid, iid); self.assertEqual((x['status'], x['url']), ('PUBLISHED', 'https://www.linkedin.com/feed/update/1'))
    def test_owner_cannot_override_missing_chief_manager_approval(self):
        iid = self.submit(self.cid)
        for decision in ('approve','auto_approve'):
            with self.assertRaisesRegex(ValueError,'Chief Manager approval'):
                self.act(sub='decide', company=self.cid, id=iid, decision=decision, reason='urgent')
        self.assertFalse(self.publish(self.cid,iid)['ok'])

    def test_edits_invalidate_approval(self):
        iid = self.submit(self.cid); self.manager(self.cid, iid); self.act(sub='decide', company=self.cid, id=iid, decision='approve')
        h1 = self.row(self.cid, iid)['hash']
        self.act(sub='edit', company=self.cid, id=iid, changes=dict(caption='A different caption about follow-up speed.'))
        x = self.row(self.cid, iid); self.assertNotEqual(x['hash'], h1); self.assertEqual((x['version'], x['status']), (2, 'SUBMITTED_FOR_REVIEW'))
        r = self.publish(self.cid, iid); self.assertFalse(r['ok']); self.assertIn('Chief Manager approval missing', r['why'])
        with d.db() as c: self.assertEqual(c.execute('select count(*) from content_approvals where content_id=? and valid=1', (iid,)).fetchone()[0], 0)
        with d.db() as c: c.execute("update content set caption='tampered directly in the database' where id=?", (iid,))     # a change that bypassed edit_item
        with d.db() as c: self.assertIn('changed', mk.gate(c, self.row(self.cid, iid)))
        self.assertEqual(self.published, [])
    def test_owner_reschedule_keeps_approvals_but_content_edit_does_not(self):
        iid = self.submit(self.cid, scheduled=int(time.time()) + 3600); self.manager(self.cid, iid); self.act(sub='decide', company=self.cid, id=iid, decision='approve')
        self.act(sub='edit', company=self.cid, id=iid, changes=dict(scheduled=int(time.time()) - 5))
        with d.db() as c: self.assertEqual(mk.gate(c, self.row(self.cid, iid)), '')
        self.assertEqual(gw.tick(d), 1)
    def test_agents_cannot_set_approval_through_their_output(self):
        iid = self.submit(self.cid, status='APPROVED', admin_status='Approved', manager_status='Approved')
        x = self.row(self.cid, iid); self.assertEqual((x['status'], x['admin_status']), ('SUBMITTED_FOR_REVIEW', 'Not reviewed'))
        with d.db() as c:
            for fn, args in ((mk.owner_decide, (c, self.cid, iid, 'approve', 'x', 'agent 21')), (mk.set_delegate, (c, self.cid, 'linkedin', True, True, 'agent 25')),
                             (mk.pause, (c, 'all', False, 0, '', 0, 'agent 24')), (mk.set_permission, (c, '21', self.cid, 'linkedin', True, 'agent 21')),
                             (mk.approve_company, (c, self.cid, 'agent 25'))):
                with self.assertRaises(ValueError): fn(*args)
    def test_chief_manager_returns_weak_items(self):
        iid = self.submit(self.cid, caption='We guarantee #1 in results, risk-free!!! 🚀🚀🚀🚀🚀')
        self.assertFalse(self.manager(self.cid, iid)); self.assertEqual(self.row(self.cid, iid)['status'], 'MODIFICATIONS_REQUIRED')
    def test_legacy_delegation_cannot_skip_owner_approval(self):
        with self.assertRaisesRegex(ValueError, 'your final approval'):
            self.act(sub='delegate', company=self.cid, platform='linkedin', on=True, confirm=True)
        with d.db() as c:
            c.execute("update company_platforms set delegate=1 where company_id=? and platform='linkedin'", (self.cid,))
        iid = self.submit(self.cid)
        self.assertTrue(self.manager(self.cid,iid))
        self.assertEqual(self.row(self.cid,iid)['admin_status'],'Waiting for owner')
        self.assertIn('Owner final approval',self.publish(self.cid,iid)['why'])

    def test_pauses_stop_publishing_at_every_level(self):
        iid = self.submit(self.cid); self.manager(self.cid, iid); self.act(sub='decide', company=self.cid, id=iid, decision='approve')
        for scope, kw in (('item', dict(id=iid)), ('platform', dict(platform='linkedin')), ('all', {})):
            self.act(sub='pause', scope=scope, on=True, company=self.cid, **kw)
            self.assertFalse(self.publish(self.cid, iid)['ok'], scope)
            self.act(sub='pause', scope=scope, on=False, company=self.cid, **kw)
        self.act(sub='permission', agent='21', company=self.cid, platform='linkedin', allowed=False, reason='test')
        with self.assertRaises(ValueError): self.submit(self.cid)
        self.assertTrue(self.publish(self.cid, iid)['ok'])
    def test_without_a_connector_nothing_is_reported_published(self):
        gw.CONNECTORS.clear()
        iid = self.submit(self.cid); self.manager(self.cid, iid); self.act(sub='decide', company=self.cid, id=iid, decision='approve')
        self.assertEqual(gw.tick(d), 0); x = self.row(self.cid, iid)
        self.assertEqual(x['status'], 'SCHEDULED'); self.assertIn('Ready to post', x['error'])
        with self.assertRaises(ValueError): self.act(sub='posted', company=self.cid, id=iid, url='not a url')
        self.act(sub='posted', company=self.cid, id=iid, url='https://www.linkedin.com/feed/update/9'); self.assertEqual(self.row(self.cid, iid)['status'], 'PUBLISHED')
    def test_a_connector_without_a_live_url_is_a_failure(self):
        gw.CONNECTORS['linkedin'] = lambda a, x, assets: {'ok': True}
        iid = self.submit(self.cid); self.manager(self.cid, iid); self.act(sub='decide', company=self.cid, id=iid, decision='approve')
        self.assertFalse(self.publish(self.cid, iid)['ok']); self.assertEqual(self.row(self.cid, iid)['status'], 'PUBLISH_FAILED')

class Isolation(Base):
    def test_no_cross_company_access(self):
        a, b = self.company('Company A'), self.company('Company B')
        ia = self.submit(a)
        for sub, kw in (('decide', dict(decision='approve', reason='x')), ('edit', dict(changes=dict(caption='y'))), ('revise', dict(kind='regenerate')), ('pause', dict(scope='item', on=True))):
            with self.assertRaises(ValueError, msg=sub): self.act(sub=sub, company=b, id=ia, **kw)
        with d.db() as c:
            logo_a = c.execute('select logo from companies where id=?', (a,)).fetchone()[0]
            with self.assertRaises(ValueError): mk.submit(c, '21', b, 'linkedin', dict(caption='uses A logo', media=[logo_a]))
            with self.assertRaises(ValueError): mk.asset_path(c, b, logo_a)
            self.assertEqual({x['company_id'] for x in mk.review(c, b)}, set())
            self.assertEqual({x['company_id'] for x in mk.review(c, a)}, {a})
            self.assertEqual(mk.calendar(c, 0, 2 ** 31, b)['items'], [])
        self.manager(a, ia); self.act(sub='decide', company=a, id=ia, decision='approve')
        with d.db() as c: self.assertEqual(c.execute('select count(*) from content_approvals where company_id=?', (b,)).fetchone()[0], 0)
        self.assertNotEqual(Path(d.HOME / 'companies' / str(a)), Path(d.HOME / 'companies' / str(b)))

class Secrets(Base):
    SECRET = 'Sup3r-Secret-Value-918273'
    def setUp(self):
        super().setUp(); self.cid = self.company()
        with d.db() as c: vault.set_pin(c, 'owner-pin-2468')
    def call(self, **kw): return d.action(dict(op='vault', **kw))
    def test_secret_only_in_credential_manager_and_only_with_the_pin(self):
        i = self.call(sub='save', pin='owner-pin-2468', company=self.cid, platform='linkedin', site='linkedin.com', username='owner@example.com', secret=self.SECRET)['id']
        self.assertIn(self.SECRET, vault.backend.store.values())
        raw = b''.join(p.read_bytes() for p in d.HOME.rglob('*.sqlite*'))
        self.assertNotIn(self.SECRET.encode(), raw)                                                  # never in the database (or its WAL)
        lst = self.call(sub='list'); self.assertNotIn(self.SECRET, json.dumps(lst))
        with self.assertRaises(ValueError): self.call(sub='reveal', id=i, pin='wrong-pin')
        self.assertEqual(self.call(sub='reveal', id=i, pin='owner-pin-2468')['secret'], self.SECRET)
        with d.db() as c:
            acts = [r[0] for r in c.execute('select action from vault_log')]; self.assertIn('reveal', acts); self.assertIn('reveal refused (wrong PIN)', acts)
            for t in ('events', 'agent_log', 'tasks', 'm_audit', 'vault_log', 'settings', 'command_uses'):
                if c.execute('select 1 from sqlite_master where name=?', (t,)).fetchone(): self.assertNotIn(self.SECRET, json.dumps([tuple(r) for r in c.execute(f'select * from {t}')]))
        self.assertNotIn(self.SECRET, json.dumps(self.act(sub='overview')))
    def test_pin_is_an_scrypt_hash_and_five_wrong_pins_lock(self):
        with d.db() as c: rec = json.loads(vault.setting(c, 'vault_pin'))
        self.assertNotIn('owner-pin-2468', json.dumps(rec)); self.assertEqual(len(rec['hash']), 64)
        i = self.call(sub='save', pin='owner-pin-2468', company=self.cid, platform='x', site='x.com', username='u', secret=self.SECRET)['id']
        for _ in range(5):
            with self.assertRaises(ValueError): self.call(sub='copy', id=i, pin='nope-nope')
        with self.assertRaises(ValueError) as e: self.call(sub='reveal', id=i, pin='owner-pin-2468')
        self.assertIn('Locked', str(e.exception))
        with d.db() as c: c.execute("update settings set v=? where k='vault_lock'", (int(time.time()) - 1,))
        self.assertEqual(self.call(sub='copy', id=i, pin='owner-pin-2468')['seconds'], 30)
    def test_encrypted_export_needs_pin_and_password(self):
        self.call(sub='save', pin='owner-pin-2468', company=self.cid, platform='reddit', site='reddit.com', username='u', secret=self.SECRET)
        with self.assertRaises(ValueError): self.call(sub='export', pin='owner-pin-2468', password='short')
        r = self.call(sub='export', pin='owner-pin-2468', password='a long export password')
        blob = base64.b64decode(r['data']); self.assertNotIn(self.SECRET.encode(), blob)
        self.assertEqual(vault.read_export(blob, 'a long export password')['items'][0]['secret'], self.SECRET)
        with self.assertRaises(Exception): vault.read_export(blob, 'the wrong password!!')
    def test_agents_can_never_read_secrets(self):
        here = Path(__file__).parent
        for p in here.glob('*.py'):
            if p.name.startswith(('check', 'Verify')) or p.name == 'vault.py': continue
            t = p.read_text(encoding='utf8')
            self.assertNotRegex(t, r'\bimport keyring\b|\bfrom keyring\b|get_password\(', p.name)          # only vault.py touches Credential Manager
            if p.name != 'desk.py': self.assertNotRegex(t, r'vault\.(?:reveal|export|kr|backend)\b', p.name)   # only the owner's request path reveals
        self.assertNotIn(self.SECRET, json.dumps(models.directive_hook('21', dict(prompt='x'))) if models.directive_hook else '')
        with self.assertRaises(ValueError): self.call(sub='reveal', id=1, pin='')

class GatewayOnly(Base):
    def test_only_the_gateway_calls_platform_apis(self):
        hosts = r'graph\.facebook\.com|graph\.instagram\.com|api\.linkedin\.com|api\.twitter\.com|api\.x\.com|oauth\.reddit\.com|youtube/v3|upload/youtube'
        for p in Path(__file__).parent.glob('*.py'):
            if p.name.startswith(('check', 'Verify')) or p.name in ('gateway.py','social_publish.py'): continue
            self.assertNotRegex(p.read_text(encoding='utf8'), hosts, p.name)
            self.assertNotRegex(p.read_text(encoding='utf8'), r'CONNECTORS\[', p.name)

class CalendarAndViews(Base):
    def test_calendar_conflicts_recurring_and_filters(self):
        cid = self.company(); t = int(time.time()) + 86400
        a = self.submit(cid, scheduled=t); b = self.submit(cid, caption='Another post entirely.', scheduled=t + 600); i = self.submit(cid, 'instagram', scheduled=t, hashtags='#a')
        with d.db() as c:
            c.execute("insert into campaigns(company_id,name,platforms,weekdays,at,created) values(?,?,?,?,?,?)", (cid, 'Tip Tuesday', '["linkedin"]', '[1]', '09:00', 0))
            cal = mk.calendar(c, t - 86400, t + 8 * 86400, cid)
        conf = {x['id']: x['conflict'] for x in cal['items']}; self.assertTrue(conf[a] and conf[b]); self.assertFalse(conf[i])
        self.assertTrue(cal['recurring']); self.assertTrue(all(x['campaign'] == 'Tip Tuesday' for x in cal['recurring']))
        with d.db() as c: self.assertEqual([x['id'] for x in mk.calendar(c, t - 86400, t + 86400, cid, 'instagram')['items']], [i])
    def test_review_dashboard_shows_three_statuses_and_summary(self):
        cid = self.company(); iid = self.submit(cid); self.manager(cid, iid)
        o = self.act(sub='overview'); x = o['review'][0]
        self.assertEqual((x['prep_status'], x['manager_status'], x['admin_status']), ('Ready', 'Approved', 'Waiting for owner'))
        self.assertEqual(o['summary']['awaiting'], 1); self.assertIn('Owner final approval', x['gate'])
        for k in ('regenerate', 'unique', 'image', 'video', 'angle'): self.assertIn(k, o['revisions'])
        self.act(sub='revise', company=cid, id=iid, kind='tone', detail='educational')
        self.assertEqual(self.row(cid, iid)['revision'], 'Change tone: educational')
        with d.db() as c: self.assertTrue(c.execute("select 1 from m_memory where company_id=? and kind='owner request'", (cid,)).fetchone())
        gw.tick(d); gw.tick(d)
        with d.db() as c: self.assertEqual(c.execute('select count(*) from m_reports').fetchone()[0], 2)        # office + the one active company, once a day

class MediaTools(Base):
    def test_branded_template_and_video(self):
        try: import PIL  # noqa
        except ImportError: self.skipTest('Pillow not installed in this Python')
        import media, io
        from PIL import Image
        logo = Path(d.HOME) / 'l.png'; Image.new('RGBA', (80, 80), (90, 80, 200, 255)).save(logo)
        for plat, size in (('instagram', (1080, 1350)), ('youtube', (1920, 1080)), ('reddit', (1920, 1080))):
            png = media.branded(dict(name='X', colors=['#334455', '#ff8800']), 'A headline that wraps over more than one line', plat, logo_path=str(logo))
            im = Image.open(io.BytesIO(png)); self.assertEqual(im.size, size)
        self.assertEqual(Image.open(io.BytesIO(media.branded({'colors': ['#334455']}, 'h', 'x', fmt='vertical'))).size, (1080, 1920))
        if not media.ffmpeg(): self.skipTest('imageio-ffmpeg not installed in this Python')
        out = media.assemble([media.branded({'colors': ['#334455']}, 'one', fmt='vertical'), media.branded({'colors': ['#334455']}, 'two', fmt='vertical')], Path(d.HOME) / 'v.mp4', 1.0)
        self.assertGreater(out.stat().st_size, 1000)

class OfficeAndChief(Base):
    def test_hierarchy_agents_office_and_agent_19(self):
        ids = [r[0] for r in agents.REGISTRY]; self.assertEqual(ids[-9:], ['20', '21', '22', '23', '24', '25', '26', '27', '28'])
        with d.db() as c:
            self.assertEqual(c.execute("select build from agents where id='25'").fetchone()[0], 'Built')
            self.assertTrue(agents.allowed(d, '21'))                                                        # steps 2-4 specialists are now built
            f = office.feed(d, c, since=0); studio = [x['id'] for x in f['desks'] if x['zone'] == 'studio']
            self.assertEqual(sorted(studio), ['20', '21', '22', '23', '24', '25', '26', '27', '28'])
            h = mk.hierarchy(c); self.assertEqual((h['caio']['id'], h['chief']['id'], h['monitor']['id']), ('19', '25', '24'))
        self.company()
        txt, _ = chief.answer(d, 'marketing', 'what is marketing doing')
        self.assertIn('1 active companies', txt); self.assertIn('-> 25 Marketing Chief Manager', txt)
        js = Path('static/js/office.js').read_text(encoding='utf8')
        layout=json.JSONDecoder().raw_decode(js.split('const layout=',1)[1])[0]
        self.assertEqual({a['id'] for a in layout['agents'] if a['zone']=='marketing'}, {str(i) for i in range(20,29)})

class MarketingBuildSteps(Base):
    def test_step2_seo_audit_is_company_scoped_and_read_only(self):
        cid=self.company('SEO Co',plats=('seo',))
        page=b'<html><head><title>Services</title></head><body><h1>Services</h1><img src="x.jpg"></body></html>'
        with patch('discovery.crawl',return_value={'https://seo.example/':page}):
            with d.db() as c: out=mk.seo_audit(d,c,cid)
        self.assertEqual(out['pages'],1);self.assertLess(out['score'],100)
        with d.db() as c:
            self.assertEqual(c.execute('select count(*) from seo_audits where company_id=?',(cid,)).fetchone()[0],1)
            self.assertEqual(c.execute('select count(*) from seo_audits where company_id!=?',(cid,)).fetchone()[0],0)
    def test_steps3_and4_draft_uses_specialist_and_enters_approval_gate(self):
        cid=self.company('Draft Co',plats=('linkedin',))
        payload={'caption':'A practical guide for small business teams to answer enquiries faster.','ctype':'post','hashtags':'#business','objective':'education'}
        with patch('models.run',return_value={'response':json.dumps(payload)}) as run:
            with d.db() as c: out=mk.draft(d,c,cid,'linkedin','Explain useful response habits')
        self.assertEqual(out['agent'],'21');run.assert_called_once()
        x=self.row(cid,out['id']);self.assertEqual(x['status'],'SUBMITTED_FOR_REVIEW');self.assertEqual(x['prep_status'],'Ready')
        self.assertTrue(self.manager(cid,out['id']))
        with d.db() as c:self.assertIn('Owner final approval',mk.gate(c,self.row(cid,out['id'])))
    def test_step5_ambassador_requires_owner_approved_look_and_metrics_are_scoped(self):
        cid=self.company('Ambassador Co',plats=('instagram',))
        with self.assertRaisesRegex(ValueError,'owner-approved look'):
            self.act(sub='ambassador',company=cid,enabled=True,persona='female',look_approved=True)
        self.act(sub='ambassador',company=cid,enabled=True,persona='mascot',look_approved=True,look_ref='Approved mascot sheet',use_scope='Instagram posts')
        self.act(sub='metrics',company=cid,platform='instagram',day='2026-12-13',followers=100,impressions=250,engagements=12,source='owner verified')
        ypp=self.act(sub='youtube_metrics',company=cid,day='2026-12-13',subscribers=1000,watch_hours_365=4000,shorts_views_90=0,uploads_90=3,source='YouTube Studio Earn')
        self.assertTrue(ypp['ads'])
        with d.db() as c:
            self.assertTrue(c.execute('select enabled from m_ambassadors where company_id=?',(cid,)).fetchone()[0])
            self.assertEqual(mk.analytics(c,cid)[0]['impressions'],250)
            self.assertEqual(mk.analytics(c,cid+999),[])
    def test_monitor_marks_missing_platform_evidence_unverified(self):
        cid=self.company('Monitor Co',plats=('facebook',))
        iid=self.submit(cid,'facebook');self.manager(cid,iid)
        with d.db() as c:
            x=self.row(cid,iid);c.execute("update content set status='PUBLISHED',published=? where id=?",(mk.now(),iid))
            rows=mk.monitor(c,cid)
            self.assertFalse(rows[0]['verified']);self.assertEqual(c.execute('select verified from m_monitor where company_id=?',(cid,)).fetchone()[0],0)

if __name__ == '__main__': unittest.main()
