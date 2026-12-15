"""Offline company-isolation and safety checks for Marketing Intelligence."""
import tempfile, unittest
from pathlib import Path
import desk as d, marketing

class MarketingIntelligenceChecks(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.old=d.HOME; d.HOME=Path(self.tmp.name); self.addCleanup(setattr,d,'HOME',self.old)
        d.init()
        self.cid=d.action(dict(op='marketing',sub='save',profile=dict(name='Intelligence Test',website='https://example.com',industry='Services',services='Consulting',audience='Owners',voice='Plain',platforms=['linkedin'])))['id']
        with d.db() as c:
            c.execute("insert into company_assets(company_id,kind,name,path,sha256,bytes,added) values(?,?,?,?,?,?,?)",(self.cid,'logo','logo.png','', 'a'*64,1,1))
            c.execute("update companies set logo=? where id=?",(c.execute('select max(id) from company_assets').fetchone()[0],self.cid))
            marketing.approve_company(c,self.cid)
        self.categories=('visual_realism voice_naturalness facial_consistency lip_sync emotional_connection storytelling hook audience_relevance brand_consistency cta factual_accuracy originality technical platform_compliance commercial_rights').split()
    def api(self,**dct): return d.action(dict(op='marketing',**dct))
    def test_research_sources_and_personas_are_company_scoped(self):
        self.api(sub='persona_save',company=self.cid,name='Local owner',customer='Owner',problem='Manual intake',goal='Save time',evidence='Owner interview 5',hypotheses='Might need CRM')
        with self.assertRaisesRegex(ValueError,'source'):
            self.api(sub='research_note',company=self.cid,kind='verified',topic='Demand',finding='Increasing demand',source='')
        self.api(sub='research_note',company=self.cid,kind='hypothesis',topic='Demand',finding='Could be seasonal')
        data=self.api(sub='overview',company=self.cid)
        self.assertEqual(data['personas'][0]['evidence'],'Owner interview 5')
        self.assertEqual(data['research'][0]['kind'],'hypothesis')
        with self.assertRaisesRegex(ValueError,'company'):
            self.api(sub='persona_save',company=self.cid+999,name='cross tenant')
    def test_characters_are_adult_fictional_and_inactive(self):
        with self.assertRaisesRegex(ValueError,'fictional adult'):
            self.api(sub='character_save',company=self.cid,name='Too young',adult_age=17)
        self.api(sub='character_save',company=self.cid,name='Avery',adult_age=28,appearance='Original fictional look',reference='Owner reviewed description',reference_approved=True,voice_profile='Licensed synthetic voice only')
        row=self.api(sub='overview',company=self.cid)['characters'][0]
        self.assertEqual(row['fictional'],1); self.assertEqual(row['active'],0); self.assertEqual(row['adult_age'],28)
    def test_quality_requires_all_scores_calibration_and_no_critical_failures(self):
        asset=self.api(sub='asset',company=self.cid,kind='photo',name='test.png',data='data:image/png;base64,aQ==')['id']
        scores={k:95 for k in self.categories}
        with self.assertRaisesRegex(ValueError,'all 15'):
            self.api(sub='quality_review',company=self.cid,asset_id=asset,scores={'factual_accuracy':100},human_calibrated=True)
        blocked=self.api(sub='quality_review',company=self.cid,asset_id=asset,scores=scores,human_calibrated=False)
        self.assertFalse(blocked['passed']); self.assertTrue(blocked['calibration_pending'])
        blocked=self.api(sub='quality_review',company=self.cid,asset_id=asset,scores=scores,human_calibrated=True,hard_failures=['Unlicensed voice'])
        self.assertFalse(blocked['passed']); self.assertIn('Unlicensed voice',blocked['hard_failures'])
        passed=self.api(sub='quality_review',company=self.cid,asset_id=asset,scores=scores,human_calibrated=True)
        self.assertTrue(passed['passed']); self.assertEqual(passed['overall'],95)
    def test_quality_cannot_review_another_company_asset(self):
        other=self.api(sub='save',profile=dict(name='Other tenant',website='https://other.example',industry='Care',services='Care',audience='Families',voice='Warm',platforms=['linkedin']))['id']
        asset=self.api(sub='asset',company=self.cid,kind='photo',name='test.png',data='data:image/png;base64,aQ==')['id']
        with self.assertRaisesRegex(ValueError,'does not belong'):
            self.api(sub='quality_review',company=other,asset_id=asset,scores={k:99 for k in self.categories},human_calibrated=True)

if __name__=='__main__': unittest.main()
