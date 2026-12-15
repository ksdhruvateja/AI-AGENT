"""Offline end-to-end acceptance run for the 28 registered OmniDesk agents.

Run from this directory with python verify_all_agents.py. Only fresh test
databases and simulated external services are used. No mail or posts leave
the machine. Each sales group checks business output through app entry points.
"""
import json
import threading
import unittest
from unittest.mock import patch

import agents
import desk as d
import discovery
import gateway
import marketing
import models
from check_marketing import Base


class MarketingJourney(Base):
    def test_marketing_journey(self):
        formats = {
            'linkedin': ('21', 'post'),
            'instagram': ('22', 'reel'),
            'facebook': ('23', 'post'),
            'x': ('26', 'thread'),
            'reddit': ('27', 'post'),
            'youtube': ('28', 'short'),
        }
        self.assertEqual({'seo': '20', **{platform: spec[0] for platform, spec in formats.items()}},
                         marketing.SPECIALIST)
        cid = self.company('Harborline Workshop', plats=('seo', *formats))
        page = '<html><title>Services</title><h1>Services</h1><img src="photo.jpg"></html>'
        with patch.object(discovery, 'crawl', return_value={'https://harborline.example/': page}):
            audit = self.act(sub='seo_audit', company=cid)
        self.assertEqual(audit['pages'], 1)
        self.assertIn('1 image(s) missing alt text', audit['findings'][0]['issues'])

        expected = {}
        real_thread = threading.Thread
        for platform, (agent, kind) in formats.items():
            caption = f'For {platform}: show how a workshop sorts requests before taking on a new job.'
            job = self.act(sub='draft', company=cid, platform=platform, format=kind,
                           brief='Demonstrate a simple intake routine with an example.')
            self.assertEqual((job['agent'], job['status']), (agent, 'Queued'))
            workers = []
            def capture_worker(*args, **kwargs):
                worker = real_thread(*args, **kwargs)
                workers.append(worker)
                return worker
            response = json.dumps({'caption': caption, 'ctype': 'post', 'objective': 'education'})
            with patch.object(models, 'run', return_value={'response': response}) as model, \
                    patch.object(marketing.threading, 'Thread', side_effect=capture_worker):
                self.assertEqual(marketing.tick(d), 1)
                workers[0].join(timeout=15)
                self.assertFalse(workers[0].is_alive(), 'Marketing worker did not finish')
            self.assertEqual(model.call_args.args[-1], agent)
            expected[platform] = (agent, kind, caption)

        overview = self.act(sub='overview', company=cid)
        self.assertEqual(len(overview['jobs']), 6)
        self.assertTrue(all(job['status'] == 'Done' for job in overview['jobs']))
        cards = {item['platform']: item for item in overview['review']}
        self.assertEqual({platform: (item['agent'], item['ctype'], item['caption'])
                          for platform, item in cards.items()}, expected)
        self.assertTrue(all(item['status'] == 'MODIFICATIONS_REQUIRED' for item in cards.values()))
        self.assertTrue(all('Independent quality review' in item['manager_note'] for item in cards.values()))

        # Simulate the human review path for a post and an Instagram Reel.
        for platform in ('linkedin', 'instagram'):
            item = cards[platform]
            if platform == 'instagram':
                import base64
                asset = self.act(sub='asset', company=cid, kind='video', name='sample.mp4',
                                 data=base64.b64encode(b'test video content').decode())
                self.act(sub='edit', company=cid, id=item['id'], changes={'media': [asset['id']]})
            self.assertFalse(self.act(sub='decide', company=cid, id=item['id'], decision='review')['approved'])
            self.quality_review(cid, item['id'])
            self.assertTrue(self.act(sub='decide', company=cid, id=item['id'], decision='review')['approved'])
            cards_waiting = self.act(sub='overview', company=cid, platform=platform)['review']
            self.assertEqual([(row['id'], row['admin_status']) for row in cards_waiting],
                             [(item['id'], 'Waiting for owner')])
            self.assertFalse(self.publish(cid, item['id'])['ok'])
            self.act(sub='decide', company=cid, id=item['id'], decision='approve')
            self.assertEqual(self.publish(cid, item['id'])['why'], 'no connector')

        # A simulated externally reported publication without a URL is unverified.
        with d.db() as c:
            c.execute("update content set status='PUBLISHED' where id=?", (cards['facebook']['id'],))
        gateway.tick(d)
        overview = self.act(sub='overview', company=cid)
        self.assertEqual(len(overview['monitors']), 1)
        self.assertEqual(overview['monitors'][0]['verified'], 0)
        self.assertIn('No verifiable live URL', overview['monitors'][0]['evidence'])


WORKFLOWS = (
    ('01 02 03 04 06 07 09 10 11 17 19', 'check_e2e.Simulation.test_full_journey'),
    ('05', 'check_p4.Agent05.test_design_traces_and_flags'),
    ('08', 'check_p2.Agent08.test_followup_drafted_reviewed_and_queued_in_thread'),
    ('12', 'check_p4.Agent12.test_metrics_reports_recommendations'),
    ('13', 'check_p5.Agent1314.test_enterprise_supplier_page'),
    ('14 18', 'check_p5.Agent1314.test_partner_program_and_proposal18'),
    ('15', 'check_p5.Agent15.test_checklist_missing_renewal_never_banking'),
    ('16', 'check_p5.Agent16.test_scan_detail_decide_alerts'),
    ('20 21 22 23 24 25 26 27 28', 'verify_all_agents.MarketingJourney.test_marketing_journey'),
)


if __name__ == '__main__':
    covered = {agent for group, _ in WORKFLOWS for agent in group.split()}
    registered = {row[0] for row in agents.REGISTRY}
    if covered != registered or len(covered) != 28:
        raise SystemExit(f'Coverage mismatch. Missing: {registered - covered}; extra: {covered - registered}')
    failures = []
    for group, name in WORKFLOWS:
        suite = unittest.defaultTestLoader.loadTestsFromName(name)
        result = unittest.TextTestRunner(verbosity=1).run(suite)
        print(f"{'PASS' if result.wasSuccessful() else 'FAIL'} agents {group}", flush=True)
        if not result.wasSuccessful() or result.testsRun != 1 or result.skipped:
            failures.extend(group.split())
    if failures:
        raise SystemExit(f'Failed or skipped agents: {", ".join(failures)}')
    print('PASS: 28/28 agents exercised with simulated external services.')
