"""Verify the persistent local-Reel workflow independent of GPU inference."""
from pathlib import Path
import unittest
from unittest.mock import patch

import desk as d
import reel_video
from check_marketing import Base


class LocalReel(Base):
    def setUp(self):
        super().setUp()
        self.cid=self.company(plats=('instagram',))
        self.act(sub='character_save',company=self.cid,name='Fictional Presenter',adult_age=25,
                 reference='A fictional adult, natural skin and daylight.')
        with d.db() as c:
            self.character=c.execute('select id from m_characters where company_id=?',(self.cid,)).fetchone()[0]
        self.act(sub='reel_settings',company=self.cid,character=self.character,automatic=True)

    def test_render_waits_for_playback_before_manager_review(self):
        iid=self.submit(self.cid,'instagram',ctype='reel')
        job=self.act(sub='render_reel',company=self.cid,id=iid)['job']
        self.assertEqual(self.act(sub='render_reel',company=self.cid,id=iid)['job'],job)
        with self.assertRaisesRegex(ValueError,'generation to finish'):
            self.act(sub='decide',company=self.cid,id=iid,decision='review')
        with d.db() as c:
            work=dict(c.execute('select * from reel_jobs where id=?',(job,)).fetchone())
        fixture=Path(d.HOME)/'fixture.mp4'
        fixture.write_bytes(b'worker video bytes')
        reel_video.finish(d,work,fixture)
        view=self.act(sub='preview',company=self.cid,id=iid)
        self.assertEqual((view['localVideo']['state'],view['attachments'][0]['type']),('Done','video'))
        with self.assertRaisesRegex(ValueError,'Watch the generated video'):
            self.act(sub='decide',company=self.cid,id=iid,decision='review')
        self.act(sub='reel_watched',company=self.cid,id=iid,job=job)
        self.quality_review(self.cid,iid)
        self.assertTrue(self.act(sub='decide',company=self.cid,id=iid,decision='review')['approved'])
        self.assertEqual(self.row(self.cid,iid)['admin_status'],'Waiting for owner')

    def test_edited_script_does_not_get_old_video(self):
        iid=self.submit(self.cid,'instagram',ctype='reel')
        job=self.act(sub='render_reel',company=self.cid,id=iid)['job']
        with d.db() as c:
            work=dict(c.execute('select * from reel_jobs where id=?',(job,)).fetchone())
        self.act(sub='edit',company=self.cid,id=iid,changes=dict(caption='A fresh script.'))
        with patch.object(Path,'read_bytes',side_effect=AssertionError('stale file read')):
            reel_video.finish(d,work,Path(d.HOME)/'old.mp4')
        self.assertEqual(self.act(sub='preview',company=self.cid,id=iid)['localVideo']['state'],'Superseded')

    def test_company_visuals_use_only_the_selected_company_profile(self):
        import json

        second=self.company('Harbor Dental',plats=('instagram',))
        self.act(sub='save',profile=dict(id=second,name='Harbor Dental',website='harbor.example',
                                        industry='Dental care',services='Preventive appointments',audience='Local families',voice='Calm',platforms=['instagram']))
        self.act(sub='approve_company',company=second)
        self.act(sub='reel_settings',company=second,character=0,automatic=True)
        iid=self.submit(second,'instagram',ctype='reel')
        job=self.act(sub='render_reel',company=second,id=iid,character=0)['job']
        with d.db() as c:
            profile=json.loads(c.execute('select profile from reel_jobs where id=?',(job,)).fetchone()[0])
        self.assertEqual(profile['id'],0)
        self.assertIn('Dental care',profile['company_context'])
        self.assertIn('Preventive appointments',profile['company_context'])
        self.assertNotIn('Fictional Presenter',profile['company_context'])

    def test_presenter_identity_survives_company_brief_changes(self):
        with d.db() as c:
            profile=reel_video.character(c,self.cid,self.character)
        job={'company':self.cid}
        root,original,_,_=reel_video.portraits(d,job,profile)
        changed=dict(profile,company_context='New company brief and tone for this campaign.')
        self.assertEqual(reel_video.portraits(d,job,changed)[1],original)
        pinned=root/f'presenter-{self.character}.png'
        pinned.write_bytes(b'fictional presenter reference')
        self.assertEqual(reel_video.portraits(d,job,changed)[1],pinned)
        second=self.company('Unrelated company',plats=('instagram',))
        with d.db() as c:
            with self.assertRaisesRegex(ValueError,'belonging to this company'):
                reel_video.character(c,second,self.character)

    def test_enabled_company_enqueues_new_reels(self):
        iid=self.submit(self.cid,'instagram',ctype='reel')
        with d.db() as c:
            job=reel_video.maybe_queue(d,c,self.cid,iid)
            self.assertEqual(c.execute('select character from reel_jobs where id=?',(job,)).fetchone()[0],self.character)


if __name__=='__main__':
    unittest.main()
