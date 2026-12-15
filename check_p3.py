"""Phase 3 tests: Agents 09, 10, 17, plus the owner's discovery and Ollama changes. No network, Ollama or Gmail."""
import desk as d, relations as r, outreach as o, discovery as dv, pipeline as p, agents as ag, models as mm
import tempfile, unittest, json, time, io
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from pathlib import Path
from unittest.mock import patch, MagicMock
from urllib.error import HTTPError, URLError
import check10 as t10
CT = ZoneInfo('America/Chicago')

class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        d.HOME = Path(tmp.name); d.init(); d.account = 'owner@omnipro.example.net'; d.password = 'x' * 16; d.scan = d.now()
        d.action(dict(op='settings', postal='100 Main St, Dallas TX 75201'))
        for t in [patch.object(d, 'smtp', return_value=MagicMock()), patch.object(mm, 'loaded', return_value=[]),
                  patch.object(mm, 'installed', return_value={'qwen3.5:4b', 'qwen3.5:9b'}), patch.object(d, 'ollama', side_effect=OSError('no model in tests'))]:
            t.start(); self.addCleanup(t.stop)
        d.action(dict(op='add', email='maria@acme-fab.com', person='Maria Delgado', company='Acme Fab', need='Quote intake'))
        with d.db() as c: self.lid = c.execute('select id from leads').fetchone()[0]
    def reply(self, body, intent='Other', subject='Re: idea', status='Replied'):
        with d.db() as c:
            c.execute("update leads set status=? where id=?", (status, self.lid))
            i = c.execute("insert into conversations(lid,token,sender,subject,body,received,intent) values(?,?,?,?,?,?,?)",
                          (self.lid, str(time.time_ns()), d.account, subject, body, d.now(), intent)).lastrowid
        r.tick(d)
        with d.db() as c: return dict(c.execute('select * from conversations where id=?', (i,)).fetchone())
    def esc(self):
        with d.db() as c: return [x['kind'] for x in c.execute("select kind from escalations where state='Open' order by id")]

class ResponseTable(Base):
    def test_rules(self):
        cases = {'Please unsubscribe me.': 'Unsubscribe', 'Can you sign our NDA first?': 'NDA', 'Send over the MSA and we will review': 'Contract',
                 'What is your pricing for this?': 'Pricing', 'Please send us a proposal for phase one': 'Proposal', 'Contact me next month': 'Later',
                 'You should speak to our CTO about this': 'Referral', 'Not interested, thanks': 'Not interested', 'Can we schedule a call?': 'Meeting',
                 'Could you send more information?': 'Send info', 'Sounds good, tell me more': 'Interested', 'I need to reschedule our call': 'Reschedule',
                 'We have to cancel our meeting': 'Cancel'}
        for body, want in cases.items(): self.assertEqual(r.label(d, body), (want, 'rule'), body)
        self.assertEqual(r.label(d, 'Hmm.'), ('Other', 'fallback'))
        with patch.object(d, 'ollama', return_value='{"label":"Question"}'): self.assertEqual(r.label(d, 'Does it work with QuickBooks'), ('Question', 'model'))
        with patch.object(d, 'ollama', return_value='{"label":"Send money"}'): self.assertEqual(r.label(d, 'Hmm'), ('Other', 'fallback'))
    def test_unsubscribe_suppresses(self):
        x = self.reply('Please remove me from your list')
        self.assertTrue(x['action9'].startswith('Unsubscribe'))
        with d.db() as c: self.assertEqual(o.suppressed(c, 'maria@acme-fab.com'), 'Unsubscribed')
    def test_escalations(self):
        self.reply('We need an NDA before we share details.'); self.reply('What would this cost us?'); self.reply('Please send a proposal by Friday.')
        self.assertEqual(self.esc(), ['NDA', 'Pricing', 'Proposal'])
        with d.db() as c: self.assertEqual(c.execute('select company,state from proposal_requests').fetchone()[:], ('acme-fab.com', 'Requested'))
    def test_later_sets_reminder_and_stops_sequence(self):
        with d.db() as c: c.execute("insert into sequences(company,lid,email,state,started) values('acme-fab.com',?,'maria@acme-fab.com','Active',1)", (self.lid,))
        x = self.reply('Busy now, contact me next quarter please.')
        with d.db() as c:
            a = c.execute('select * from accounts').fetchone()
            self.assertAlmostEqual(a['next_contact'], d.now() + 90 * 86400, delta=60)
            self.assertEqual(c.execute('select state from sequences').fetchone()[0], 'Replied')
            self.assertEqual(c.execute("select owner,what from commitments").fetchone()[:], ('Omni Pro', 'Contact them again as they asked'))
    def test_referral_records_stakeholder(self):
        self.reply('Please speak to our CTO, Dan, at dan.lee@acme-fab.com.')
        with d.db() as c: k = [(x['email'], x['role']) for x in c.execute('select * from stakeholders order by id')]
        self.assertIn(('dan.lee@acme-fab.com', 'Referred contact'), k); self.assertIn(('', 'CTO'), k)
        self.assertIn('Referral', self.esc())
        with d.db() as c: self.assertEqual(c.execute("select count(*) from leads").fetchone()[0], 1)    # never auto-contacted
    def test_not_interested_closes(self):
        self.reply("No thanks, we're all set.")
        with d.db() as c: self.assertEqual(c.execute('select status from leads').fetchone()[0], 'Closed')
    def test_high_value_and_budget_commitment(self):
        self.reply('Sounds good. Our budget is about $60k and we want it live in Q2.')
        self.assertIn('High value', self.esc())
        with d.db() as c: self.assertIn('$60k', c.execute("select what from commitments where owner='Customer'").fetchone()[0])
    def test_question_without_library_escalates(self):
        self.reply('Does your system work with QuickBooks?', intent='Question')
        self.assertIn('Question', self.esc())

class Calendar(Base):
    def test_interested_proposes_three_slots(self):
        x = self.reply('Sounds good, tell me more')
        with d.db() as c: m = c.execute('select * from meetings').fetchone()
        slots = json.loads(m['proposed']); self.assertEqual((m['state'], len(slots)), ('Proposed', 3))
        days = {datetime.fromtimestamp(t, CT).date() for t in slots}; self.assertEqual(len(days), 3)
        for t in slots:
            z = datetime.fromtimestamp(t, CT); self.assertTrue(z.weekday() < 5 and 9 <= z.hour < 16); self.assertGreater(t, d.now())
        self.assertIn('30-minute call', x['draft']); self.assertIn('CT', x['draft'])
        self.assertNotRegex(x['draft'], '(?i)booked|confirmed')                    # never claims a booking
    def test_slots_avoid_busy_and_full_days(self):
        now = int(datetime(2026, 12, 14, 8, 0, tzinfo=CT).timestamp())           # Monday 8am
        with d.db() as c:
            tue10 = int(datetime(2026, 12, 15, 10, 0, tzinfo=CT).timestamp())
            c.execute("insert into meetings(lid,starts,state,created) values(1,?,'Confirmed',1)", (tue10 + 15 * 60,))
            wed = datetime(2026, 12, 16, 9, 0, tzinfo=CT)
            for k in range(6): c.execute("insert into meetings(lid,starts,state,created) values(1,?,'Confirmed',1)", (int((wed + timedelta(hours=k)).timestamp()),))
            s = [datetime.fromtimestamp(t, CT) for t in r.candidate_slots(c, now)]
        self.assertEqual([(x.day, x.hour) for x in s], [(15, 14), (17, 10), (18, 10)])
    def test_choice_confirm_brief_outcome(self):
        self.reply('Sounds good, tell me more')
        with d.db() as c: slots = json.loads(c.execute('select proposed from meetings').fetchone()[0])
        second = datetime.fromtimestamp(slots[1], CT)
        self.reply(f"{second:%A} at {second:%I}".replace(' 0', ' ') + (' am' if second.hour < 12 else ' pm') + ' works for me', intent='Meeting')
        with d.db() as c: m = c.execute("select * from meetings where state='Customer chose'").fetchone()
        self.assertEqual(m['starts'], slots[1])
        with self.assertRaisesRegex(ValueError, 'Confirm'): d.action(dict(op='relations', sub='confirm', id=m['id']))
        d.action(dict(op='relations', sub='confirm', id=m['id'], confirmed=True))
        with d.db() as c:
            self.assertEqual(c.execute('select status from leads').fetchone()[0], 'Meeting')
            c.execute('update meetings set starts=? where id=?', (d.now() + 3600, m['id']))
        r.tick(d)
        with d.db() as c: m2 = c.execute('select * from meetings where id=?', (m['id'],)).fetchone()
        self.assertTrue(m2['reminded']); self.assertIn('Meeting:', m2['brief']); self.assertIn('Stakeholder', m2['brief'])
        with d.db() as c: c.execute('update meetings set starts=? where id=?', (d.now() - 7200, m['id']))
        r.tick(d); self.assertIn('Record outcome', self.esc())
        d.action(dict(op='relations', sub='outcome', id=m['id'], outcome='Good fit', commitments='Send a scoped plan\nThey share sample drawings'))
        with d.db() as c: self.assertEqual([tuple(x) for x in c.execute('select owner,what from commitments order by id')], [('Omni Pro', 'Meeting ' + r.label_time(m['starts'], r.OFFICE)), ('Omni Pro', 'Send a scoped plan'), ('Customer', 'They share sample drawings')])   # Phase 6: a confirmed meeting is a commitment
        self.assertNotIn('Record outcome', self.esc())
    def test_choice_rules(self):
        mon = int(datetime(2026, 12, 14, 10, 0, tzinfo=CT).timestamp()); tue = int(datetime(2026, 12, 15, 14, 0, tzinfo=CT).timestamp())
        self.assertEqual(r.choice(d, 'Tuesday at 2 pm is great', [mon, tue]), tue)
        self.assertEqual(r.choice(d, 'The first option works', [mon, tue]), mon)
        self.assertEqual(r.choice(d, 'none of those work', [mon, tue]), 0)
    def test_reschedule_and_cancel(self):
        with d.db() as c: c.execute("insert into meetings(lid,starts,state,created,proposed) values(?,?,'Confirmed',1,'[]')", (self.lid, d.now() + 5 * 86400))
        self.reply('Something came up, I need to reschedule our call.')
        with d.db() as c: self.assertEqual([x[0] for x in c.execute('select state from meetings order by id')], ['Reschedule requested', 'Proposed'])
        self.reply('We have to cancel our meeting, sorry.')
        with d.db() as c: self.assertEqual(c.execute("select count(*) from meetings where state='Cancelled'").fetchone()[0], 1)

class Relationship(Base):
    def test_accounts_and_due_contact(self):
        r.tick(d)
        with d.db() as c:
            self.assertEqual(c.execute('select company,stage from accounts').fetchone()[:], ('acme-fab.com', 'Prospect'))
            c.execute('update accounts set next_contact=?,next_reason=? ', (d.now() - 10, 'Asked for January'))
        r.tick(d); self.assertIn('Contact due', self.esc())
        s = d.action(dict(op='relations', sub='account', company='acme-fab.com'))
        self.assertEqual(s['stakeholders'][0]['email'], 'maria@acme-fab.com')
    def test_no_contradictory_outreach(self):
        d.action(dict(op='add', email='ben@acme-fab.com', company='Acme Fab', need='x'))
        with d.db() as c: c.execute("update leads set status='Replied' where id=?", (self.lid,))
        r.tick(d)
        with d.db() as c: ben = c.execute("select id from leads where email='ben@acme-fab.com'").fetchone()[0]
        with self.assertRaisesRegex(ValueError, 'already'): d.action(dict(op='queue', id=ben, subject='Hello there', body='A note'))
    def test_registry(self):
        a = {x['id']: x for x in d.action(dict(op='agents', sub='dashboard'))['agents']}
        self.assertEqual({k: a[k]['build'] for k in ('09', '10', '17')}, dict.fromkeys(('09', '10', '17'), 'Built'))

class OwnerChanges(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        t10.mock_map_worker(self)
        d.HOME = Path(tmp.name); d.init(); dv.robots.clear(); dv.flip = False
        for t in [patch.object(dv.ev, 'request', side_effect=t10.fake_request), patch.object(dv, 'rendered', return_value=None),
                  patch.object(mm, 'loaded', return_value=[]), patch.object(mm, 'installed', return_value={'qwen3.5:4b', 'qwen3.5:9b'})]:
            t.start(); self.addCleanup(t.stop)
        d.action(dict(op='campaign', mode='d10', sub='toggle', on=True))
    def test_osm_cap_chains_and_hospitals(self):
        els = [dict(type='node', id=k, tags=dict(name=f'Shop {k}', website=f'https://shop{k}.com', craft='welder')) for k in range(40)]
        els += [dict(type='node', id=100, tags=dict(name='Ferguson Plumbing Supply', website='https://ferguson.com')),
                dict(type='node', id=101, tags=dict(name='Baylor Scott & White Medical Center', website='https://bswhealth.com')),
                dict(type='node', id=102, tags=dict(name='Joe Shop', brand='Joe', website='https://joe.com'))]
        els += [dict(type='node', id=200 + k, tags=dict(name='Chainco', website='https://chainco.com')) for k in range(3)]
        with patch.object(dv, 'overpass', return_value=dict(elements=els)): p.tick(d)
        with d.db() as c:
            doms = {x[0] for x in c.execute('select domain from d10_candidates')}
        self.assertEqual(len(doms), 30); self.assertFalse(doms & {'ferguson.com', 'bswhealth.com', 'joe.com', 'chainco.com'})
    def test_round_robin(self):
        with d.db() as c:
            for k, (metro, seg) in enumerate([('Dallas TX', 'Manufacturing')] * 3 + [('Houston TX', 'Healthcare'), ('Austin TX', 'Manufacturing')]):
                c.execute("insert into d10_candidates(domain,url,title,snippet,segment,metro,via,added) values(?,?,?,'',?,?,'x',?)", (f'd{k}.com', f'https://d{k}.com/', 'T', seg, metro, k))
            c.execute("update d10_candidates set state='Done' where domain='d0.com'")
        order = []
        def fake(a, cand):
            order.append(cand['metro'])
            with d.db() as c: c.execute("update d10_candidates set state='Done' where domain=?", (cand['domain'],))
        with patch.object(dv, 'qualify', side_effect=fake), patch.object(dv, 'osm_due', return_value=None):
            for _ in range(4): dv.flip = True; dv.tick(d)
        self.assertEqual(order[:2], ['Houston TX', 'Austin TX']); self.assertEqual(order.count('Dallas TX'), 2)
    def test_ollama_http_error_requeues(self):
        with patch.object(dv, 'overpass', return_value=t10.OSMDATA): p.tick(d)
        err = HTTPError('http://127.0.0.1:11434/api/generate', 500, 'boom', {}, io.BytesIO(b''))
        with patch.object(d, 'ollama', side_effect=err): p.tick(d)
        with d.db() as c:
            k = c.execute('select * from d10_candidates').fetchone()
            self.assertEqual((k['state'], k['tries']), ('New', 1)); self.assertGreater(k['wait'], d.now() + 500)
            self.assertEqual(c.execute('select count(*) from d10_prospects').fetchone()[0], 0)
        with patch.object(dv, 'qualify') as q: dv.flip = True; dv.tick(d); q.assert_not_called()            # waits 10 minutes
    def test_model_retries_and_keep_alive(self):
        calls = []
        def post(path, payload, timeout):
            calls.append(payload)
            if len(calls) < 3: raise URLError('refused')
            return dict(response='ok')
        with patch.object(mm, 'post', side_effect=post), patch.object(mm, 'RETRY_WAITS', (0, 0)):
            self.assertEqual(mm.run('qwen3.5:9b', dict(prompt='x'))['response'], 'ok')
        self.assertEqual(len(calls), 3); self.assertEqual(calls[0]['keep_alive'], '30m')
        calls.clear()
        with patch.object(mm, 'post', side_effect=URLError('down')), patch.object(mm, 'RETRY_WAITS', (0, 0)):
            with self.assertRaises(URLError): mm.run('qwen3.5:4b', dict(prompt='x'))
        bad = HTTPError('u', 400, 'bad request', {}, io.BytesIO(b'invalid'))
        n = []
        with patch.object(mm, 'post', side_effect=lambda *a: n.append(1) or (_ for _ in ()).throw(bad)), patch.object(mm, 'RETRY_WAITS', (0, 0)):
            with self.assertRaises(HTTPError): mm.run('qwen3.5:4b', dict(prompt='x'))
        self.assertEqual(len(n), 1)                                                   # a 400 is not retried
    def test_contacts_form_and_non_sales(self):
        pages = {'https://acme.com/': '<p>Acme</p>', 'https://acme.com/contact-us': '<form action="/send"><input type=email name=e><textarea></textarea></form>'}
        x = dict(people=[], emails=['careers@acme.com', 'support@acme.com', 'noreply@acme.com', 'billing@acme.com'], phones=[])
        out = dv.contacts_for(pages, x, dict(snippet='', title='Acme'), 'https://acme.com/')
        self.assertFalse([k for k in out if k['active']])
        form = [k for k in out if k['role'] == 'Contact form only']
        self.assertEqual(form[0]['source_url'], 'https://acme.com/contact-us')
        self.assertEqual({k['email'] for k in out if k['role'].startswith('Not a sales')}, {'careers@acme.com', 'support@acme.com', 'noreply@acme.com', 'billing@acme.com'})
        x['emails'].append('info@acme.com')
        out = dv.contacts_for(pages, x, dict(snippet='', title='Acme'), 'https://acme.com/')
        self.assertEqual([k['email'] for k in out if k['active']], ['info@acme.com']); self.assertFalse([k for k in out if k['role'] == 'Contact form only'])
    def test_plain_errors_and_old_contacts(self):
        self.assertEqual(dv.plain_error(ValueError('HTTP 403')), 'Site refused automated reading (HTTP 403/401/429)')
        self.assertEqual(dv.plain_error('gaierror [Errno 11001] getaddrinfo failed'), 'Domain does not resolve (DNS)')
        with d.db() as c:
            c.execute("insert into contacts(domain,email,role,rank,verified,active) values('r.com','careers@r.com','Unnamed mailbox',3,1,1)")
            c.execute("insert into contacts(domain,email,role,rank,verified,active) values('r.com','info@r.com','Generic inbox · info@',4,1,0)")
            c.execute("delete from settings where k='p3_contacts'"); dv.setup(c)
            self.assertEqual([x[0] for x in c.execute('select email from contacts where active=1')], ['info@r.com'])
    def test_enterprise_size_not_local_outreach(self):
        def fake(name, prompt, limit=220, schema=None):
            return json.dumps(dict(t10.VERDICT, size='enterprise')) if name == 'qwen3.5:4b' else json.dumps(dict(products_services='x', digital_presence='x', challenges=[], opportunities=[], relevance='x', confidence='low'))
        with patch.object(dv, 'overpass', return_value=t10.OSMDATA): p.tick(d)
        with patch.object(d, 'ollama', side_effect=fake): p.tick(d)
        x = d.action(dict(op='campaign', mode='d10', sub='list', tier=''))['prospects'][0]
        self.assertEqual(x['status'], 'Enterprise · Agent 13'); self.assertIsNone(x['fid'])

if __name__ == '__main__': unittest.main()
