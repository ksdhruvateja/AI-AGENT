"""Offline Computer Control checks. Uses isolated temporary profiles and a local in-memory page only."""
import base64,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import desk as d,marketing,computer_use as cu

class _Locator:
    def __init__(self, name='', href='', tag='button', kind='button'):
        self.name,self.href,self.tag,self.kind=name,href,tag,kind
    @property
    def first(self):return self
    def get_attribute(self,key,timeout=None):return {'aria-label':self.name,'href':self.href,'type':self.kind}.get(key,'')
    def inner_text(self,timeout=None):return self.name
    def evaluate(self,script):return self.tag
    def click(self,timeout=None):return True

class _Page:
    def __init__(self,loc):self.loc=loc
    def locator(self,selector):return self.loc

class ComputerUseChecks(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.old=d.HOME;d.HOME=Path(self.tmp.name);self.addCleanup(setattr,d,'HOME',self.old)
        d.init()
        self.cid=d.action(dict(op='marketing',sub='save',profile=dict(name='Browser Test',website='https://example.com',industry='Software',services='Design',audience='Owners',voice='Clear',platforms=['linkedin'])))['id']
    def act(self,**kw):return d.action(dict(op='computer',**kw))
    def test_profiles_are_isolated_and_not_personal_chrome(self):
        other=d.action(dict(op='marketing',sub='save',profile=dict(name='Second Test',website='https://second.example',industry='Dental',services='Care',audience='Patients',voice='Warm',platforms=['instagram'])))['id']
        with d.db() as c:
            first=cu.ensure_profile(c,self.cid,d);second=cu.ensure_profile(c,other,d)
        self.assertNotEqual(first,second)
        self.assertIn(str(self.cid),first);self.assertIn(str(other),second)
        self.assertNotIn('Google\\Chrome\\User Data',first)
    def test_private_hosts_and_credentials_are_blocked(self):
        for url in ('http://192.168.1.1','https://127.0.0.1','https://localhost','file:///C:/secret.txt'):
            with self.assertRaises(ValueError):cu._public_url(url)
        with d.db() as c:
            with self.assertRaisesRegex(ValueError,'Credential'):
                cu._validate_actions([dict(type='fill',selector='input[name=password]',value='not-stored')],self.cid,c,d)
            with self.assertRaisesRegex(ValueError,'Credential'):
                cu._validate_actions([dict(type='fill',selector='#query',value='my-secret-token')],self.cid,c,d)
    def test_enqueues_are_deduplicated_and_company_bound(self):
        payload=dict(sub='enqueue',company=self.cid,agent='21',label='Read official analytics',url='https://example.com/',instruction='Read visible information')
        first=self.act(**payload)['id'];again=self.act(**payload)['id']
        self.assertEqual(first,again)
        with d.db() as c:
            row=c.execute('select * from computer_tasks where id=?',(first,)).fetchone()
            self.assertEqual(row['state'],'Queued');self.assertEqual(row['supervisor'],'19')
            with self.assertRaisesRegex(ValueError,'company'):
                cu.action(d,dict(sub='stop',company=self.cid+99,id=first))
    def test_publication_and_form_submission_require_owner_handoff(self):
        for name,kind in [('Publish now','button'),('Send message','button'),('Continue','submit')]:
            page=_Page(_Locator(name=name,tag='button',kind=kind))
            with self.assertRaises(PermissionError):cu._execute(page,dict(type='click',selector='#action'),self.cid,1,d,Path(self.tmp.name))
        page=_Page(_Locator(name='Open analytics',href='javascript:alert(1)',tag='a'))
        with self.assertRaises(PermissionError):cu._execute(page,dict(type='click',selector='a'),self.cid,1,d,Path(self.tmp.name))
    def test_browser_actions_against_local_mock_page_without_publication(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:self.skipTest('Playwright is not installed')
        exe=cu._browser_executable()
        if not exe:self.skipTest('Chrome or Edge is not installed')
        with sync_playwright() as p:
            browser=p.chromium.launch(executable_path=exe,headless=True,args=['--no-sandbox'])
            try:
                page=browser.new_page();page.set_content('<h1>Mock insights</h1><button id="open">Open details</button><input id="query"><input id="pw" type="password">')
                self.assertIn('Mock insights',cu._execute(page,dict(type='read'),self.cid,1,d,Path(self.tmp.name))[0])
                self.assertEqual('Verified expected visible text',cu._execute(page,dict(type='verify',text='Open details'),self.cid,1,d,Path(self.tmp.name))[0])
                cu._execute(page,dict(type='click',selector='#open'),self.cid,1,d,Path(self.tmp.name))
                cu._execute(page,dict(type='fill',selector='#query',value='verified sample'),self.cid,1,d,Path(self.tmp.name))
                with self.assertRaises(PermissionError):cu._execute(page,dict(type='fill',selector='#pw',value='anything'),self.cid,1,d,Path(self.tmp.name))
                detail,path=cu._execute(page,dict(type='screenshot'),self.cid,7,d,Path(self.tmp.name))
                self.assertIn('screenshot',detail);self.assertTrue(Path(path).is_file())
            finally:browser.close()

if __name__=='__main__':unittest.main()
