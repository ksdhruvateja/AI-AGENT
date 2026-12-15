"""Tests for Agent 16 bid-alert emails (Gmail, read-only) and Agent 15's Texas vendor registration list. No network or Gmail."""
import desk as d, procurement as pr, agents as ag, models as mm, chief as ch
import tempfile, unittest, json, time
from pathlib import Path
from email.message import EmailMessage
from unittest.mock import patch

def mail(sender, subject, body, html=False):
    m = EmailMessage(); m['From'] = sender; m['To'] = 'owner@omnipro.example.net'; m['Subject'] = subject; m['Message-ID'] = f'<{time.time_ns()}@x>'
    m.set_content(body, subtype='html' if html else 'plain'); return m
DUE = 'Closing Date: January 15, 2027 2:00 PM'
HTML = f'''<html><body><p>New opportunities matching your commodity codes</p>
<p><a href="https://www.bidnetdirect.com/texas/dallascounty/solicitations/RFP-2027-014">RFP 2027-014 CRM and Customer Portal Implementation</a></p>
<p>Agency: Dallas County</p><p>{DUE}</p>
<p><a href="https://www.bidnetdirect.com/texas/solicitations/IFB-88">IFB 88 Asphalt Paving Services</a></p><p>Closing Date: February 2, 2027</p>
<p><a href="https://www.bidnetdirect.com/unsubscribe?u=1">Unsubscribe</a> <a href="https://www.bidnetdirect.com/login">Log in</a></p></body></html>'''
PLAIN = '''IonWave bid notification

RFQ 27-301 Website Redesign and Hosting
https://cityofexample.ionwave.net/SourcingEvents.aspx?SourceEventId=301
Due: 01/20/2027

Manage preferences: https://cityofexample.ionwave.net/preferences
'''

class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        d.HOME = Path(tmp.name); d.init(); d.account = 'owner@omnipro.example.net'
        for t in [patch.object(mm, 'loaded', return_value=[]), patch.object(mm, 'installed', return_value={'qwen3.5:4b', 'qwen3.5:9b'}),
                  patch.object(d, 'ollama', side_effect=OSError('no model in tests'))]:
            t.start(); self.addCleanup(t.stop)
    def bids(self):
        with d.db() as c: return [dict(r) for r in c.execute('select * from bids16 order by id')]
    def take(self, m):
        with d.db() as c: d.incoming(c, m, True)

class AlertEmails(Base):
    def test_html_alert_saved_with_decision(self):
        self.take(mail('Dallas County via BidNet <notices@bidnetdirect.com>', 'New bids', HTML, html=True))
        b = {x['title']: x for x in self.bids()}
        self.assertEqual(len(b), 2)                                               # unsubscribe and login links ignored
        crm = b['RFP 2027-014 CRM and Customer Portal Implementation']
        self.assertEqual((crm['via'], crm['agency'], crm['status']), ('email', 'Dallas County', 'Open'))
        self.assertTrue(crm['due']); self.assertIn('Bid', crm['decision'])
        self.assertTrue(b['IFB 88 Asphalt Paving Services']['decision'].startswith('No-bid'))
        with d.db() as c:
            self.assertEqual(c.execute("select count(*) from leads").fetchone()[0], 0)          # not a lead, not a reply
            self.assertTrue(c.execute("select 1 from registrations15 where portal='BidNet Direct'").fetchone())
            self.assertEqual(c.execute("select state from tasks where agent='16' and kind='alert email'").fetchone()[0], 'Done')
    def test_plain_alert_and_duplicates(self):
        m = mail('IonWave <noreply@ionwave.net>', 'Bid notification', PLAIN)
        self.take(m); self.take(mail('IonWave <noreply@ionwave.net>', 'Bid notification', PLAIN))
        b = self.bids(); self.assertEqual(len(b), 1)
        self.assertEqual(b[0]['title'], 'RFQ 27-301 Website Redesign and Hosting'); self.assertTrue(b[0]['due'])
    def test_federal_and_other_senders_ignored(self):
        self.take(mail('BidNet <notices@bidnetdirect.com>', 'New', '<a href="https://sam.gov/opp/1">RFP 1 Software for Department of Defense</a>', html=True))
        self.take(mail('Someone <someone@example.com>', 'RFP 5 Website', 'RFP 5 Website\nhttps://example.com/bid/5'))
        self.assertEqual(self.bids(), [])
    def test_switch_off_and_agent_stopped(self):
        with d.db() as c: sid = c.execute("select id from proc_sources where url='gmail:alerts'").fetchone()[0]
        d.action(dict(op='procurement', sub='togglesource', id=sid))
        self.take(mail('IonWave <noreply@ionwave.net>', 'x', PLAIN)); self.assertEqual(self.bids(), [])
        d.action(dict(op='procurement', sub='togglesource', id=sid)); d.action(dict(op='agents', sub='stop', agent='16'))
        self.take(mail('IonWave <noreply@ionwave.net>', 'x', PLAIN)); self.assertEqual(self.bids(), [])
    def test_tick_never_fetches_email_items_or_the_gmail_source(self):
        self.take(mail('IonWave <noreply@ionwave.net>', 'x', PLAIN))
        with d.db() as c: c.execute("update proc_sources set active=0 where kind!='email'"); c.execute('update bids16 set checked=1')
        with patch('discovery.get', side_effect=AssertionError('fetched')): pr.tick(d)
    def test_portals_listed(self):
        for s, want in (('a@bidnetdirect.com', 'BidNet Direct'), ('x@mail.bonfirehub.com', 'Bonfire'), ('n@procurement.opengov.com', 'OpenGov Procurement'),
                        ('b@demandstar.com', 'DemandStar'), ('c@ionwave.net', 'IonWave'), ('d@gmail.com', '')):
            self.assertEqual(pr.alert_portal(s), want)

class Dates(unittest.TestCase):
    def test_fallback_dates_are_central_time(self):
        import extras as x
        from datetime import datetime
        from zoneinfo import ZoneInfo
        ct = ZoneInfo('America/Chicago')
        with patch.dict(x.HAVE, {'dateparser': None}):
            got = [d for _, d in x.find_dates('Closing Date: January 15, 2027 2:00 PM. Questions by 12/20/2026.')]
        self.assertEqual(got, [datetime(2027, 1, 15, 14, 0, tzinfo=ct), datetime(2026, 12, 20, 0, 0, tzinfo=ct)])
        if x.HAVE['dateparser']:                                                        # same answer as dateparser on this machine
            self.assertEqual(x.find_dates('Closing Date: January 15, 2027 2:00 PM')[0][1], datetime(2027, 1, 15, 14, 0, tzinfo=ct))

class Mailto(Base):
    def test_percent_encoded_mailto(self):
        import discovery as dv
        page = '<a href="mailto:%20service@ronsfoods.com">Request</a> <a href="mailto:Sales%40ronsfoods.com?subject=Hi">x</a> Email 41Ave@ronsfoods.com'
        e = dv.extract({'https://ronsfoods.com/': page}, 'https://ronsfoods.com/')['emails']
        self.assertIn('service@ronsfoods.com', e); self.assertIn('sales@ronsfoods.com', e); self.assertIn('41ave@ronsfoods.com', e)
        self.assertFalse([x for x in e if x.startswith('20')])
    def test_saved_contacts_repaired_once(self):
        with d.db() as c:
            c.execute("delete from settings where k='p7_mailto'")
            c.execute("insert into contacts(domain,email,role,rank,active,created) values('r.com','20service@r.com','Generic inbox',4,1,1)")
            c.execute("insert into contacts(domain,email,role,rank,active,created) values('r.com','service@r.com','Generic inbox',4,0,1)")
            c.execute("insert into contacts(domain,email,role,rank,active,created) values('q.com','20main@q.com','Generic inbox',4,1,1)")   # no real twin: kept
        d.init()
        with d.db() as c: r = sorted(tuple(x) for x in c.execute('select email,active from contacts'))
        self.assertEqual(r, [('20main@q.com', 1), ('service@r.com', 1)])

class Texas(Base):
    def test_list_and_owner_marks(self):
        r = d.action(dict(op='procurement', sub='status'))['texas']
        self.assertEqual(len(r), len(pr.TEXAS)); self.assertTrue(all(x['url'].startswith('https://') and x['fee'] for x in r))
        self.assertFalse(any(pr.federal(x['url']) for x in r))
        d.action(dict(op='procurement', sub='texas', name='Texas HUB certification', state='Registered'))
        with self.assertRaisesRegex(ValueError, 'Unknown registration'): d.action(dict(op='procurement', sub='texas', name='SAM.gov', state='Registered'))
        with self.assertRaisesRegex(ValueError, 'Unknown state'): d.action(dict(op='procurement', sub='texas', name='Texas HUB certification', state='Submitted'))
        r = {x['name']: x for x in d.action(dict(op='procurement', sub='status'))['texas']}
        self.assertEqual(r['Texas HUB certification']['state'], 'Registered')
    def test_setup_keeps_owner_state(self):
        d.action(dict(op='procurement', sub='texas', name='DemandStar', state='In progress'))
        d.init()
        with d.db() as c: self.assertEqual(c.execute("select state from tx_registrations where name='DemandStar'").fetchone()[0], 'In progress')

if __name__ == '__main__': unittest.main()
