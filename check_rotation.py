import json
from unittest.mock import patch
from check_marketing import Base
import desk
import rotation

class Rotation(Base):
    def setUp(self):
        super().setUp()
        clock=patch.object(desk,'now',return_value=1800000000)
        clock.start()
        self.addCleanup(clock.stop)
        for name, team in [('Amber Studio',['22']),('Blue Hardware',['04'])]:
            self.data=rotation.action(desk,dict(sub='save',name=name,hours=1,enabled=True,team=team,requirements=name))
        self.one,self.two=[co['id'] for co in self.data['companies']]

    def test_twelve_hours(self):
        with desk.db() as c:
            start=rotation.state(c)['last']
            for step in range(1,1441):
                s=rotation.advance(c,start+step*30,True)
                self.assertEqual(s['company'],[self.one,self.two][(step//120)%2])
            self.assertEqual(s['cycle'],7)

    def test_focus_sleep_and_idle(self):
        with desk.db() as c:
            t=rotation.state(c)['last']+5000
            self.assertEqual(rotation.advance(c,t)['left'],3600)
            rotation.advance(c,t+10,True,(self.two,.25))
            for i in range(1,31):
                s=rotation.advance(c,t+10+i*30,True)
            self.assertEqual((s['company'],s['left']),(self.one,3590))
            for i in range(1,11):
                s=rotation.advance(c,t+910+i*30,False)
            self.assertEqual(s['company'],self.two)
            self.assertFalse(rotation.available(c,self.one,'22'))
            self.assertTrue(rotation.available(c,self.one,'22',True))
            self.assertFalse(rotation.available(c,self.one,'04',True))

    def test_scoped_work(self):
        for cid in (self.one,self.two):
            rotation.action(desk,dict(sub='strategy',company=cid,title='Plan',state='Working'))
        with patch.object(rotation.threading,'Thread') as thread:
            rotation.tick(desk)
            job=thread.call_args.kwargs['args'][1]
        with patch('models._run',return_value={'response':json.dumps(dict(draft='Review the plan',question=''))}) as model:
            rotation.execute(desk,job)
            prompt=model.call_args.args[1]['prompt']
            self.assertIn('Amber Studio',prompt)
            self.assertNotIn('Blue Hardware',prompt)
        first,second=rotation.action(desk,{})['companies']
        self.assertEqual(first['work'][0]['result'],'Review the plan')
        self.assertEqual(second['work'][0]['state'],'Queued')

    def test_confirm(self):
        q='give Amber Studio three hours'
        reply=desk.action(dict(op='chief',sub='ask',q=q))
        self.assertEqual(rotation.action(desk,{})['companies'][0]['hours'],1)
        desk.action(dict(op='chief',sub='control',confirm=True,**reply['action']))
        self.assertEqual(rotation.action(desk,{})['companies'][0]['hours'],3)


    def test_idle_practice_is_generic(self):
        with patch('models._run',return_value={'response':'Review with a fictional example'}) as model:
            rotation.practice(desk)
            self.assertNotEqual(model.call_args.kwargs['agent'],'22')
            prompt=model.call_args.args[1]['prompt']
            self.assertNotIn('Amber Studio',prompt)
            self.assertNotIn('Blue Hardware',prompt)
        self.assertEqual(len(rotation.action(desk,{})['practice']),1)

