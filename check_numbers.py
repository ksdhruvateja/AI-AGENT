"""Owner 13 Dec: every dashboard number comes from one shared definition (ui.numbers) and they all agree:
KPIs = pipeline chart = Omni Office counters = Leads page filters. Also Recent opportunities (newest 60+). No network or model."""
import desk as d, ui, office, watchdog
from check_ui import Base
import sqlite3, shutil, tempfile, unittest
from pathlib import Path
from unittest.mock import patch

def views(c, now):
    o = d.action(dict(op='ui', sub='overview'))
    k = {x['key']: x['total'] for x in o['kpis']}; p = {x['stage']: x['n'] for x in o['pipeline']}
    with patch.object(watchdog, 'status', return_value={'online': True}):
        f = {x['key']: x['n'] for x in office.counters(c, now)}
    return o, k, p, f

class Agree(Base):
    def fixture(self):
        for i in range(4): self.prospect(f'q{i}.com', 75, discovered=self.now - 100 - i)          # qualified
        for i in range(3): self.prospect(f'l{i}.com', 40, discovered=self.now - 200 - i)          # discovered only
        self.prospect('gone.com', 90, status='Dismissed')                                          # dismissed: counted nowhere
        lid = self.lead('pat@reply-co.com', 'Reply Co')
        with d.db() as c:
            c.execute("insert into mail(lid,subject,body,state,created,sent,approved) values(?,'Hi','x','Accepted',?,?,'owner')", (lid, self.now - 300, self.now - 300))
            c.execute("insert into mail(lid,subject,body,state,created,sent,approved) values(?,'Hi again','x','Accepted',?,?,'owner')", (lid, self.now - 250, self.now - 250))
            for t in (self.now - 90, self.now - 80):        # two replies from the same company
                c.execute("insert into conversations(lid,token,sender,subject,body,received,intent,action9) values(?,?,'s','Re','ok',?,'Interested','Interested · rule')", (lid, f't{t}', t))
        return lid
    def test_kpis_pipeline_and_office_agree(self):
        self.fixture()
        with d.db() as c: o, k, p, f = views(c, self.now)
        for key, stage in ui.KPI_STAGE.items():
            if key in k: self.assertEqual(k[key], p[stage], key)
        self.assertEqual((k['found'], k['qualified'], k['sent'], k['replies']), (8, 5, 1, 1))   # two emails and two replies = one company
        self.assertEqual((f['replies'], f['meetings'], f['wins']), (p['Replied'], p['Meeting'], p['Won']))
        self.assertEqual(f['leads'], k['found'])                      # all discovered today in this fixture
        self.assertEqual(f['sent'], k['sent'])
        leads = d.action(dict(op='ui', sub='leads', size=100))
        self.assertEqual(leads['total'], k['found'])                  # the Leads page lists the same companies
        for x in o['pipeline']:
            n = d.action(dict(op='ui', sub='leads', stage=x['stage'], size=100))['total']
            self.assertEqual(n, x['now'], x['stage'])                 # clicking a stage shows the companies still at it
        self.assertEqual(sum(x['now'] for x in o['pipeline']), p['Discovered'])
    def test_recent_opportunities_newest_60_plus(self):
        self.prospect('low.com', 40, discovered=self.now - 10)
        self.prospect('old60.com', 61, discovered=self.now - 5000)
        self.prospect('new80.com', 80, discovered=self.now - 20, city='Austin')
        with d.db() as c: c.execute("insert into contacts(domain,name,email,role,active) values('new80.com','Pat','pat@new80.com','Owner',1)")
        self.prospect('gone.com', 95, status='Dismissed')
        o = d.action(dict(op='ui', sub='overview'))['opportunities']
        self.assertEqual([x['company'] for x in o], ['New80', 'Old60'])
        self.assertEqual(set(o[0]), {'key', 'company', 'city', 'state', 'score', 'stage', 'contact', 'discovered'})
        self.assertEqual((o[0]['city'], o[0]['score'], o[0]['stage'], o[0]['contact']), ('Austin', 80, 'Qualified', 'pat@new80.com'))

class LiveCopy(unittest.TestCase):
    """The same agreement on a copy of the real database (read-only copy, skipped if it is not there)."""
    def test_live_numbers_agree(self):
        import os
        if not os.getenv('OMNI_TEST_DB'): self.skipTest('set OMNI_TEST_DB to a disposable copy')
        src = Path(os.environ['OMNI_TEST_DB'])
        if not src.exists(): self.skipTest('no live database')
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        a = sqlite3.connect(f'file:{src}?mode=ro', uri=True); b = sqlite3.connect(Path(tmp.name) / 'desk.sqlite'); a.backup(b); a.close(); b.close()
        d.HOME = Path(tmp.name); d.init()
        with d.db() as c: o, k, p, f = views(c, d.now())
        for key, stage in ui.KPI_STAGE.items():
            if key in k: self.assertEqual(k[key], p[stage], key)
        self.assertEqual((f['replies'], f['wins']), (p['Replied'], p['Won']))
        self.assertEqual(d.action(dict(op='ui', sub='leads', size=100))['total'], k['found'])

if __name__ == '__main__':
    unittest.main()
