from contextlib import closing
import desk as d, tempfile, unittest, sqlite3, json, threading, urllib.request, urllib.error
from pathlib import Path
from unittest.mock import patch,MagicMock
from email.message import EmailMessage
class Checks(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        d.HOME=Path(tmp.name);d.init();d.account='sender@example.org';d.password='dummy';d.enabled=True
        d.action(dict(op='settings',name='Account Owner',postal='Sample address'))
        with d.db() as c:c.execute("insert or replace into settings values('search7','1')")   # these tests cover the search-engine campaign code, off by default since the pre-Phase-2 fixes
        self.contact=dict(op='add',email='test@example.org',company='Test',need='web')
        d.action(self.contact)
        self.msg=dict(op='queue',id=1,subject='Hi',body='Hello')
        self.smtp=MagicMock();p=patch.object(d,'smtp',return_value=self.smtp);p.start();self.addCleanup(p.stop)
        # Phase 2 time and inbox rules are covered in check_p2.py; these delivery tests run with the business-hours window open and a fresh inbox check.
        import outreach
        for k,v in (('next_open',lambda t,z:t),('inbox_fresh',lambda a:True)):q=patch.object(outreach,k,v);q.start();self.addCleanup(q.stop)
    def due(self):
        d.action(self.msg)
        with d.db() as c:c.execute('update mail set due=0')
    def state(self):return d.action(dict(op='state'))
    def test_duplicate(self):
        with self.assertRaises(ValueError):d.action(self.contact)
        self.due()
        with self.assertRaises(ValueError):d.action(self.msg)
    def test_accepted(self):
        self.due();d.deliver();d.deliver()
        self.smtp.send_message.assert_called_once()
        msg=self.smtp.send_message.call_args.args[0]
        self.assertIn('Account Owner',str(msg['From']))
        self.assertIn('Account Owner | OmniDesk',msg.get_content())
        self.assertEqual(self.state()['leads'][0]['status'],'Contacted')
        d.action(dict(self.msg,body='Checking in'))
        self.assertGreater(self.state()['mail'][0]['due'],d.now()+250000)
    def test_replies(self):
        self.due()
        for text,status in [('Yes, tomorrow','Replied'),('Please unsubscribe','Blocked')]:
            m=EmailMessage();m['From']='test@example.org';m.set_content(text)
            with d.db() as c:d.incoming(c,m)
            self.assertEqual(self.state()['leads'][0]['status'],status)
        d.deliver();self.smtp.send_message.assert_not_called()
        self.assertEqual(self.state()['mail'][0]['state'],'Cancelled')
    def test_unknown(self):
        self.due();self.smtp.send_message.side_effect=TimeoutError()
        d.deliver();d.deliver()
        self.assertFalse(d.enabled);self.assertEqual(self.state()['mail'][0]['state'],'Uncertain')
        self.smtp.send_message.assert_called_once()
    def test_restart(self):
        self.due()
        with d.db() as c:c.execute("update mail set state='Sending'")
        d.init()
        self.assertEqual(self.state()['mail'][0]['state'],'Uncertain')
    def test_backup(self):
        self.due()
        path=Path(d.action(dict(op='backup')))
        with closing(sqlite3.connect(path)) as c:
            self.assertEqual(c.execute('pragma integrity_check').fetchone()[0],'ok')
            self.assertEqual(c.execute('select state from mail').fetchone()[0],'Cancelled')
        path.unlink()
        self.assertEqual(self.state()['mail'][0]['state'],'Queued')
    def test_closed_handles(self):
        active=[]
        original=sqlite3.connect
        def track(*args,**kw):
            handle=original(*args,**kw)
            active.append(handle)
            return handle
        with patch.object(sqlite3,'connect',side_effect=track):
            self.test_backup()
        for handle in active:
            with self.assertRaises(sqlite3.ProgrammingError):
                handle.execute('select 1')
    def test_wrong_sender(self):
        self.due();d.account='other@example.org';d.deliver();self.smtp.send_message.assert_not_called()
    def test_connect_and_poll(self):
        self.due()
        m=EmailMessage();m['From']='test@example.org';m.set_content('Please remove me')
        with patch.object(d.imaplib,'IMAP4_SSL') as im:
            box=im.return_value.__enter__.return_value
            box.select.return_value=('OK',[b'1'])
            box.response.return_value=('OK',[b'5'])
            box.uid.side_effect=[('OK',[b'30']),('OK',[(b'msg',m.as_bytes())]),('OK',[b'30'])]
            d.action(dict(op='connect',email='sender@example.org',password='Z'*16))
            d.inbox()
            self.assertFalse(d.enabled)
            self.assertEqual(self.state()['mail'][0]['state'],'Cancelled')
            self.assertEqual(self.state()['leads'][0]['status'],'Blocked')
            self.assertNotIn('Z'*16,json.dumps(self.state()))
            self.assertEqual(box.uid.call_count,3)
    def test_rescan(self):
        self.due();d.deliver()
        m=EmailMessage();m['From']='test@example.org';m['Message-ID']='<reply@example.org>'
        m['In-Reply-To']=self.state()['mail'][0]['mid'];m.set_content('Can we meet next week?')
        with patch.object(d.imaplib,'IMAP4_SSL') as im:
            box=im.return_value.__enter__.return_value
            box.list.return_value=('OK',[b'(\\All) "/" "[Gmail]/All Mail"'])
            box.select.return_value=('OK',[b'10'])
            box.uid.side_effect=[('OK',[b'9']),('OK',[(b'msg',m.as_bytes())])]*2
            for _ in range(2):
                self.assertIn('All Mail',d.action(dict(op='rescan',id=1)))
            self.assertFalse(d.enabled)
            self.assertEqual(len(d.action(dict(op='replies'))),1)
            self.assertEqual(self.state()['leads'][0]['status'],'Replied')
            self.smtp.send_message.assert_called_once()
    def test_exclusive_port(self):
        with d.ExclusiveServer(('127.0.0.1',0),d.Handler) as srv:
            with self.assertRaises(OSError):
                with d.ExclusiveServer(srv.server_address,d.Handler):pass
    def thread(self,legacy=False,auto=False):
        from email.utils import formatdate
        self.due();d.deliver()
        m=EmailMessage()
        m['Message-ID']='<reply@demo.example>'
        m['In-Reply-To']=self.state()['mail'][0]['mid']
        m['Date']=formatdate(localtime=True)
        m['From']='test@example.org'
        m['Subject']='Re: Hi'
        m.set_content('Sure next week can we schedule a meet\n\nOn Saturday, Account Owner wrote:\n> Reply unsubscribe')
        d.auto_since=d.now()-1 if auto else 0
        with d.db() as c:
            if legacy:
                c.execute('insert into seen values(?)',(d.hashlib.sha256((d.account+'|'+str(m['Message-ID'])).encode()).hexdigest(),))
                d.stop(c,1,'Replied')
            d.incoming(c,m,not legacy)
            d.incoming(c,m,False)
        return m
    def test_legacy(self):
        self.thread(True)
        with patch.object(d,'ollama',side_effect=['Meeting',[0,1],'Ask for a time.']):d.analyze()
        self.assertEqual(len(self.state()['threads']),1)
        self.assertEqual(self.state()['threads'][0]['intent'],'Meeting')
        self.assertEqual(len(self.state()['mail']),1)
    def test_thread_delivery(self):
        m=self.thread()
        data=dict(op='reply',id=1,body='When?')
        d.action(data)
        with self.assertRaises(ValueError):d.action(data)
        with d.db() as c:c.execute('update mail set due=0,sent=0')
        d.deliver()
        self.assertEqual(str(self.smtp.send_message.call_args.args[0]['In-Reply-To']),str(m['Message-ID']))
        self.assertEqual(self.state()['leads'][0]['status'],'Replied')
    def test_auto(self):
        self.thread(auto=True)
        with patch.object(d,'ollama',side_effect=['Meeting',[1],'Untrusted model draft']):d.analyze()
        q=self.state()['mail'][0]
        self.assertEqual(q['state'],'Queued')
        self.assertNotIn('Untrusted',q['body'])
        d.action(dict(op='auto',on=False))
        self.assertEqual(self.state()['mail'][0]['state'],'Cancelled')
        d.auto_since=0
    def test_fallback(self):
        self.thread()
        with patch.object(d,'ollama',side_effect=TimeoutError()):d.analyze()
        self.assertIn('time zone',self.state()['threads'][0]['draft'])
        self.assertEqual(len(self.state()['mail']),1)
    def test_calendar(self):
        self.thread()
        with patch.object(d.calendar,'owner',d.account),patch.object(d.calendar,'free',side_effect=[[],[1]]),patch.object(d.calendar,'book',return_value={'hangoutLink':'meet'}) as fn:
            args=dict(op='book',id=1,t=(d.now()//1800+40)*1800)
            with self.assertRaises(ValueError):d.action(args)
            args['confirmed']=True
            with self.assertRaises(ValueError):d.action(args)
            d.action(args)
            with self.assertRaises(ValueError):d.action(args)
            fn.assert_called_once()
    def test_spam(self):
        self.due()
        with patch.object(d.imaplib,'IMAP4_SSL') as im:
            box=im.return_value.__enter__.return_value
            box.list.return_value=('OK',[b'(\\Junk) "/" "[Gmail]/Spam"'])
            box.select.return_value=('OK',[b'10'])
            box.uid.side_effect=[('OK',[b'5']),('OK',[(b'msg',b'From: test@example.org\r\nSubject: Hi\r\n\r\n')])]
            self.assertEqual(d.action(dict(op='spam')),1)
        self.assertFalse(d.enabled)
        self.assertEqual(self.state()['threads'],[])
        self.assertEqual(self.state()['mail'][0]['state'],'Cancelled')
    def test_research(self):
        self.assertFalse(any(x['active'] for x in d.action(dict(op='radar'))['watches']))
        raw=b'<rss><channel><item><title>CRM RFP</title><link>https://example.org/project</link><description>Budget and deadline</description></item></channel></rss>'
        with patch.object(d.research,'fetch',return_value=raw):
            for _ in range(2):
                d.action(dict(op='onescan',id=1))
                d.research.tick(d)
        a=d.action(dict(op='radar'))
        self.assertEqual(len(a['finds']),1)
        self.assertEqual(a['finds'][0]['score'],80)
        self.assertEqual(len(self.state()['leads']),1)
        self.assertFalse(self.state()['mail'])
        d.action(dict(op='study',id=1))
        with patch.object(d,'ollama',side_effect=['Buyer request','Review CRM requirements']):
            d.research.tick(d)
        self.assertIn('CRM requirements',d.action(dict(op='finddetail',id=1))['report'])
        args=dict(op='promote',id=1,email='test2@example.org',person='Team',company='Example',need='CRM')
        d.action(args)
        with self.assertRaises(ValueError):d.action(args)
        self.assertEqual(len(self.state()['leads']),2)
        self.assertFalse(self.state()['mail'])
        self.smtp.send_message.assert_not_called()
    def test_atom(self):
        entries=list(d.research.items(b'<feed xmlns="urn:atom"><entry><title>Partner</title><link href="https://example.org/p"/><updated>2026-12-01T10:00:00Z</updated></entry></feed>'))
        self.assertEqual(len(entries),1)
        self.assertGreater(entries[0][3],0)
    def test_source_protection(self):
        with self.assertRaises(ValueError):d.research.fetch('https://127.0.0.1/feed')
        with self.assertRaises(ValueError):d.action(dict(op='capture',title='test',url='javascript:alert(1)'))
    def test_source_failure(self):
        d.action(dict(op='switch',id=1,on=True))
        with patch.object(d.research,'fetch',side_effect=TimeoutError()):d.research.tick(d)
        a=d.action(dict(op='radar'))['watches'][0]
        self.assertIn('failed',a['result'])
        self.assertGreater(a['due'],d.now())
        d.action(dict(op='switch',id=1,on=False))
    def test_capture(self):
        args=dict(op='capture',url='https://example.org/rfp',title='Request for proposals',evidence='Web development')
        d.action(args)
        with self.assertRaises(ValueError):d.action(args)
        d.action(dict(op='archive',id=1))
        self.assertEqual(d.action(dict(op='finddetail',id=1))['stage'],'Archived')
    def item5(self):
        d.action(dict(op='capture',url='https://example.org/tender',title='Software RFP',evidence='Deadline this week'))
    def test_evidence_links(self):
        self.item5()
        d.action(dict(op='deep',mode='crawl',id=1,src='https://example.org/rfp'))
        with patch.object(d.research.ev,'request',side_effect=[(b'<p>Enterprise cloud procurement. Contact buyer@example.org</p><a href="/addendum">Amendment</a>','https://example.org/rfp'),(b'Proposals due by Monday. Submit via the vendor portal.','https://example.org/addendum')]),patch.object(d,'ollama',return_value='test'):
            d.research.tick(d)
        r=d.action(dict(op='finddetail',id=1))
        self.assertEqual(len(r['docs']),3)
        self.assertIn('buyer@example.org',r['docs'][0]['addresses'])
        self.assertIn('Submission',r['docs'][1]['extract'])
        self.assertFalse(self.state()['mail'])
    def test_review_notes(self):
        self.item5()
        d.action(dict(op='verify',id=1,Buyer='Test'))
        self.assertEqual(d.action(dict(op='finddetail',id=1))['checks']['Buyer'],'Test')
    def test_exclusion(self):
        for url in ['https://sam.gov/opp','https://API.sam.gov/test']:
            with self.assertRaises(ValueError):d.research.ev.request(url)
        with self.assertRaises(ValueError):d.action(dict(op='watch',source='SAM:software'))
        with self.assertRaises(ValueError):d.action(dict(op='capture',title='DHS releases RFP',url='https://example.org',evidence='cloud'))
    def test_upgrade(self):
        with d.db() as c:
            c.execute("insert into watches(source,active) values('SAM:cloud',1)")
            c.execute("insert into finds(title,url,evidence) values('DHS releases RFP','https://example.org','cloud')")
        d.init()
        self.assertEqual(d.action(dict(op='finddetail',id=1))['stage'],'Archived')
        self.assertFalse(any(w['source'].startswith('SAM:') for w in d.action(dict(op='radar'))['watches']))
    def test_page(self):
        d.action(dict(op='watch',source='PAGE:https://example.org/bids'))
        d.action(dict(op='onescan',id=d.action(dict(op='radar'))['watches'][-1]['id']))
        with patch.object(d.research.ev,'request',return_value=(b'<nav><a href="/rfp">CRM</a></nav><a href="/123">Software RFP</a><a href="https://sam.gov/rfp">RFP</a>','https://example.org/bids')):
            d.research.tick(d)
        self.assertEqual([x['title'] for x in d.action(dict(op='radar'))['finds']],['Software RFP'])
    def test_proposal(self):
        self.item5()
        d.action(dict(op='promote',id=1,email='buyer@example.org',company='Buyer',need='CRM'))
        p=d.action(dict(op='proposal',id=1))
        p.update(id=1,facts='Approved CRM delivery plan and milestones')
        with patch.object(d,'ollama',return_value='Delivery plan'):
            p['body']=d.action(dict(p,op='compose'))
        d.action(dict(p,op='saveproposal'))
        with self.assertRaises(ValueError):d.action(dict(p,op='dispatch'))
        self.assertFalse(self.state()['mail'])
        d.action(dict(p,op='dispatch',approved=True))
        with d.db() as c:c.execute('update mail set due=0')
        d.deliver()
        self.smtp.send_message.assert_called_once()
    def test_portal_proposal(self):
        self.item5()
        with d.db() as c:c.execute("update finds set evidence='portal only',lid=1")
        p=d.action(dict(op='proposal',id=1))
        p.update(body='Proposal',id=1,approved=True)
        d.action(dict(p,op='saveproposal'))
        with self.assertRaises(ValueError):d.action(dict(p,op='dispatch'))
    def test_auto_queue(self):
        self.item5();d.action(dict(op='automatic',on=True))
        with patch.object(d.research.ev,'request',return_value=(b'Cloud services solicitation and information about software.','https://example.org')),patch.object(d,'ollama',return_value='test'):
            d.research.tick(d)
        self.assertTrue(d.action(dict(op='finddetail',id=1))['report'])
        self.assertFalse(self.state()['mail'])
        self.smtp.send_message.assert_not_called()
    def test_read_local(self):
        self.item5()
        (d.HOME/'ResearchInbox'/'notice.txt').write_text('Solicitation No. 23 for enterprise software',encoding='utf8')
        d.action(dict(op='deep',mode='file',id=1,src='notice.txt'))
        with patch.object(d,'ollama',side_effect=TimeoutError()):d.research.tick(d)
        r=d.action(dict(op='finddetail',id=1))
        self.assertEqual(r['docs'][0]['kind'],'Local document')
        self.assertIn('unavailable',r['report'])
    def test_filter(self):
        self.item5()
        with self.assertRaises(ValueError):d.action(dict(op='deep',mode='file',id=1,src='../secret.txt'))
        with self.assertRaises(ValueError):d.research.ev.request('https://127.0.0.1/admin')
        with self.assertRaises(ValueError):d.research.ev.request('https://example.org/?token=secret')
        self.assertEqual(d.research.ev.disposition('GitLab earnings flip the AI script'),'Likely non-bid')
    def test_docx(self):
        import zipfile,io
        data=io.BytesIO()
        with zipfile.ZipFile(data,'w') as z:z.writestr('word/document.xml','<w:document xmlns:w="urn:word"><w:p><w:t>Submit by December</w:t></w:p></w:document>')
        self.assertIn('Submit by December',d.research.ev.parse(data.getvalue(),'')[0])
    def test_demo(self):
        d.action(dict(op='sample'))
        d.action(dict(op='deep',id=1,mode='file',src='SAMPLE.txt'))
        with patch.object(d,'ollama',return_value='demo'):d.research.tick(d)
        detail=d.action(dict(op='finddetail',id=1))
        self.assertIn('pat@training.example',detail['docs'][0]['addresses'])
        with self.assertRaises(ValueError):d.action(dict(op='promote',id=1,email='x@example.org',company='A',need='B'))
    def test_synthetic_label(self):
        docs=[dict(body='Fictional test data only. Buyer portal only. Publication date is unspecified.')]
        with patch.object(d,'ollama',return_value='Example brief') as mock:
            result=d.research.ev.analyze(d,docs)
            self.assertIn('Rule screening • Demo only',result)
            self.assertEqual(mock.call_count,1)
            self.assertEqual(mock.call_args.kwargs['limit'],900)
            self.assertEqual(len(d.research.ev.restrictions(docs)),3)
    def test_portal_hold(self):
        d.action(dict(op='capture',url='https://example.org/notice',title='CRM project',evidence='Submit via buyer portal only.'))
        with self.assertRaises(ValueError):d.action(dict(op='promote',id=1,email='pat@example.org',company='A',need='CRM'))
    def test_http(self):
        srv=d.ThreadingHTTPServer(('127.0.0.1',0),d.Handler)
        threading.Thread(target=srv.serve_forever,daemon=True).start()
        self.addCleanup(srv.server_close);self.addCleanup(srv.shutdown)
        u='http://127.0.0.1:'+str(srv.server_port)
        with patch.object(d,'URL',u):
            with urllib.request.urlopen(u) as response:self.assertIn(d.TOKEN,response.read().decode())
            req=urllib.request.Request(u+'/api',b'{"op":"state"}',{'Origin':u})
            with self.assertRaises(urllib.error.HTTPError) as denied:urllib.request.urlopen(req)
            with closing(denied.exception) as err:self.assertEqual(err.code,403)
            req.add_header('X-Desk',d.TOKEN)
            with urllib.request.urlopen(req) as response:data=response.read()
            self.assertNotIn(b'dummy',data);self.assertEqual(json.loads(data)['account'],d.account)
    def test_web_transport(self):
        import pipeline as p
        rss=b'<rss><channel><item><title>Acme</title><link>https://acme.org/</link></item><item><title>Blocked</title><link>https://sam.gov/</link></item></channel></rss>'
        with patch.object(d.research,'fetch',return_value=rss) as f:
            self.assertEqual(len(p.web('firm')),1)
            self.assertTrue(d.research.valid(f.call_args.args[0]))
    def test_discovery(self):
        import pipeline as p
        self.assertEqual(len(d.action(dict(op='radar'))['pilot']['campaigns']),8)
        d.action(dict(op='campaign',mode='once',id=1))
        page='Acme Services. Request a free estimate using our website form for a custom quotation. Serving all of Dallas. info@acme.org'
        signal=dict(buyer='Acme Services',quote='Request a free estimate using our website form',intent='local',service=0,reason='Connect forms to CRM.')
        with patch.object(p.intelligence,'secondary',return_value=[]),patch.object(p,'web',return_value=[['Acme Dallas roofing','https://acme.org/','Free estimate',0]]):p.tick(d)
        with patch.object(p.ev,'request',return_value=(page.encode(),'https://acme.org/')),patch.object(p,'search',return_value=[]),patch.object(d,'ollama',side_effect=[json.dumps(signal),'Customer may want a callback window. Test one form and one call.','Offer one low impact test of the intake process. Keep their existing tools.','Could we show how to route an estimate request to your team for review?','{"pass":true,"reason":"Specific and grounded"}']):p.tick(d)
        r=d.action(dict(op='insights',id=1))
        self.assertEqual(r['state'],'Draft ready',r)
        self.assertIn('estimate',d.action(dict(op='proposal',id=1))['body'])
        self.assertFalse(self.state()['mail'])
    def test_prices(self):
        import pipeline as p
        pts=[dict(rate=str(v),kind='Market',url='https://firm'+str(v)+'.org') for v in (100,150,125)]
        self.assertEqual(p.quote(pts,3)['rate'],'128.00')
        self.assertIsNone(p.quote(pts[:2]+[pts[0]],1))
        self.assertFalse(list(p.rates('Maximum $145 per hour')))
        self.assertEqual(list(p.rates('Standard $125/hour'))[0][0],'125')
        self.assertFalse(list(p.rates('Fixed $15000 project')))
        for delta in (0,6):
            with self.assertRaises(ValueError):d.action(dict(op='campaign',mode='premium',value=delta))
    def test_pause_discovery(self):
        import pipeline as p
        d.action(dict(op='campaign',mode='on'))
        d.action(dict(op='campaign',mode='pause',value=True))
        with patch.object(p,'web') as w:
            self.assertFalse(p.tick(d));w.assert_not_called()
    def test_evidence_grounding(self):
        import pipeline as p
        with patch.object(d,'ollama',return_value='{"buyer":"Invented","quote":"missing","intent":"request"}'):
            with self.assertRaises(ValueError):p.screen(d,'Government','City of Oxford')
    def test_noise71(self):
        import pipeline as p
        w=dict(track='Local',query=p.TRACKS[0][2])
        for h in ('dictionary.com','www.thefreedictionary.com','dictionary.cambridge.org','merriam-webster.com','www.thesaurus.com','requestatest.com'):
            self.assertFalse(p.relevant(w,('Request a test','https://'+h,'contact',0)))
        self.assertTrue(p.relevant(w,('Dallas Roofing','https://example.org','Schedule a free estimate',0)))
        self.assertFalse(p.relevant(w,('Miami Plumbing','https://example.org','Schedule a free estimate',0)))
    def test_campaign71(self):
        import pipeline as p
        for mode in ['on','once']:d.action(dict(op='campaign',mode=mode,id=1))
        with patch.object(p.intelligence,'secondary',return_value=[]),patch.object(p,'web',return_value=[['REQUEST Definition & Meaning','https://dictionary.com/','',0]]):p.tick(d)
        w=d.action(dict(op='radar'))['pilot']['campaigns'][0]
        self.assertEqual(w['active'],1)
        self.assertIn('1 filtered',w['result'])
        self.assertFalse(d.action(dict(op='radar'))['finds'])
    def test_cleanup71(self):
        with d.db() as c:
            c.execute("delete from settings where k='filter71'")
            c.execute("insert into finds(title,url,evidence) values('Definition of request','https://dictionary.com/request','')")
            c.execute("insert into finds(title,url,evidence,lid) values('Definition of firm','https://dictionary.com/firm','',1)")
        d.init()
        with d.db() as c:self.assertEqual([x[0] for x in c.execute('select stage from finds order by id')],['Archived','Review'])
    def test_dallas71(self):
        d.action(dict(op='campaign',mode='dallas'))
        self.assertEqual(d.action(dict(op='radar'))['pilot']['jobs'][0]['state'],'Waiting')
        self.assertFalse(self.state()['mail'])
    def test_roofing_match(self):
        import pipeline as p
        v=dict(intent='local',buyer='Hatley Brothers Roofing and Construction',service=9,reason='Cloud',quote='Someone from our office will contact you by phone or email as soon as possible to schedule an appointment.')
        page=v['buyer']+' '+v['quote']
        with patch.object(d,'ollama',side_effect=[json.dumps(v),'Account Owner specializes in cloud infrastructure.']):
            m=p.screen(d,'Local',page)
            self.assertEqual(m['service'],'lead capture and follow-up')
            self.assertIn('callback list',p.draft(d,m,page,'Local'))
    def test_unrelated_pricing(self):
        import pipeline as p
        results=[['iCloud','https://icloud.com/','',0],['Hatley Canada','https://hatley.com/','',0],['Clothing','https://en.wikipedia.org/','',0]]
        def fetch(u,**kw):
            return (b'Hatley Canada contract: CRM automation $100/hour' if 'hatley' in u else b'Cloud infrastructure $80/hour',u)
        with patch.object(p,'search',side_effect=[results[:1],results[1:]]),patch.object(p.ev,'request',side_effect=fetch):
            v=p.pricing(d,p.SERVICES[8],'hatleybrothersroofing.com','Hatley Brothers Roofing and Construction')
            self.assertFalse(v['refs']);self.assertFalse(v['points'])
    def test_matching_pricing(self):
        import pipeline as p
        with patch.object(p,'search',return_value=[['Price','https://acme.org/rates','',0]]),patch.object(p.ev,'request',return_value=(b'Acme Roofing contract for appointment scheduling consulting $110/hour','https://acme.org/rates')):
            v=p.pricing(d,p.SERVICES[8],'buyer.org','Acme Roofing')
            self.assertIn('History',[x['kind'] for x in v['points']])
    def test_saved_copy_kept(self):
        import pipeline as p
        d.action(dict(op='campaign',mode='dallas'))
        with d.db() as c:c.execute("insert into drafts6 values(1,'Original','Facts','old')")
        page='Hatley Brothers Roofing and Construction. Someone from our office will contact you by phone or email as soon as possible to schedule an appointment.'
        v=dict(intent='local',buyer=page.split('.')[0],quote=page.split('. ')[1],service=9,reason='Test')
        with patch.object(p.ev,'request',return_value=(page.encode(),'https://hatleybrothersroofing.com/')),patch.object(p,'search',return_value=[]),patch.object(d,'ollama',side_effect=[json.dumps(v),'Customer may want a callback window. Test one form and one call.','Offer one low impact test of the intake process. Keep their existing tools.','Could we walk through a shared callback list for appointment requests?','{"pass":true,"reason":"Specific and grounded"}']):
            p.tick(d)
        self.assertEqual(d.action(dict(op='proposal',id=1))['body'],'Original')
        self.assertEqual(d.action(dict(op='insights',id=1))['state'],'Draft preserved')
    def test_sales_voice(self):
        import sales
        body=sales.fallback('Hatley Brothers',True)
        for word in ('website','CRM','dashboard','voice agent','custom software','roof estimate'):self.assertIn(word,body)
        self.assertEqual(sales.finish(body,'Verified owner line.').count('Verified owner line.'),1)   # owner 13 Dec: proof only from Settings text
        self.assertNotIn(sales.PROOF,sales.finish(body,True));self.assertNotIn(sales.PROOF,sales.finish(body,False))
        with self.assertRaises(ValueError):sales.finish('We serve 100+ companies',False)
    def test_proof_toggle(self):
        self.assertFalse(d.action(dict(op='radar'))['pilot']['proof'])
        d.action(dict(op='ui',sub='proof',text='Verified owner line.'))      # owner 13 Dec: Settings -> Verified proof statement
        self.assertTrue(d.action(dict(op='radar'))['pilot']['proof'])
        self.assertFalse(self.state()['mail'])
    def test_perspective(self):
        import sales
        with patch.object(d,'ollama',return_value='Resident may need to submit a form by mobile phone. Test mobile completion.') as mock:
            sales.perspective(d,dict(intent='request',buyer='City',quote='Web forms'),'Government','City website')
            self.assertIn('residents',mock.call_args.args[1])
            self.assertIn('City website',mock.call_args.args[1])
    def test_peer(self):
        import intelligence as ai
        v=dict(intent='local',buyer='Dallas Roofing',quote='Schedule a visit',service='lead capture and follow-up')
        rows=[['Peer','https://peer.org','',0]]
        with patch.object(ai.ev,'request',return_value=(b'<p>Peer Roofing lets customers book an estimate online</p>','https://peer.org')):
            self.assertEqual(len(ai.peers(d,lambda *a:rows,v,'acme.org',True)),1)
            self.assertFalse(ai.peers(d,lambda *a:rows,v,'acme.org',False))
    def test_independent(self):
        import pipeline as p
        d.action(dict(op='campaign',mode='once',id=1))
        html=b'<a class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Facme.org%2F">Dallas Roofing</a><a class="result__snippet">Book a free estimate</a>'
        with patch.object(p,'web',side_effect=TimeoutError()),patch.object(d.research,'fetch',return_value=html):p.tick(d)
        r=d.action(dict(op='radar'))['pilot']
        self.assertIn('Bing unavailable',r['campaigns'][0]['detail'])
        self.assertEqual(r['jobs'][0]['title'],'Dallas Roofing')
    def test_directory(self):
        import pipeline as p
        d.action(dict(op='campaign',mode='directory',url='https://example.org/buyers',track='Local',term='roof'))
        d.action(dict(op='campaign',mode='once',id=9))
        with patch.object(p.ev,'request',return_value=(b'<a href="https://acme.org">Acme Roofing</a><a href="https://sam.gov">Other Roofing</a>','https://example.org/buyers')):p.tick(d)
        self.assertEqual(len(d.action(dict(op='radar'))['pilot']['jobs']),1)
    def test_reviewer_hold(self):
        import intelligence as ai
        v=dict(intent='local',quote='Book an appointment',buyer='Acme')
        self.assertTrue(ai.review(d,v,'Guaranteed to increase sales?'))
        with patch.object(d,'ollama',return_value='invalid'):
            self.assertTrue(ai.review(d,v,'How do you take bookings?'))
    def test_gate_and_attribution(self):
        self.test_discovery()
        d.action(dict(op='promote',id=1,email='buyer@example.org',company='Acme',need='Forms'))
        x=d.action(dict(op='proposal',id=1));x.update(id=1,approved=True)
        with self.assertRaises(ValueError):d.action(dict(op='queue',id=2,subject='New',body='Changed copy?'))
        d.action(dict(x,op='dispatch'))
        with d.db() as c:c.execute('update mail set due=0')
        d.deliver()
        self.smtp.send_message.assert_called_once()
        with d.db() as c:
            mid=c.execute('select mid from mail').fetchone()[0]
            c.execute('insert into conversations(lid,linked,refs,received) values(2,1,?,?)',(mid,d.now()))
            d.stop(c,2,'Meeting');d.stop(c,2,'Won')
        r=d.action(dict(op='radar'))['pilot']['outcomes'][0]
        self.assertEqual([r[k] for k in ['sent','replies','meetings','wins']],[1,1,1,1])
    def test_manual_review(self):
        self.test_discovery()
        x=d.action(dict(op='proposal',id=1));x.update(id=1,body='Can we test the estimate form together?')
        d.action(dict(x,op='saveproposal'))
        with patch.object(d,'ollama',return_value='{"pass":true,"reason":"Specific and grounded"}'):
            self.assertFalse(d.action(dict(op='reviewcopy',id=1)))
        with d.db() as c:
            self.assertTrue(d.intelligence.gate(c,1,x['body']))
            self.assertFalse(d.intelligence.gate(c,1,'Edited copy?'))
    def test_learning(self):
        import intelligence as ai
        with d.db() as c:
            for i in range(20):
                k=str(i);style='Walkthrough' if i<10 else 'Discovery question'
                c.execute("insert into mail(mid,state) values(?,'Accepted')",(k,))
                c.execute('insert into sent8 values(?,?,?,?,0,?)',(k,i,'Local',style,int(i==12)))
            self.assertEqual(ai.choose(c,'Local')[0],'Discovery question')
    def test_reviewer_retry(self):
        v=dict(buyer='Roofing',quote='Callback',intent='local')
        with patch.object(d,'ollama',side_effect=['no JSON','{"pass":true,"reason":"Good"}']) as model:
            self.assertEqual(d.intelligence.review(d,v,'How do you handle callbacks?'),[])
            self.assertEqual(model.call_args_list[0].kwargs['schema']['type'],'object')
            self.assertEqual(model.call_args_list[1].kwargs['schema'],'json')
    def test_fail_closed(self):
        v=dict(buyer='Roofing',quote='Callback',intent='local')
        with patch.object(d,'ollama',side_effect=['{"pass":"true","reason":"fine"}','{"pass":true}']):
            self.assertEqual(d.intelligence.review(d,v,'How do you handle callbacks?'),[d.intelligence.UNAVAILABLE])
    def test_rate_isolation(self):
        self.test_discovery()
        v=d.action(dict(op='insights',id=1))['info']
        self.assertIn('No prior buyer hourly rate established',v['rateIssues'])
        self.assertEqual(v['issues'],[])
    def test_false_target(self):
        self.assertTrue(d.sales.unsupported('Implement a strict 2-hour internal SLA for the first five inquiries'))
        self.assertFalse(d.sales.unsupported('Would a ten-minute call work?'))
    def test_personal_draft(self):
        import pipeline as p
        v=dict(intent='local',service=p.SERVICES[8],quote='Arrange an appointment',buyer='Roofing')
        text='Could we show your team how an estimate request gets assigned to a specific person?'
        with patch.object(d,'ollama',return_value=text):self.assertEqual(p.draft(d,v,'roof','Local'),text)
    def test_hatley_risk(self):
        for s in ('busy days often mean that promise gets delayed','two-week trial','ask procurement','single coordinator','a flood of unscheduled calls'):
            self.assertTrue(d.sales.local_risk(s))
    def test_intro_review(self):
        v=dict(intent='local',buyer='Roofing',quote='Schedule an appointment',approach='Walkthrough')
        with patch.object(d,'ollama',return_value='{"pass":true,"reason":"Specific example"}') as model:
            self.assertTrue(d.intelligence.review(d,v,'How are calls handled today?'))
            self.assertFalse(d.intelligence.review(d,v,'Could I show you a sample estimate request?'))
            self.assertNotIn('formal bid',model.call_args.args[1])
    def test_local_strategy(self):
        v=dict(intent='local',buyer='Roofing',quote='Appointment requests')
        info=dict(perspective='Possible improvement',approach='Walkthrough',peers=[])
        with patch.object(d,'ollama',return_value='Request a meeting with procurement and run a two-week pilot.'):
            self.assertNotIn('procurement',d.intelligence.strategy(d,v,info,'Local'))
    def test_hatley83(self):
        v=dict(intent='local',buyer='Hatley',quote='We contact you by phone or email.')
        for line in ['Someone from your office answers immediately.', 'That incoming call might sit in a queue.', 'You manage estimates manually.']:
            with patch.object(d,'ollama') as model:
                self.assertTrue(d.intelligence.review(d,v,line+' Could I show a sample?'))
                model.assert_not_called()
    def test_proof_position83(self):
        s=d.sales.finish('I saw your estimate form. Would you like a walkthrough?','Verified owner line.')
        self.assertTrue(s.startswith('I saw'))
        self.assertTrue(s.endswith('walkthrough?'))
        self.assertEqual(s.count('Verified owner line.'),1)
    def memory_entry(self,**kw):
        data=dict(op='knowledge',mode='save',kind='Email',sector='Roofing',title='Estimate',body='Offer a sample roofing estimate to review.',approved=True)
        data.update(kw)
        return d.action(data)
    def test_index_and_disable(self):
        with patch.object(d,'ollama',return_value=[0.5,0.2]):
            self.memory_entry()
            prompt,meta=d.knowledge.retrieve(d,'Roofing estimate','Email')
            self.assertIn('Offer a sample',prompt);self.assertIn('embedding',meta['method'])
            self.assertNotIn('Offer a sample',d.knowledge.retrieve(d,'Dental appointment','Email')[0])
            self.assertNotIn('Offer a sample',d.knowledge.retrieve(d,'Roofing estimate','Proposal')[0])
            d.action(dict(op='knowledge',mode='toggle',id=1))
            self.assertNotIn('Offer a sample',d.knowledge.retrieve(d,'Roofing estimate','Email')[0])
    def test_keyword_memory(self):
        with patch.object(d,'ollama',side_effect=TimeoutError()):
            self.memory_entry(body='Roofing callback. sales@example.org $5000')
            prompt,meta=d.knowledge.retrieve(d,'roofing','Email')
            self.assertIn('callback',prompt);self.assertNotIn('example.org',prompt);self.assertNotIn('5000',prompt)
            self.memory_entry(id=1,body='Updated opening')
            self.assertIn('Updated opening',d.knowledge.retrieve(d,'roofing','Email')[0])
            d.action(dict(op='knowledge',mode='remove',id=1))
            self.assertEqual(d.action(dict(op='knowledge'))['records'],[])
    def test_vector_match(self):
        with patch.object(d,'ollama',side_effect=[[1,0],[0,1],[1,0]]):
            self.memory_entry(title='First');self.memory_entry(title='Second')
            self.assertEqual(d.knowledge.retrieve(d,'roofing','Email')[1]['used'],['#1 First'])
    def test_rejected(self):
        self.test_discovery()
        body=d.action(dict(op='proposal',id=1))['body']
        with patch.object(d,'ollama',return_value=[1,0]):
            self.memory_entry(kind='Avoid',fid=1,rejectBody=body,body='Avoid unsubstantiated statements.')
        with d.db() as c:self.assertFalse(d.intelligence.gate(c,1,body))
        self.assertFalse(self.state()['mail'])
    def test_market_notes(self):
        import pipeline
        from datetime import date
        d.action(dict(op='knowledge',mode='price',service='workflow automation',rate='125',url='https://acme.org/rates',observed=date.today().isoformat(),note='US automation consulting'))
        with patch.object(pipeline,'search',return_value=[]):
            points=pipeline.pricing(d,'workflow automation','firm.org','')['points']
            self.assertEqual(points[0]['rate'],'125')
            self.assertIsNone(pipeline.quote(points,3))
    def test_campaign_feed(self):
        import pipeline
        d.action(dict(op='campaign',mode='feed',url='https://example.org/rss',track='Government'))
        d.action(dict(op='campaign',mode='once',id=9))
        with patch.object(d.research,'fetch',return_value=b'<rss><channel><item><title>City website RFP</title><link>https://acme.org/rfp</link></item></channel></rss>'):
            pipeline.tick(d)
        data=d.action(dict(op='radar'))['pilot']
        self.assertEqual(data['jobs'][0]['state'],'Waiting')
        self.assertTrue(data['activity'])
    def test_hatley_claim(self):
        self.assertTrue(d.intelligence.review(d,{'intent':'local'},'The customer feels ignored. Shall we change that?'))
    def test_no_accidental_approval(self):
        with self.assertRaises(ValueError):self.memory_entry(approved=False)
    def test_memory_in_draft(self):
        import pipeline
        with patch.object(d,'ollama',return_value=[1,0]):
            self.memory_entry()
            prompt,_=d.knowledge.retrieve(d,'roofing','Email')
        with patch.object(d,'ollama',return_value='Would you have time for a brief walkthrough of an estimate request?') as m:
            pipeline.draft(d,dict(buyer='Roofing',intent='local',quote='Request estimate',service='CRM implementation'),'roofing','Local',memory=prompt)
            self.assertIn('Offer a sample',m.call_args.args[1])
from check_computer_use import ComputerUseChecks
from check_marketing_intelligence import MarketingIntelligenceChecks

if __name__=='__main__':unittest.main()
