"""Discovery Agent 10.0 tests. No network, no Ollama: OpenStreetMap, search, websites and the model are simulated."""
import desk as d, tempfile, unittest, json
from pathlib import Path
from unittest.mock import patch
import discovery as dv, pipeline as p

HOME='''<html><head><title>Lone Star Precision | CNC Machining Dallas</title><meta name="viewport" content="width=device-width">
<script type="application/ld+json">{"@context":"https://schema.org","@type":"LocalBusiness","name":"Lone Star Precision Machining","telephone":"214-555-0147",
"address":{"@type":"PostalAddress","addressLocality":"Garland","addressRegion":"TX"}}</script></head><body>
<h1>Precision CNC machining and metal fabrication since 1998</h1><p>Family-owned manufacturer serving aerospace and energy customers across Texas.</p>
<a href="/request-a-quote">Request a Quote</a> <a href="/about-us">About</a> <a href="/careers">Careers</a> <a href="https://www.facebook.com/lonestar">Facebook</a>
<footer>Copyright 2016 Lone Star Precision. Fax: (214) 555-0148</footer></body></html>'''
QUOTE='''<html><body><h1>Request a quote</h1><p>Send your drawings and quantities and our estimating team will reply with pricing. Email sales@lonestarprecision.com or call 214-555-0147.</p>
<p>Download our credit application.pdf and fax it to us.</p></body></html>'''
ABOUT='''<html><body><h2>Leadership</h2><p>Maria Delgado, President</p><p>Tom Reyes, Operations Manager</p></body></html>'''
CAREERS='''<html><body><h2>Careers</h2><p>We are hiring. Open positions: CNC Machinist, ERP Analyst to support our Epicor system.</p></body></html>'''
SITE={'https://lonestarprecision.com/':HOME,'https://lonestarprecision.com/request-a-quote':QUOTE,'https://lonestarprecision.com/about-us':ABOUT,'https://lonestarprecision.com/careers':CAREERS}
SEARCH=[('Lone Star Precision Machining','https://lonestarprecision.com/','CNC machine shop in Dallas'),
 ('Best machine shops in Dallas - Yelp','https://www.yelp.com/search?find=cnc','list'),
 ('City of Dallas Procurement','https://dallascityhall.com/bids','gov'),
 ('Dallas County','https://www.dallascounty.gov/purchasing','gov'),
 ('UT Dallas Engineering','https://www.utdallas.edu/','edu')]
OSMDATA={'elements':[
 {'type':'node','tags':{'name':'Lone Star Precision Machining','craft':'metal_construction','website':'lonestarprecision.com','addr:city':'Garland','addr:state':'TX','phone':'+1 214 555 0147'}},
 {'type':'way','tags':{'name':'Dallas County Road Yard','industrial':'depot','website':'https://www.dallascounty.gov/roads','operator:type':'government'}},
 {'type':'node','tags':{'name':'City of Dallas Water Works','man_made':'works','website':'https://dallascityhall.com/water'}},
 {'type':'node','tags':{'name':'Acme Welding on Yelp','craft':'welder','website':'https://www.yelp.com/biz/acme-welding'}},
 {'type':'node','tags':{'name':'Texas A&M Engineering Works','man_made':'works','contact:website':'https://engineering.tamu.edu/'}},
 {'type':'node','tags':{'name':'No Website Fab','craft':'welder'}}]}
def fake_request(u,limit=0):
    if u.endswith('/robots.txt'):return b'User-agent: *\nDisallow: /private',u
    if u in SITE:return SITE[u].encode(),u
    raise ValueError('HTTP 404')
VERDICT=dict(company='Lone Star Precision Machining',kind='company',competitor=False,industry='CNC machining',size='small',
 reason='The quote request asks for drawings by email, so an online quote intake with CRM follow-up could fit.',quote='Send your drawings and quantities and our estimating team will reply with pricing.')

class InlineMapThread:
    """Finish the mocked Overpass worker before restoring mocks or deleting its database."""
    def __init__(self, *, target, name, daemon):
        self.target = target

    def start(self):
        self.target()


def mock_map_worker(test):
    for mock in (patch.object(dv, 'Thread', InlineMapThread), patch.object(dv, 'local_run', return_value=None)):
        mock.start()
        test.addCleanup(mock.stop)


class Discovery(unittest.TestCase):
    def setUp(self):
        mock_map_worker(self)
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        d.HOME=Path(tmp.name);d.init();dv.robots.clear();dv.flip=False
        for t in [patch.object(dv.ev,'request',side_effect=fake_request),patch.object(dv,'rendered',return_value=None)]:t.start();self.addCleanup(t.stop)
    def run10(self,verdict=VERDICT):
        d.action(dict(op='campaign',mode='d10',sub='toggle',on=True))
        with patch.object(dv,'overpass',return_value=OSMDATA):self.assertTrue(p.tick(d))
        with patch.object(d,'ollama',return_value=json.dumps(verdict)):self.assertTrue(p.tick(d))
        return d.action(dict(op='campaign',mode='d10',sub='list'))
    def test_off_by_default(self):
        self.assertFalse(d.action(dict(op='radar'))['pilot']['discovery']['on'])
        with patch.object(dv,'overpass') as o,patch.object(dv,'searx') as s:p.tick(d);o.assert_not_called();s.assert_not_called()
    def test_queries_nationwide(self):
        s=d.action(dict(op='radar'))['pilot']['discovery']
        self.assertGreaterEqual(s['queries'],2500)
        with d.db() as c:
            first=c.execute('select segment from d10_queries order by priority,id limit 60').fetchall()
            self.assertTrue({r[0] for r in first}<= {'Manufacturing','Healthcare','Logistics','Real estate','Small business'})
            self.assertEqual(c.execute("select count(distinct metro) from d10_queries").fetchone()[0],len(dv.METROS))
            self.assertEqual(c.execute('select count(*) from d10_osm').fetchone()[0],len(dv.METROS)*len(dv.SEGMENTS))
            self.assertEqual(c.execute('select segment,metro from d10_osm order by priority,id limit 1').fetchone()[:],('Manufacturing','New York NY'))
        self.assertEqual(s['areas'],len(dv.METROS)*9)
        self.assertTrue(all(-170<lon<-60 and 18<lat<72 for lat,lon in dv.METROS.values()))
    def test_filters_government_and_listings(self):
        self.run10()
        with d.db() as c:
            domains=[r[0] for r in c.execute('select domain from d10_candidates')]
        self.assertEqual(domains,['lonestarprecision.com'])
    def test_full_prospect(self):
        r=self.run10();x=r['prospects'][0]
        self.assertEqual(x['company'],'Lone Star Precision Machining')
        self.assertEqual((x['city'],x['state'],x['segment']),('Garland','TX','Manufacturing'))
        self.assertIn('sales@lonestarprecision.com',json.loads(x['emails']))
        self.assertIn('Maria Delgado',[q['name'] for q in json.loads(x['people'])])
        keys={s['key'] for s in json.loads(x['signals'])}
        self.assertTrue({'Quote request','IT hiring','Paper or fax workflow','Dated website'}<=keys,keys)
        self.assertEqual(x['tier'],'Qualified');self.assertGreaterEqual(x['score'],70)
        self.assertTrue(x['source_url'].startswith('https://lonestarprecision.com/'))
        self.assertEqual(x['status'],'In pipeline')
        with d.db() as c:
            self.assertEqual(c.execute("select track,state from work7").fetchone()[:],('Local','Waiting'))
        self.assertFalse(d.action(dict(op='state'))['mail'])
    def test_invented_quote_caps_score(self):
        r=self.run10(dict(VERDICT,quote='We lose many leads every week because our phones are overwhelmed.'))
        x=r['prospects'][0];self.assertLessEqual(x['score'],55);self.assertIsNone(x['fid'])
    def test_competitor_and_government(self):
        x=self.run10(dict(VERDICT,competitor=True))['prospects'][0]
        self.assertEqual(x['status'],'Partner candidate');self.assertIsNone(x['fid'])
        with self.assertRaises(ValueError):d.action(dict(op='campaign',mode='d10',sub='promote',id=x['id']))
    def test_government_kind_skipped(self):
        self.assertFalse(self.run10(dict(VERDICT,kind='government'))['prospects'])
        with d.db() as c:self.assertEqual(c.execute('select note from d10_candidates').fetchone()[0],'Government')
    def test_not_business_skipped(self):
        r=self.run10(dict(VERDICT,kind='directory'))
        self.assertFalse(r['prospects'])
    def test_ollama_down(self):
        d.action(dict(op='campaign',mode='d10',sub='toggle',on=True))
        with patch.object(dv,'overpass',return_value=OSMDATA):p.tick(d)
        with patch.object(d,'ollama',side_effect=OSError('down')):p.tick(d)
        x=d.action(dict(op='campaign',mode='d10',sub='list',tier=''))['prospects'][0]
        self.assertEqual(x['status'],'Needs AI check');self.assertLessEqual(x['score'],55)
    def test_osm_down_backs_off(self):
        d.action(dict(op='campaign',mode='d10',sub='toggle',on=True))
        # owner fix 12 Dec: one failed search waits the normal 2 minutes; only 3 failures in a row (all servers down) back off 15 minutes
        for k in range(3):
            with d.db() as c:c.execute("update settings set v='0' where k='d10_osm_wait'")
            with patch.object(dv,'overpass',side_effect=ValueError('HTTP 429')):p.tick(d)
            with d.db() as c:
                wait=int(dv.setting(c,'d10_osm_wait'))
                if k<2:self.assertTrue(d.now()+110<=wait<d.now()+890)
        with d.db() as c:
            self.assertGreaterEqual(wait,d.now()+890)
            self.assertEqual(c.execute('select count(*) from d10_osm where ran>0').fetchone()[0],0)
            self.assertTrue(c.execute("select 1 from events where level='Alert' and msg like 'Discovery map •%all map servers failing%'").fetchone())
        with patch.object(dv,'overpass') as o:p.tick(d);o.assert_not_called()
    def test_osm_pacing(self):
        d.action(dict(op='campaign',mode='d10',sub='toggle',on=True))
        with patch.object(dv,'overpass',return_value={'elements':[]}) as o:
            p.tick(d);p.tick(d);p.tick(d)
            self.assertEqual(o.call_count,1)
        with d.db() as c:
            self.assertGreaterEqual(int(dv.setting(c,'d10_osm_wait')),d.now()+115)
            r=c.execute('select ran,result from d10_osm where ran>0').fetchall()
            self.assertEqual(len(r),0)                                   # owner fix 12 Dec: one tag filter per query; 3 filters per search
            self.assertEqual(c.execute('select part,result from d10_osm where part>0').fetchone()[:],(1,'0 company sites · 0 new · filter 1/3 done'))
            c.execute("update settings set v='0' where k='d10_osm_wait'")
        with patch.object(dv,'overpass',return_value={'elements':[]}) as o:
            p.tick(d)
            self.assertIn('around:15000,',o.call_args.args[0]);self.assertIn('["industrial"]',o.call_args.args[0])   # same search, filter 2
            with d.db() as c:c.execute("update settings set v='0' where k='d10_osm_wait'")
            p.tick(d)
        with d.db() as c:
            r=c.execute('select ran,result from d10_osm where ran>0').fetchall()
            self.assertEqual(len(r),1);self.assertEqual(r[0][1],'0 company sites · 0 new')
            c.execute("update settings set v='0' where k='d10_osm_wait'")
        with patch.object(dv,'overpass',return_value={'elements':[]}) as o:
            p.tick(d)
            self.assertIn('around:15000,34.0522,-118.2437',o.call_args.args[0]) # owner 12 Dec: same industry, next metro
        with d.db() as c:
            c.execute("update settings set v='0' where k='d10_osm_wait'")
            c.execute('update d10_osm set ran=?',(d.now()-61*86400,))
        with patch.object(dv,'overpass',return_value={'elements':[]}) as o:p.tick(d);o.assert_called_once()
    def test_overpass_parsing(self):
        rows=dv.osm_rows(dict(elements=[
            dict(tags={'name':'Bayou  Freight','office':'logistics','website':'http://bayoufreight.com/contact','addr:city':'Houston','addr:state':'tx','phone':'713-555-0100','email':'ops@bayoufreight.com'}),
            dict(tags={'name':'Gulf Dental','amenity':'dentist','contact:website':'www.gulfdental.com;https://gulfdental.net'}),
            dict(tags={'name':'Bare','url':'HTTPS://Bare-Co.com'}),
            dict(tags={'name':'Junk','website':'not a site'}),
            dict(tags={'name':'Ftp','website':'ftp://files.example.org'}),
            dict(tags={'name':'Public Clinic','amenity':'clinic','website':'https://clinic.org','operator:type':'public'}),
            dict(tags={'name':'Nothing'})]))
        self.assertEqual([r[1] for r in rows],['https://bayoufreight.com/contact','https://www.gulfdental.com','https://Bare-Co.com'])
        self.assertEqual(rows[0][0],'Bayou Freight')
        self.assertEqual(rows[0][2],'OpenStreetMap · city: Houston · state: TX · phone: 713-555-0100 · email: ops@bayoufreight.com')
        self.assertEqual(rows[1][2],'OpenStreetMap')
        q=dv.overpass_query(32.7767,-96.797,dv.OSM['Manufacturing'])
        self.assertTrue(q.startswith('[out:json][timeout:25];(') and q.endswith(');out tags center 100;'),q)   # owner fix 12 Dec: timeout 25, out 100
        self.assertEqual(q.count('nwr(around:15000,32.7767,-96.797)'),3)                                     # 15 km (osm_run sends one filter per query)
        self.assertIn('["craft"~"^(metal_construction|welder|tool_maker|cabinet_maker|printer)$"][~"^(website|contact:website|url)$"~"."];',q)
        seen=[]
        def fake(u,limit=0,timeout=15):seen.append(u);return json.dumps(dict(elements=[],remark='')).encode(),u
        with patch.object(dv.ev,'request',side_effect=fake):dv.overpass(q)
        self.assertTrue(seen[0].startswith('https://overpass-api.de/api/interpreter?data=%5Bout%3Ajson%5D'));self.assertTrue(dv.ev.public(seen[0]))
        with patch.object(dv.ev,'request',return_value=(b'{"elements":[],"remark":"runtime error: Query timed out"}','x')) as r:
            with self.assertRaises(ValueError):dv.overpass(q)
            self.assertEqual(r.call_count,len(dv.MIRRORS))
        with patch.object(dv.ev,'request',return_value=(b'<p><strong>Error</strong>: runtime error: open64: 2 No such file</p>','x')):
            with self.assertRaisesRegex(ValueError,'runtime error: open64'):dv.overpass(q)
        tried=[]
        def flaky(u,limit=0,timeout=15):
            tried.append(u.split('?')[0])
            self.assertEqual(timeout,40)   # owner fix 12 Dec: server timeout 25 s, client waits 40 s
            if len(tried)==1:raise ValueError('HTTP 502')
            if len(tried)==2:return b'<p><strong>Error</strong>: runtime error: open64: 2 No such file</p>',u
            return b'{"elements":[{"tags":{"name":"A","website":"a-co.com"}}]}',u
        with patch.object(dv.ev,'request',side_effect=flaky):self.assertEqual(len(dv.overpass(q)['elements']),1)
        self.assertEqual(tried,list(dv.MIRRORS[:3]))
    def test_emails_ignore_script_versions(self):
        page='<html><body><p>Email sales@acme-fab.com or example@mysite.com</p><script src="https://x.net/lodash@4.18.1/x.js"></script>react@18.3.1 rspack@1.6.8 logo@2x.png</body></html>'
        self.assertEqual(dv.extract({'https://acme-fab.com/':page},'https://acme-fab.com/')['emails'],['sales@acme-fab.com'])
    def test_osm_name_preferred(self):
        x=self.run10(dict(VERDICT,company='private'))['prospects'][0]
        self.assertEqual(x['company'],'Lone Star Precision Machining')
    def test_osm_filters_government_and_listings(self):
        d.action(dict(op='campaign',mode='d10',sub='toggle',on=True))
        with patch.object(dv,'overpass',return_value=OSMDATA):p.tick(d)
        with d.db() as c:
            r=[dict(x) for x in c.execute('select * from d10_candidates')]
        self.assertEqual([x['domain'] for x in r],['lonestarprecision.com'])
        self.assertEqual(r[0]['url'],'https://lonestarprecision.com/')
        self.assertEqual((r[0]['segment'],r[0]['metro'],r[0]['via']),('Manufacturing','New York NY','OpenStreetMap · Manufacturing · New York, NY'))
        self.assertIn('city: Garland · state: TX',r[0]['snippet'])
    def test_searx_off_by_default(self):
        s=d.action(dict(op='radar'))['pilot']['discovery'];self.assertFalse(s['searxOn']);self.assertEqual(s['searx'],'')
        d.action(dict(op='campaign',mode='d10',sub='toggle',on=True))
        with d.db() as c:c.execute('update d10_osm set ran=?',(d.now(),))
        with patch.object(dv,'searx') as s:self.assertFalse(p.tick(d));s.assert_not_called()
        d.action(dict(op='campaign',mode='d10',sub='searx',url='http://127.0.0.1:8888'))
        self.assertTrue(d.action(dict(op='radar'))['pilot']['discovery']['searxOn'])
        with patch.object(dv,'searx',return_value=SEARCH) as s:p.tick(d);s.assert_called_once()
        with d.db() as c:self.assertEqual([r[0] for r in c.execute('select domain from d10_candidates')],['lonestarprecision.com'])
        d.action(dict(op='campaign',mode='d10',sub='searx',url=''))
        self.assertFalse(d.action(dict(op='radar'))['pilot']['discovery']['searxOn'])
        with d.db() as c:c.execute("delete from settings where k='d10_wait'");c.execute("update d10_queries set ran=0");c.execute('delete from d10_candidates')
        with patch.object(dv,'searx') as s:p.tick(d);s.assert_not_called()
    def test_robots_respected(self):
        dv.robots.clear();dv.flip=False
        self.assertFalse(dv.allowed('https://lonestarprecision.com/private/x'))
        self.assertTrue(dv.allowed('https://lonestarprecision.com/careers'))
    def test_dedupe_and_seeds(self):
        n=d.action(dict(op='campaign',mode='d10',sub='seeds',text='lonestarprecision.com\nhttps://www.lonestarprecision.com/about\nhttps://www.yelp.com/x\nwww.irs.gov',segment='Manufacturing'))
        self.assertEqual(n,1)
    def test_directory(self):
        with self.assertRaises(ValueError):d.action(dict(op='campaign',mode='d10',sub='directory',url='https://www.yelp.com/list',segment='Manufacturing'))
        d.action(dict(op='campaign',mode='d10',sub='directory',url='https://texasmanufacturers.org/members',segment='Manufacturing'))
        page='<a href="https://lonestarprecision.com/">Lone Star</a><a href="/join">Join</a><a href="https://www.linkedin.com/x">In</a>'
        d.action(dict(op='campaign',mode='d10',sub='toggle',on=True))
        with patch.object(dv,'get',return_value=(page,'https://texasmanufacturers.org/members')):p.tick(d)
        with d.db() as c:self.assertEqual([r[0] for r in c.execute('select domain from d10_candidates')],['lonestarprecision.com'])
    def test_local_searx_only(self):
        with self.assertRaises(ValueError):dv.searx('https://searx.example.com','x')
        with self.assertRaises(ValueError):d.action(dict(op='campaign',mode='d10',sub='searx',url='https://searx.example.com'))
    def test_export(self):
        self.run10()
        csv=d.action(dict(op='campaign',mode='d10',sub='export'))
        self.assertIn('Lone Star Precision Machining',csv);self.assertIn('Maria Delgado (President)',csv)
    def test_paused_pipeline_stops_discovery(self):
        d.action(dict(op='campaign',mode='d10',sub='toggle',on=True))
        d.action(dict(op='campaign',mode='pause',value=True))
        with patch.object(dv,'overpass') as o,patch.object(dv,'searx') as s:p.tick(d);o.assert_not_called();s.assert_not_called()
if __name__=='__main__':unittest.main()
