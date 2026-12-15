"""Phase 2 tests: Agents 06, 07, 08 and the Python-enforced outreach rules. No network, Ollama or Gmail (SMTP is mocked)."""
import desk as d, outreach as o, agents as ag, models as mm, intelligence, discovery as dv
import tempfile, unittest, json, time, smtplib
from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path
from unittest.mock import patch, MagicMock

BODY = 'Hi Maria,\n\nI saw on your site that your estimating team replies to drawings by email.\n\nAt OmniDesk, we could set up a quote intake that keeps each request in one place.\n\nWould a short example with a sample drawing help?'
def model(followup='', review=True, subjects=None):
    calls = []
    def run(name, prompt, limit=220, schema=None):
        calls.append(prompt[:60])
        if 'subject lines' in prompt: return json.dumps(dict(subjects=subjects or ['Quote requests at Lone Star Precision', 'x']))
        if prompt.startswith('Write follow-up'): return followup
        if 'Return JSON {"pass"' in prompt: return json.dumps({'pass': review, 'reason': 'ok' if review else 'Adds nothing new'})
        return '{}'
    return run, calls

class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        d.HOME = Path(tmp.name); d.init(); d.account = 'owner@omnipro.example.net'; d.password = 'x' * 16; d.enabled = True; d.scan = d.now()
        d.action(dict(op='settings', postal='100 Main St, Dallas TX 75201'))
        self.smtp = MagicMock()
        for t in [patch.object(d, 'smtp', return_value=self.smtp), patch.object(mm, 'loaded', return_value=[]),
                  patch.object(mm, 'installed', return_value={'qwen3.5:4b', 'qwen3.5:9b'}), patch.object(o, 'next_open', lambda t, z: t)]:
            t.start(); self.addCleanup(t.stop)
    def prospect(self, domain='lonestarprecision.com', email='sales@lonestarprecision.com', state='TX', size='small', name='Maria Delgado', fid=1):
        with d.db() as c:
            c.execute("insert into finds(id,channel,title,url,evidence,published,added,score,why,stage) values(?,'Direct',?,?,?,0,?,70,'','Review')",
                      (fid, 'Lone Star • Manufacturing', f'https://{domain}/request-a-quote', 'Send your drawings and quantities and our estimating team will reply with pricing.', d.now()))
            c.execute("insert into d10_prospects(domain,company,website,segment,size,state,city,score,tier,quote,status,fid,discovered,updated) values(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                      (domain, 'Lone Star Precision', f'https://{domain}/', 'Manufacturing', size, state, 'Garland', 72, 'Qualified', 'Send your drawings and our estimating team will reply.', 'In pipeline', fid, d.now(), d.now()))
            c.execute("insert into contacts(domain,name,title,email,role,rank,source_url,verified,active,created) values(?,?,?,?,?,?,?,1,1,?)",
                      (domain, name, 'President', email, 'Owner or executive', 1, f'https://{domain}/about', d.now()))
            c.execute("insert into contacts(domain,email,role,rank,source_url,verified,active,created) values(?,?,?,?,?,0,0,?)",
                      (domain, 'owner@gmail.com', 'Unnamed mailbox', 3, f'https://{domain}/', d.now()))
            info = dict(version='8.0', service='lead capture and follow-up', quote='Send your drawings and our estimating team will reply.', reason='Quote intake by email', intent='local')
            c.execute("insert into work7(fid,track,state,info,updated) values(?,'Local','Draft ready',?,?)", (fid, json.dumps(info), d.now()))
            c.execute('insert into drafts6 values(?,?,?,?)', (fid, BODY, 'facts', 'stamp'))
            c.execute("insert into reviews8 values(?,?,'[]')", (fid, intelligence.digest(BODY)))
    def lead(self, email='buyer@acme-co.com', company='Acme'):
        d.action(dict(op='add', email=email, company=company, need='Website rebuild', channel='Direct'))
        with d.db() as c: return c.execute('select * from leads where email=?', (email,)).fetchone()
    def send(self, lid, subject='Quick idea', body='Hello there, a short note.'):
        d.action(dict(op='queue', id=lid, subject=subject, body=body))
        with d.db() as c: c.execute("update mail set due=0 where state='Queued'")
        d.scan = d.now(); d.deliver()
    def mail(self):
        with d.db() as c: return [dict(r) for r in c.execute('select * from mail order by id')]

class Rules(Base):
    def test_suppression_permanent(self):
        l = self.lead()
        with d.db() as c: d.stop(c, l['id'], 'Blocked')
        with d.db() as c: self.assertEqual(o.suppressed(c, 'BUYER@acme-co.com'), 'Unsubscribed')
        with d.db() as c: c.execute("update leads set status='New' where id=?", (l['id'],))   # even if the status were reset
        with self.assertRaisesRegex(ValueError, 'Suppressed'): d.action(dict(op='queue', id=l['id'], subject='Hi', body='Hello'))
    def test_suppressed_after_queue_is_cancelled_at_send(self):
        l = self.lead(); d.action(dict(op='queue', id=l['id'], subject='Hi', body='Hello'))
        with d.db() as c: c.execute('update mail set due=0'); c.execute("insert into suppression values('buyer@acme-co.com','Owner','owner',1)")
        d.deliver(); self.smtp.send_message.assert_not_called()
        self.assertEqual(self.mail()[0]['state'], 'Cancelled')
    def test_inbox_checked_right_before_send(self):
        l = self.lead(); d.action(dict(op='queue', id=l['id'], subject='Hi', body='Hello'))
        with d.db() as c: c.execute('update mail set due=0')
        d.scan = d.now() - 120; d.deliver(); self.smtp.send_message.assert_not_called()
        self.assertIn('fresh inbox', d.delivery_note)
        d.scan = d.now(); d.deliver(); self.smtp.send_message.assert_called_once()
        m = self.mail()[0]; self.assertEqual((m['state'], m['agent'], m['approved']), ('Accepted', 'owner', 'owner'))
        self.assertIn('unsubscribe', self.smtp.send_message.call_args[0][0]['List-Unsubscribe'])
    def test_daily_cap_and_warmup(self):
        now = d.now()
        with d.db() as c:
            self.assertEqual(o.daily_cap(c, now)['cap'], 10)
            c.execute("insert into mail(lid,state,sent) values(1,'Accepted',?)", (now - 15 * 86400,))     # first send 15 days ago: week 3
            self.assertEqual((o.daily_cap(c, now)['cap'], o.daily_cap(c, now)['week']), (20, 3))
            c.execute("update settings set v='12' where k='out_cap'"); self.assertEqual(o.daily_cap(c, now)['cap'], 12)
            c.execute("update mail set sent=? where id=1", (now - 400 * 86400,)); c.execute("update settings set v='500' where k='out_cap'")
            self.assertEqual(o.daily_cap(c, now)['cap'], 295)
        with self.assertRaisesRegex(ValueError, '1-500'): d.action(dict(op='outreach', sub='cap', value=900))
        with d.db() as c:
            c.execute('delete from mail')
            for k in range(10): c.execute("insert into mail(lid,state,sent) values(99,'Accepted',?)", (now - 60 - k,))
        l = self.lead(); d.action(dict(op='queue', id=l['id'], subject='Hi', body='Hello'))
        with d.db() as c: c.execute("update mail set due=0 where state='Queued'"); c.execute("update mail set sent=sent-700 where state='Accepted'")
        d.deliver(); self.smtp.send_message.assert_not_called(); self.assertIn('Daily cap reached (10/10', d.delivery_note)
    def test_business_hours_in_recipient_zone(self):
        real = Rules.real_next_open
        sat = int(datetime(2026, 12, 12, 11, 0, tzinfo=ZoneInfo('America/Chicago')).timestamp())
        mon9 = int(datetime(2026, 12, 14, 9, 0, tzinfo=ZoneInfo('America/Chicago')).timestamp())
        self.assertEqual(real(sat, ZoneInfo('America/Chicago')), mon9)
        tue = int(datetime(2026, 12, 15, 16, 30, tzinfo=ZoneInfo('America/Los_Angeles')).timestamp())
        self.assertEqual(datetime.fromtimestamp(real(tue, ZoneInfo('America/Los_Angeles')), ZoneInfo('America/Los_Angeles')).strftime('%a %H:%M'), 'Wed 09:00')
        wed = int(datetime(2026, 12, 16, 10, 0, tzinfo=ZoneInfo('America/New_York')).timestamp()); self.assertEqual(real(wed, ZoneInfo('America/New_York')), wed)
        self.prospect(state='CA')
        with d.db() as c:
            lead = dict(id=0, email='sales@lonestarprecision.com', need=''); c.execute("update finds set lid=0 where id=1")
            self.assertEqual(o.tz_for(c, lead)[1], 'America/Los_Angeles')
            self.assertEqual(o.tz_for(c, dict(id=5, email='x@unknown.com', need='Web'))[1:], ('America/Chicago', 'state unknown · Central time used'))
        # closed window: the message is deferred, not sent
        with patch.object(o, 'next_open', lambda t, z: t + 3600):
            l = self.lead(); d.action(dict(op='queue', id=l['id'], subject='Hi', body='Hello'))
            with d.db() as c: c.execute('update mail set due=0')
            d.deliver(); self.smtp.send_message.assert_not_called(); self.assertGreater(self.mail()[0]['due'], d.now() + 3000)
    def test_auto_pause_bounce_rate(self):
        now = d.now()
        with d.db() as c:
            for k in range(20):
                c.execute("insert into leads(company,email,status,need) values('C',?,?,'x')", (f'p{k}@c{k}.com', 'Bounce' if k == 0 else 'Contacted'))
                c.execute("insert into mail(lid,state,sent) values(last_insert_rowid(),'Accepted',?)", (now - 86400 * 2,))
            self.assertIn('Bounce rate 5%', o.autopause_reason(c, now))
        l = self.lead(); d.action(dict(op='queue', id=l['id'], subject='Hi', body='Hello'))
        with d.db() as c: c.execute("update mail set due=0 where state='Queued'")
        d.deliver(); self.smtp.send_message.assert_not_called()
        with d.db() as c: self.assertTrue(ag.mail_held(c))
        self.assertFalse(d.enabled)
        with self.assertRaisesRegex(ValueError, 'held'): d.action(dict(op='toggle', on=True))
    def test_auto_pause_spam_complaint(self):
        l = self.lead()
        with d.db() as c:
            c.execute("insert into conversations(lid,token,sender,subject,body,received) values(?,'t','x','Re','I have reported this as spam.',?)", (l['id'], d.now()))
            self.assertIn('spam', o.autopause_reason(c, d.now()))
    def test_auto_pause_auth_error(self):
        l = self.lead(); d.action(dict(op='queue', id=l['id'], subject='Hi', body='Hello'))
        with d.db() as c: c.execute('update mail set due=0')
        self.smtp.send_message.side_effect = smtplib.SMTPAuthenticationError(535, b'bad')
        d.deliver()
        with d.db() as c: self.assertTrue(ag.mail_held(c)); self.assertIn('authentication', c.execute("select msg from events where msg like 'Outgoing mail held%'").fetchone()[0])
        self.assertEqual(self.mail()[0]['state'], 'Failed')
    def test_one_sequence_per_company(self):
        a = self.lead('anna@acme-co.com'); b = self.lead('ben@acme-co.com', 'Acme Co')
        self.send(a['id'])
        with d.db() as c: self.assertEqual(c.execute('select company,step,state from sequences').fetchone()[:], ('acme-co.com', 0, 'Active'))
        with self.assertRaisesRegex(ValueError, 'already has an outreach sequence'): d.action(dict(op='queue', id=b['id'], subject='Hi', body='Hello'))
        g1 = self.lead('one@gmail.com', 'One'); g2 = self.lead('two@gmail.com', 'Two')            # free-mail: per address, not per domain
        self.send(g1['id']); d.action(dict(op='queue', id=g2['id'], subject='Hi', body='Hello'))
    def test_discovery_recipient_must_be_verified_contact(self):
        self.prospect()
        with d.db() as c:
            c.execute("insert into leads(company,email,need,status) values('Lone Star','owner@gmail.com','x','New')")
            lid = c.execute("select id from leads where email='owner@gmail.com'").fetchone()[0]; c.execute('update finds set lid=? where id=1', (lid,))
            self.assertIn('Not the published contact', o.recipient_problem(c, c.execute('select * from leads where id=?', (lid,)).fetchone()))
            self.assertIn('Not a person', o.recipient_problem(c, dict(id=777, email='noreply@x.com', status='New', need='')))

class Agents0607(Base):
    def test_greeting_and_tone(self):
        self.prospect(size='enterprise')
        with d.db() as c: g = o.greeting(c, 1)
        self.assertIn('"Hi Maria,"', g); self.assertIn('formal', g)
        with d.db() as c: c.execute("update contacts set name='' where active=1"); c.execute("update d10_prospects set size='small'")
        with d.db() as c: g = o.greeting(c, 1)
        self.assertIn('Hi Lone Star Precision team,', g); self.assertIn('business owner', g)
    def test_subject_rules(self):
        for s in ['FREE audit!!!', 'Re: our call', 'URGENT', 'x' * 70, 'Guaranteed growth for you']: self.assertFalse(o.subject_ok(s), s)
        self.assertTrue(o.subject_ok('Quote requests at Lone Star Precision'))
        run, _ = model(subjects=['Act now!', 'Boost your sales 100%'])
        with patch.object(d, 'ollama', side_effect=run): s, by = o.subject(d, 'Lone Star Precision', 'lead capture and follow-up', 'q', 'b')
        self.assertEqual(by, 'Python fallback'); self.assertTrue(o.subject_ok(s))
    def test_prepare_approve_queue_send(self):
        self.prospect(); run, _ = model()
        with patch.object(d, 'ollama', side_effect=run): self.assertEqual(o.tick(d), 1)
        st = d.action(dict(op='outreach', sub='status'))
        ap = st['approvals'][0]
        self.assertEqual((ap['state'], ap['email'], ap['subject'], ap['agent']), ('Waiting', 'sales@lonestarprecision.com', 'Quote requests at Lone Star Precision', '06'))
        with d.db() as c: self.assertEqual(c.execute('select lid from finds where id=1').fetchone()[0], ap['lid'])
        self.assertFalse(self.mail())                                              # nothing is queued without approval
        with self.assertRaisesRegex(ValueError, 'cannot be edited'): d.action(dict(op='outreach', sub='approve', id=ap['id'], body='changed'))
        self.assertEqual(d.action(dict(op='outreach', sub='approve', id=ap['id'])), 'Queued')
        m = self.mail()[0]; self.assertEqual((m['agent'], m['approved'], m['state']), ('06', 'owner', 'Queued'))
        with d.db() as c: c.execute('update mail set due=0')
        d.scan = d.now(); d.deliver(); self.smtp.send_message.assert_called_once()
        with d.db() as c: s = c.execute('select * from sequences').fetchone()
        self.assertEqual((s['company'], s['tz'], s['step']), ('lonestarprecision.com', 'America/Chicago', 0))
        self.assertAlmostEqual(s['next_due'], s['started'] + 3 * 86400, delta=2)
    def test_prepare_without_gmail_marks_approved(self):
        self.prospect(); run, _ = model(); d.account = d.password = ''
        with patch.object(d, 'ollama', side_effect=run): o.tick(d)
        ap = d.action(dict(op='outreach', sub='status'))['approvals'][0]
        self.assertIn('Gmail', d.action(dict(op='outreach', sub='approve', id=ap['id'])))
    def test_autonomy_gate(self):
        st = d.action(dict(op='outreach', sub='status'))['autonomy']
        self.assertEqual((st['on'], st['unlocked'], st['approved'], st['needed']), (False, False, 0, 20))
        with self.assertRaisesRegex(ValueError, 'unlocks after 20'): d.action(dict(op='outreach', sub='autonomy', on=True, confirm='AUTONOMOUS'))
        with d.db() as c:
            for k in range(20): c.execute("insert into mail(lid,state,sent,approved,mid) values(1,'Accepted',1,'owner',?)", (f'<{k}@x>',))
            for k in range(19): c.execute("insert into reviews8 values(?,?,'[]')", (100 + k, str(k)))
            c.execute("insert into reviews8 values(200,'z','[\"bad\"]')")
            self.assertEqual((o.autonomy(c)['unlocked'], o.autonomy(c)['passRate']), (True, 0.95))
        with self.assertRaisesRegex(ValueError, 'AUTONOMOUS'): d.action(dict(op='outreach', sub='autonomy', on=True))
        d.action(dict(op='outreach', sub='autonomy', on=True, confirm='AUTONOMOUS'))
        with d.db() as c:
            self.assertTrue(o.autonomy(c)['on'])
            c.execute("insert into reviews8 values(300,'a','[\"x\"]')"); c.execute("insert into reviews8 values(301,'b','[\"x\"]')")
            self.assertFalse(o.autonomy(c)['on'])                                   # pass rate fell under 90%: autonomy turns itself off
    def test_autonomous_prepare_queues(self):
        self.prospect(); run, _ = model()
        with patch.object(o, 'autonomy', return_value=dict(on=True)), patch.object(d, 'ollama', side_effect=run): o.tick(d)
        m = self.mail()[0]; self.assertEqual((m['approved'], m['agent']), ('autonomous', '06'))
        d.enabled = False; d.deliver(); self.smtp.send_message.assert_not_called()          # sending is still the owner's switch
    def test_paused_agents_and_mail_hold(self):
        self.prospect(); run, _ = model()
        d.action(dict(op='agents', sub='stop', agent='07'))
        with patch.object(d, 'ollama', side_effect=run): self.assertEqual(o.tick(d), 0)
        d.action(dict(op='agents', sub='start', agent='07')); d.action(dict(op='agents', sub='researchonly'))
        l = self.lead(); d.action(dict(op='queue', id=l['id'], subject='Hi', body='Hello'))
        with d.db() as c: c.execute('update mail set due=0')
        d.deliver(); self.smtp.send_message.assert_not_called()

class Agent08(Base):
    def started(self, days):
        self.prospect(); run, _ = model()
        with patch.object(d, 'ollama', side_effect=run): o.tick(d)
        ap = d.action(dict(op='outreach', sub='status'))['approvals'][0]; d.action(dict(op='outreach', sub='approve', id=ap['id']))
        with d.db() as c: c.execute('update mail set due=0')
        d.scan = d.now(); d.deliver()
        with d.db() as c:
            c.execute('update sequences set started=started-?,next_due=next_due-?', (days * 86400, days * 86400))
            c.execute('update mail set sent=sent-?', (days * 86400,))
            return c.execute('select * from sequences').fetchone()
    FU = 'One more thought on your quote intake: when a drawing arrives without quantities, a short form could ask for them before estimating starts. How does your team handle incomplete requests today?'
    def test_followup_drafted_reviewed_and_queued_in_thread(self):
        s = self.started(3); run, calls = model(self.FU)
        with patch.object(d, 'ollama', side_effect=run): o.tick(d)
        f = d.action(dict(op='outreach', sub='status'))['followups'][0]
        self.assertEqual((f['step'], f['state'], f['subject']), (1, 'Reviewed', 'Re: Quote requests at Lone Star Precision'))
        with patch.object(d, 'ollama', side_effect=run): o.tick(d)                  # due now, autonomy off: waits for the owner
        f = d.action(dict(op='outreach', sub='status'))['followups'][0]; self.assertEqual(f['state'], 'Waiting owner')
        d.action(dict(op='outreach', sub='followup', id=f['id']))
        m = self.mail()[-1]; self.assertEqual((m['agent'], m['thread'], m['step'], m['state']), ('08', s['thread'], 1, 'Queued'))
        with d.db() as c: c.execute('update mail set due=0 where id=?', (m['id'],))
        self.smtp.reset_mock(); d.scan = d.now(); d.deliver()
        sent = self.smtp.send_message.call_args[0][0]
        self.assertEqual((sent['In-Reply-To'], sent['Subject']), (s['thread'], 'Re: Quote requests at Lone Star Precision'))
        with d.db() as c: s2 = c.execute('select * from sequences').fetchone()
        self.assertEqual(s2['step'], 1); self.assertAlmostEqual(s2['next_due'], s2['started'] + 7 * 86400, delta=2)
    def test_repeated_followup_fails_review(self):
        self.started(3); run, _ = model(BODY)
        with patch.object(d, 'ollama', side_effect=run): o.tick(d)
        f = d.action(dict(op='outreach', sub='status'))['followups'][0]
        self.assertEqual(f['state'], 'Needs revision'); self.assertIn('Repeats earlier', f['issues'])
        with self.assertRaisesRegex(ValueError, 'passed review'): d.action(dict(op='outreach', sub='followup', id=f['id']))
        with d.db() as c: c.execute('update followups set created=created-3600')
        run, calls = model(self.FU)
        with patch.object(d, 'ollama', side_effect=run): o.tick(d)                  # one automatic redraft, with the reviewer's notes
        f = d.action(dict(op='outreach', sub='status'))['followups'][0]
        self.assertEqual((f['state'], f['attempts']), ('Reviewed', 2)); self.assertTrue(any('Fix these reviewer notes' in x or x.startswith('Write follow-up') for x in calls))
    def test_reply_stops_sequence(self):
        s = self.started(3)
        with d.db() as c:
            c.execute("insert into conversations(lid,token,sender,subject,body,received,intent) values(?,'t','x','Re','Sounds good, call me',?,'Interested')", (s['lid'], d.now()))
            c.execute("update leads set status='Replied' where id=?", (s['lid'],))
        run, calls = model(self.FU)
        with patch.object(d, 'ollama', side_effect=run): o.tick(d)
        with d.db() as c: self.assertEqual(c.execute('select state from sequences').fetchone()[0], 'Replied')
        self.assertFalse([x for x in calls if x.startswith('Write follow-up')])
    def test_out_of_office_reschedules(self):
        s = self.started(3)
        with d.db() as c:
            c.execute("insert into conversations(lid,token,sender,subject,body,received,intent) values(?,'t','x','Auto','I am out of the office until Monday',?,'Away')", (s['lid'], d.now()))
            c.execute("update leads set status='Replied' where id=?", (s['lid'],))
        with patch.object(d, 'ollama', side_effect=model(self.FU)[0]): o.tick(d)
        with d.db() as c:
            r = c.execute('select * from sequences').fetchone(); self.assertEqual(r['state'], 'Active')
            self.assertGreaterEqual(r['next_due'], d.now() + 7 * 86400 - 5); self.assertEqual(c.execute('select status from leads where id=?', (s['lid'],)).fetchone()[0], 'Contacted')
    def test_optout_stops_and_close_day_15(self):
        s = self.started(3)
        with d.db() as c: d.stop(c, s['lid'], 'Blocked')
        with patch.object(d, 'ollama', side_effect=model(self.FU)[0]): o.tick(d)
        with d.db() as c: self.assertEqual(c.execute('select state from sequences').fetchone()[0], 'Opted out')
        with d.db() as c: c.execute("update sequences set state='Active',step=3,started=?,next_due=0", (d.now() - 16 * 86400,)); c.execute("update leads set status='Contacted'"); c.execute('delete from suppression')
        with patch.object(d, 'ollama', side_effect=model(self.FU)[0]): o.tick(d)
        with d.db() as c: self.assertEqual(c.execute('select state,reason from sequences').fetchone()[:], ('Closed', 'No reply by day 15'))
    def test_registry(self):
        a = {x['id']: x for x in d.action(dict(op='agents', sub='dashboard'))['agents']}
        self.assertEqual({k: a[k]['build'] for k in ('06', '07', '08')}, dict.fromkeys(('06', '07', '08'), 'Built'))

Rules.real_next_open = staticmethod(o.next_open)
if __name__ == '__main__': unittest.main()
