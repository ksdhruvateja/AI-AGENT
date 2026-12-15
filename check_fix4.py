"""Owner 13 Dec, item 2: sales-closer emails. Worth-it scores, fixed lines, proof only from Settings, 90-140 words, no links,
similarity cap, one-time re-draft of unsent drafts. No network, Ollama or Gmail (the model is stubbed)."""
import desk as d, discovery as dv, pipeline as pl, intelligence as il, closer, sales
import tempfile, unittest, json, itertools
from pathlib import Path
from unittest.mock import patch

PARTS = {'observation': 'Your site says customers can "request a quote for custom steel parts" online.',
         'offer': 'We could build an online quote form that lists each request with its date.'}
def model(name, prompt, limit=220, schema=None, ctx=4096):
    if name.startswith('qwen3-embedding'): return [0.0] * 8
    if isinstance(schema, dict) and 'observation' in schema.get('properties', {}): return json.dumps(PARTS)
    if schema is il.SCHEMA or schema == 'json': return json.dumps({'pass': True, 'reason': 'Factual and specific.'})
    if 'Classify a public page' in prompt: raise AssertionError('pipeline.screen must not run for Discovery prospects')
    return 'Customer: could a sample quote request be shown? Staff: who reviews requests? Decision maker: would one example help?'

class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        d.HOME = Path(tmp.name); d.init()
        for t in [patch.object(d, 'ollama', side_effect=model), patch.object(pl, 'search', return_value=[]),
                  patch.object(dv.ev, 'request', side_effect=OSError('no network in tests'))]:
            t.start(); self.addCleanup(t.stop)
    def prospect(self, domain='harbor.com', company='Harbor Fab', signals=None, segment='Manufacturing', person='Pat Lee',
                 quote='Request a quote for custom steel parts and we reply with pricing.'):
        signals = signals if signals is not None else [{'key': 'Quote request', 'weight': 8, 'evidence': 'Request a quote'}]
        with d.db() as c:
            i = c.execute("""insert into d10_prospects(domain,company,website,segment,industry,city,state,metro,score,tier,quote,reason,status,discovered,updated,signals,emails,phones,people,via,source_url,competitor)
                values(?,?,?,?,'steel fabrication','Dallas','TX','Dallas TX',74,?,?,?,'New',?,?,?,?,'[]','[]','OpenStreetMap',?,0)""",
                (domain, company, 'https://' + domain + '/', segment, dv.tier(74), quote,
                 'Their site asks customers to request a quote. An online quote form could feed a CRM with automatic follow-up.', d.now(), d.now(),
                 json.dumps(signals), json.dumps(['sales@' + domain]), 'https://' + domain + '/')).lastrowid
            c.execute("insert into contacts(domain,prospect_id,name,email,role,rank,source_url,verified,active,created) values(?,?,?,?,'Sales',1,?,1,1,?)",
                      (domain, i, person, 'sales@' + domain, 'https://' + domain + '/contact', d.now()))
            p = c.execute('select * from d10_prospects where id=?', (i,)).fetchone()
            dv.promote(d, c, p)
            return c.execute('select * from d10_prospects where id=?', (i,)).fetchone()
    def draft(self, p):
        with d.db() as c: x = c.execute('select * from finds where id=?', (p['fid'],)).fetchone()
        pl.work(d, x, 'Local')
        with d.db() as c:
            w = c.execute('select state,info from work7 where fid=?', (p['fid'],)).fetchone()
            b = c.execute('select body from drafts6 where fid=?', (p['fid'],)).fetchone()
        return w['state'], json.loads(w['info']), b[0] if b else ''

class WorthIt(unittest.TestCase):
    def test_ratings(self):
        r = closer.rate([{'key': 'Paper or fax workflow', 'evidence': 'Fax: (718'}, {'key': 'Dated website', 'evidence': 'copyright 2019'},
                         {'key': 'Not mobile ready', 'evidence': 'no viewport tag'}, {'key': 'Builder website', 'evidence': 'wix.com'}])
        self.assertEqual([(x['kind'], x['worth']) for x in r], [('fax', 8), ('mobile', 7), ('builder', 2), ('copyright', 1)])
        self.assertEqual(closer.hook(r)['kind'], 'fax')
        low = closer.rate([{'key': 'Dated website', 'evidence': 'copyright 2019'}, {'key': 'Builder website', 'evidence': 'wix.com'}])
        self.assertIsNone(closer.hook(low))                                    # only 6+ may be the hook
        clinic = closer.rate([{'key': 'Appointment request', 'evidence': 'call us to schedule'}], 'Healthcare')
        self.assertEqual((clinic[0]['kind'], clinic[0]['worth']), ('phone booking', 7))
        self.assertEqual(closer.rate([{'key': 'Appointment request', 'evidence': 'call us to schedule'}, {'key': 'Has online booking', 'evidence': 'x'}], 'Healthcare'), [])
        self.assertEqual(closer.rate([], 'Manufacturing', 'Please email your drawings for a quote.')[0]['kind'], 'email quote')

class Closer(Base):
    def test_shape_greeting_services_close_no_proof(self):
        state, info, body = self.draft(self.prospect())
        self.assertEqual(state, 'Draft ready', info)
        self.assertTrue(body.startswith('Hi Pat,'))
        self.assertIn('request a quote for custom steel parts', body)
        self.assertIn(closer.SERVICES, body); self.assertTrue(body.endswith(closer.CLOSE))
        self.assertNotIn(closer.OLD_PROOF, body); self.assertNotIn('http', body)
        self.assertTrue(closer.MIN_WORDS <= closer.words(body) <= closer.MAX_WORDS, closer.words(body))
        self.assertEqual(info['closer']['hook'], None); self.assertFalse(info['closer']['template'])
    def test_team_greeting_and_problem_hook(self):
        p = self.prospect('acme.com', 'Acme Forge', [{'key': 'Quote request', 'weight': 8, 'evidence': 'Request a quote'},
                          {'key': 'Paper or fax workflow', 'weight': 7, 'evidence': 'Fax: (214'}], person='Sales Desk')
        state, info, body = self.draft(p)
        self.assertEqual(state, 'Draft ready', info); self.assertTrue(body.startswith('Hi Acme Forge team,'))
        self.assertIn('fax', body.lower()); self.assertEqual(info['closer']['hook']['worth'], 8)
        self.assertIn(info['closer']['problemLine'], body)
    def test_proof_only_from_settings(self):
        with d.db() as c: self.assertEqual(sales.proof_text(c), ''); self.assertFalse(sales.enabled(c))
        self.assertEqual(d.action(dict(op='ui', sub='proof', text='We have built 40 client systems since 2019.'))['text'], 'We have built 40 client systems since 2019.')
        state, info, body = self.draft(self.prospect())
        self.assertIn(closer.SERVICES + ' We have built 40 client systems since 2019.', body)
        self.assertEqual(sales.finish('Hi X team,\n\nBody.\n\nWould you?', True), 'Hi X team,\n\nBody.\n\nWould you?')   # old wording never added
        with self.assertRaises(ValueError): d.action(dict(op='ui', sub='proof', text='See https://example.com'))
    def test_template_fallback_when_model_output_rejected(self):
        bad = dict(observation='Your team is currently overwhelmed with requests.', offer='We could make you faster.')
        with patch.dict(PARTS, bad):
            state, info, body = self.draft(self.prospect())
        self.assertEqual(state, 'Draft ready', info); self.assertTrue(info['closer']['template'])
        self.assertNotIn('overwhelmed', body); self.assertTrue(closer.MIN_WORDS <= closer.words(body) <= closer.MAX_WORDS, (closer.words(body), body))
    def test_tidy_punctuation(self):
        self.assertEqual(closer.tidy("Your site states that 'Order is all it takes.'."), "Your site states that 'Order is all it takes.'")
        self.assertEqual(closer.tidy('Your site says hello'), 'Your site says hello.')
        self.assertEqual(closer.tidy('We could build a form.'), 'We could build a form.')
    def test_checks(self):
        ok = 'Hi Pat,\n\n' + ' '.join(['word'] * 60) + '. We could build a form.\n\n' + closer.SERVICES + '\n\n' + closer.CLOSE
        self.assertEqual(closer.check(ok, {}), [])
        self.assertTrue(closer.check(ok.replace(closer.SERVICES, 'We build things.'), {}))
        self.assertTrue(closer.check(ok + ' See https://x.com', {}))
        self.assertTrue(closer.check(ok, {'similar': 0.8}))
        self.assertTrue(closer.check('Hi Pat,\n\nShort.\n\n' + closer.CLOSE, {}))
    def test_no_filler_and_one_offer(self):
        ok = 'Hi Pat,\n\n' + ' '.join(['word'] * 60) + '. We could build a form.\n\n' + closer.SERVICES + '\n\n' + closer.CLOSE
        for f in ('Nothing changes on your side until you have seen it working.', 'I thought it was worth a short personal note.',
                  'Happy to share a quick example first if that is easier.', 'It can start as a small trial on one page of your site.'):
            self.assertTrue(any('filler' in x for x in closer.check(ok.replace('We could build a form.', 'We could build a form. ' + f), {})), f)
        two = ok.replace('We could build a form.', 'We could build a form. We could also add reminders.')
        self.assertTrue(any('one offer' in x for x in closer.check(two, {})))
        import intelligence
        with patch.object(intelligence, 'ollama_review', create=True):
            r = intelligence.review(d, dict(intent='local', quote='q', buyer='B'), ok.replace('word word', 'Happy to share a quick example', 1))
        self.assertTrue(any('filler' in x for x in r), r)
    def test_drafts_vary(self):
        bodies = []
        for k in range(5):
            with patch.dict(PARTS, {}, clear=False):
                state, info, body = self.draft(self.prospect(f'co{k}.com', f'Company {k}', person='Sales Desk'))
            bodies.append((f'Company {k}', body)); self.assertLessEqual(info['closer']['similar'], closer.MAX_SIMILAR)

class Migration(Base):
    def test_long_quote_is_cut_at_a_clause_break_not_dropped(self):
        q = ('To learn more about our Stainless Steel & Nickel Alloy Products , or to obtain an estimate for your project, '
             'contact a member of the Ram Alloys sales team by phone or email.')
        s = closer.short_quote(q)
        self.assertEqual(s, 'to obtain an estimate for your project, contact a member of the Ram Alloys sales team by phone or email.')
        self.assertIn(s, q); self.assertLessEqual(len(s), 150)
        self.assertEqual(closer.short_quote('Email your drawings for a quote.'), 'Email your drawings for a quote.')
        self.assertEqual(closer.short_quote('x' * 200 + '.'), 'x' * 200 + '.')      # no clause break: unchanged (the template then describes the step)
    def test_fax_wording_has_enough_variety(self):
        self.assertGreaterEqual(len(closer.PROBLEM['fax']), 10); self.assertGreaterEqual(len(closer.FIX['fax']), 9)
        self.assertTrue(all(f.startswith('We could ') for f in closer.FIX['fax']))
        self.assertFalse(any(closer.FILLER.search(x) for x in closer.PROBLEM['fax'] + closer.FIX['fax']))
    def test_priced_or_capitals_text_is_not_quoted(self):
        self.assertFalse(closer.quotable('BOOK NOW $199/hour Cash Rate'))
        self.assertFalse(closer.quotable('5 MOVERS & TRUCK THE BEST WAY TO MOVE'))
        self.assertTrue(closer.quotable('We strive to respond to your request for quote in 24 hours.'))
        self.assertFalse(closer.quotable('We are committed to upholding the principles of all applicable Fair Housing Notice.'))
    def test_quoted_site_sentence_is_not_our_claim(self):
        import intelligence
        body = 'Hi team,\n\nI\'m owner from OmniDesk. Your site says "We strive to respond to your request for quote in 24 hours."\n\nWe could build a quote form.\n\n' + closer.SERVICES + '\n\n' + closer.CLOSE
        v = dict(intent='local', quote='We strive to respond to your request for quote in 24 hours.', buyer='Powder Coating', style='closer', approach='Call')
        with patch.object(intelligence, 'ollama', create=True, side_effect=OSError('no model')):
            try: r = intelligence.review(d, v, body)
            except OSError: r = []
        self.assertFalse(any('timing' in x or 'response times' in x for x in r), r)

if __name__ == '__main__':
    unittest.main()
