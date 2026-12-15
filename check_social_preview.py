"""Preview and provider tests with a local HTTP server and simulated social APIs."""
import base64
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from unittest.mock import patch

import desk as d
import gateway
import social_publish as social
from check_marketing import Base


class SocialPreview(Base):
    def video(self,cid):
        return self.act(sub='asset',company=cid,kind='video',name='clip.mp4',
                        data=base64.b64encode(b'0123456789-video-fixture').decode())['id']

    def connect(self,cid,platform,token='fixture-token'):
        d.action(dict(op='vault',sub='setpin',new='review-fixture'))
        return self.connect_existing_pin(cid,platform,token)

    def connect_existing_pin(self,cid,platform,token):
        return d.action(dict(op='vault',sub='connect_social',company=cid,platform=platform,
                             token=token,pin='review-fixture'))

    def test_preview_has_full_script_and_streams_only_its_attached_media(self):
        cid=self.company(plats=('instagram',))
        iid=self.submit(cid,'instagram',ctype='reel',caption='Full script\nOpening shot and closing line.',media=[self.video(cid)])
        view=self.act(sub='preview',company=cid,id=iid)
        self.assertIn('\nOpening shot',view['caption'])
        self.assertEqual(view['attachments'][0]['type'],'video')
        other=self.company('Other',plats=('instagram',))
        with self.assertRaises(ValueError):
            self.act(sub='preview',company=other,id=iid)
        server=d.ThreadingHTTPServer(('127.0.0.1',0),d.Handler)
        worker=threading.Thread(target=server.serve_forever,daemon=True)
        worker.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base=f'http://127.0.0.1:{server.server_port}'
        path=view['attachments'][0]['url']
        with patch.object(d,'URL',base):
            with urlopen(Request(base+path,headers={'Range':'bytes=2-5'}),timeout=4) as response:
                self.assertEqual((response.status,response.read()),(206,b'2345'))
                self.assertEqual(response.headers['Content-Type'],'video/mp4')
            with self.assertRaises(HTTPError) as err:
                urlopen(base+path[:-1]+('a' if path[-1]!='a' else 'b'),timeout=4)
            self.assertEqual(err.exception.code,404)
            err.exception.close()
            with self.assertRaises(HTTPError) as err:
                urlopen(base+d.preview_url(cid,iid,self.video(other)),timeout=4)
            self.assertEqual(err.exception.code,404)
            err.exception.close()

    def test_linkedin_posts_only_after_both_approvals_and_only_once(self):
        cid=self.company(plats=('linkedin',))
        iid=self.submit(cid,scheduled=0)
        with patch.object(social,'request',side_effect=[
            ({'sub':'abc123','name':'Test Profile'},{}),
            ({'sub':'abc123','name':'Test Profile'},{}),
            ({},{'x-restli-id':'urn:li:share:42'}),
        ]) as call:
            self.assertEqual(self.connect(cid,'linkedin')['account'],'Test Profile')
            with self.assertRaisesRegex(ValueError,'Chief Manager approval'):
                self.act(sub='decide',company=cid,id=iid,decision='auto_approve')
            self.assertTrue(self.manager(cid,iid))
            self.assertEqual(self.row(cid,iid)['admin_status'],'Waiting for owner')
            self.assertEqual(gateway.tick(d),0)
            self.assertEqual(call.call_count,1)
            self.act(sub='decide',company=cid,id=iid,decision='auto_approve')
            self.assertEqual(gateway.tick(d),1)
            self.assertEqual(gateway.tick(d),0)
        self.assertEqual(self.row(cid,iid)['url'],'https://www.linkedin.com/feed/update/urn:li:share:42/')
        self.assertEqual(call.call_args.kwargs['payload']['author'],'urn:li:person:abc123')

    def test_linkedin_page_requires_confirmed_page_role(self):
        cid=self.company(plats=('linkedin',))
        d.action(dict(op='vault',sub='setpin',new='review-fixture'))
        credentials=dict(op='vault',sub='connect_social',company=cid,platform='linkedin',token='page-token',
                         organization='42',pin='review-fixture')
        role={'organization':'urn:li:organization:42','role':'CONTENT_ADMIN','state':'APPROVED'}
        with patch.object(social,'request',return_value=({'elements':[dict(role,state='REQUESTED')]},{})):
            with self.assertRaisesRegex(ValueError,'did not confirm'):
                d.action(credentials)
        with patch.object(social,'request',return_value=({'elements':[role]},{})):
            self.assertEqual(d.action(credentials)['account'],'LinkedIn Page 42')
        iid=self.submit(cid,scheduled=0)
        self.assertTrue(self.manager(cid,iid))
        self.act(sub='decide',company=cid,id=iid,decision='auto_approve')
        with patch.object(social,'request',side_effect=[
            ({'elements':[role]},{}), ({},{'x-restli-id':'urn:li:share:42'}),
        ]) as request:
            self.assertEqual(gateway.tick(d),1)
        self.assertEqual(request.call_args.kwargs['payload']['author'],'urn:li:organization:42')

    def test_reel_uses_the_reviewed_video_and_confirmed_account(self):
        cid=self.company(plats=('instagram',))
        iid=self.submit(cid,'instagram',ctype='reel',media=[self.video(cid)],scheduled=0)
        account={'instagram_business_account':{'id':'101','username':'reviewed'}}
        calls=[]
        def provider(url,token,**kwargs):
            calls.append(url)
            if '/me?' in url:return account,{}
            if url.endswith('/101/media'):return {'id':'202'},{}
            if '/ig-api-upload/' in url:
                self.assertEqual(kwargs['stream'].read(), b'0123456789-video-fixture')
                return {'success':True},{}
            if url.endswith('/202?fields=status_code'):return {'status_code':'FINISHED'},{}
            if url.endswith('/101/media_publish'):
                self.assertEqual(kwargs['payload'],{'creation_id':'202'})
                return {'id':'303'},{}
            if url.endswith('/303?fields=permalink'):return {'permalink':'https://www.instagram.com/reel/fixture/'},{}
            self.fail(url)
        with patch.object(social,'request',side_effect=provider):
            self.connect(cid,'instagram')
            self.assertTrue(self.manager(cid,iid))
            self.assertEqual(len(calls),1)
            self.act(sub='decide',company=cid,id=iid,decision='auto_approve')
            self.assertEqual(gateway.tick(d),1)
        self.assertEqual(self.row(cid,iid)['status'],'PUBLISHED')
        self.assertEqual(len(calls),7)

    def test_replacing_account_does_not_redirect_already_approved_post(self):
        cid=self.company(plats=('linkedin',))
        iid=self.submit(cid,scheduled=0)
        with patch.object(social,'identity',side_effect=[('urn:li:person:first','First'),
                                                       ('urn:li:person:second','Second')]):
            self.connect(cid,'linkedin')
            self.assertTrue(self.manager(cid,iid))
            self.act(sub='decide',company=cid,id=iid,decision='auto_approve')
            self.connect_existing_pin(cid,'linkedin','replacement-token')
        with patch.object(social,'request') as request:
            self.assertEqual(gateway.tick(d),0)
            request.assert_not_called()
        self.assertIn('disconnected',self.row(cid,iid)['error'])


if __name__=='__main__':
    unittest.main()
