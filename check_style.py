"""Calm restyle (owner 13 Dec, dashboard-reference.png): logo and favicon served locally, the date-range pill, the icon rail,
the rounded bar chart and bubble chart. No network, Ollama or Gmail."""
import desk as d, ui, check_ui as cu
import unittest, json, threading, urllib.request, urllib.error, re, shutil, subprocess
from pathlib import Path
from unittest.mock import patch
ROOT = Path(d.__file__).parent

class Images(cu.Base):
    def test_logo_and_favicon_are_served_and_nothing_else(self):
        srv = d.ThreadingHTTPServer(('127.0.0.1', 0), d.Handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close); self.addCleanup(srv.shutdown)
        u = 'http://127.0.0.1:' + str(srv.server_port)
        with patch.object(d, 'URL', u):
            for path, mime, magic in (('/favicon.ico', 'image/x-icon', b'\x00\x00\x01\x00'), ('/static/img/favicon.ico', 'image/x-icon', b'\x00\x00\x01\x00'),
                                      ('/static/img/logo-64.png', 'image/png', b'\x89PNG'), ('/static/img/logo.png', 'image/png', b'\x89PNG')):
                with urllib.request.urlopen(u + path) as r:
                    self.assertEqual(r.headers['Content-Type'], mime, path); self.assertTrue(r.read().startswith(magic), path)
            for bad in ('/static/img/../desk.py', '/static/img/%2e%2e/desk.py', '/static/img/missing.png', '/static/img/logo.exe', '/static/img/Logo.PNG', '/static/img/x/logo.png'):
                with self.assertRaises(urllib.error.HTTPError, msg=bad) as e: urllib.request.urlopen(u + bad)
                e.exception.close()
            with urllib.request.urlopen(u) as r: page = r.read().decode()
            self.assertIn('rel=icon href="/static/img/favicon.ico"', page)

class Range(cu.Base):
    def test_date_range_pill_changes_the_activity_window_only(self):
        for span, n in ((7, 7), (30, 30), (90, 90), ('90', 90), (45, 30), ('x', 30), (None, 30)):
            o = self.ui('overview', range=span) if span is not None else self.ui('overview')
            self.assertEqual(o['range'], n); self.assertEqual(len(o['activity']['days']), n, span)
        a, b = self.ui('overview', range=7), self.ui('overview', range=90)
        self.assertEqual(a['kpis'], b['kpis']); self.assertEqual(a['pipeline'], b['pipeline'])   # totals do not depend on the pill

class Shell(unittest.TestCase):
    def test_rail_topbar_and_controls_keep_every_function(self):
        page = (ROOT / 'index.html').read_text(encoding='utf8'); js = (ROOT / 'static/js/app.js').read_text(encoding='utf8')
        self.assertEqual(re.findall(r'<nav[^>]*>', page), ['<nav hidden>'])      # older pages write their own menu into the first <nav>: only the hidden one, never the rail
        for hook in ('id=sidenav', 'class=raillogo', 'OMNI PRO', 'id=range', 'Last 30 days', 'id=ownerav', 'id=statuscard', 'id=bell', 'id=gsearch', 'id=title', 'id=live', 'class="iconbtn menu"'):
            self.assertIn(hook, page, hook)
        for fn in ('toggleMail()', 'toggleDiscovery()', 'emergency()', 'stopApp()', 'data-tip=', 'function statusMenu', 'function setRange', "range:RANGE"):
            self.assertIn(fn, js, fn)
        css = (ROOT / 'static/css/app.css').read_text(encoding='utf8')
        for rule in ('--bg:#ececec', '.sidenav button[data-tip]:hover::after', '.kpill', '.bubblewrap', '.stagepill', '.rangepill'):
            self.assertIn(rule, css, rule)

@unittest.skipUnless(shutil.which('node'), 'node not installed')
class Charts(unittest.TestCase):
    def node(self, code):
        src = (ROOT / 'static/js/charts.js').read_text(encoding='utf8')
        r = subprocess.run(['node', '-e', 'const esc=s=>String(s);' + src + '\n' + code], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr); return json.loads(r.stdout)
    def test_bar_chart_draws_one_rounded_bar_per_day(self):
        out = self.node("const days=[...Array(30)].map((_,i)=>1796600000+i*86400),v=days.map((_,i)=>i%5);const s=barChart('t',days,v);"
                        "console.log(JSON.stringify({bars:(s.match(/<rect /g)||[]).length,round:(s.match(/rx=/g)||[]).length,empty:barChart('e',days,days.map(()=>0)).includes('No emails sent')}))")
        self.assertEqual(out, {'bars': 30, 'round': 30, 'empty': True})
    def test_bubbles_do_not_overlap_and_legend_lists_every_step(self):
        out = self.node("const it=[411,35,33,1,1,1,0,0,0].map((n,i)=>({label:'S'+i,n,color:'#ccc'}));const s=bubbles(it);"
                        "const c=[...s.matchAll(/<circle cx=([\\d.]+) cy=([\\d.]+) r=([\\d.]+)/g)].map(m=>m.slice(1).map(Number));"
                        "let overlap=0;for(let i=0;i<c.length;i++)for(let j=i+1;j<c.length;j++)if(Math.hypot(c[i][0]-c[j][0],c[i][1]-c[j][1])<c[i][2]+c[j][2])overlap++;"
                        "const inside=c.every(([x,y,r])=>x-r>=0&&x+r<=300&&y-r>=0&&y+r<=230);"
                        "console.log(JSON.stringify({circles:c.length,overlap,inside,legend:(s.match(/<button /g)||[]).length,none:bubbles(it.map(x=>({...x,n:0}))).includes('No companies yet')}))")
        self.assertEqual(out, {'circles': 6, 'overlap': 0, 'inside': True, 'legend': 9, 'none': True})

if __name__ == '__main__': unittest.main()
