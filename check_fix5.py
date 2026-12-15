"""Owner 13 Dec, item 1: always-on Omni Office (launcher, stop flag, keep-awake, icon, task registration commands).
No processes are started, nothing is registered: subprocess, sockets and the browser are stubbed."""
import desk as d, launcher as L
import tempfile, unittest, struct
from pathlib import Path
from unittest.mock import patch

class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        for t in [patch.object(L, 'DATA', self.dir), patch.object(L, 'STOPPED', self.dir / 'stopped.flag'),
                  patch.object(L, 'LOG', self.dir / 'launcher.log'), patch.object(L, 'ICON', self.dir / 'omni.ico')]:
            t.start(); self.addCleanup(t.stop)

class Session0(unittest.TestCase):
    def test_startup_session_uses_ollama_serve_not_tray_app(self):
        import watchdog as w
        self.assertTrue(w.desktop_session())                       # this test runs in a desktop session
        with patch.object(w, 'desktop_session', return_value=False), patch.object(w, 'running', return_value=False), \
             patch.object(w.subprocess, 'Popen') as po, patch.object(w.Path, 'exists', return_value=True):
            self.assertEqual(w.launch(), 'ran "ollama serve"'); self.assertEqual(po.call_args.args[0][1], 'serve')

class Launcher(Base):
    def test_auto_does_nothing_after_stop_button(self):
        L.STOPPED.write_text('x')
        with patch.object(L.subprocess, 'call') as call: self.assertEqual(L.auto(), 0); call.assert_not_called()
        self.assertIn('stopped from the dashboard', L.LOG.read_text())
    def test_auto_starts_ollama_then_omnidesk_and_restarts_after_crash(self):
        order = []
        with patch.object(L, 'up', return_value=False), patch.object(L, 'start_ollama', side_effect=lambda: order.append('ollama') or 'Ollama already running'), \
             patch.object(L.subprocess, 'call', side_effect=lambda *a, **k: order.append('omnidesk') or (1 if order.count('omnidesk') == 1 else 0)) as call, \
             patch.object(L.time, 'sleep'):
            self.assertEqual(L.auto(), 0)
        self.assertEqual(order, ['ollama', 'omnidesk', 'ollama', 'omnidesk'])      # crash -> wait 1 minute -> start again
        self.assertEqual(call.call_args.kwargs['env']['OMNI_NO_BROWSER'], '1'); self.assertTrue(call.call_args.args[0][1].endswith('run.py'))
        self.assertIn('restarting in 1 minute', L.LOG.read_text())
        out = call.call_args.kwargs['stdout']                                 # windowless: output goes to a real file
        self.assertEqual(Path(out.name), self.dir / 'console.log'); self.assertEqual(call.call_args.kwargs['stdin'], L.subprocess.DEVNULL)
    def test_auto_skips_when_already_running(self):
        with patch.object(L, 'up', return_value=True), patch.object(L.subprocess, 'call') as call:
            self.assertEqual(L.auto(), 0); call.assert_not_called()
    def test_shortcut_opens_dashboard_or_starts_and_clears_stop(self):
        import webbrowser
        with patch.object(L, 'up', return_value=True), patch.object(webbrowser, 'open') as wb:
            self.assertEqual(L.open_dash(), 0); wb.assert_called_once_with(L.URL)
        L.STOPPED.write_text('x')
        ups = iter([False, False, True])
        with patch.object(L, 'up', side_effect=lambda *a: next(ups, True)), patch.object(webbrowser, 'open') as wb, \
             patch.object(L, 'task_exists', return_value=True), patch.object(L.subprocess, 'run') as run, patch.object(L.time, 'sleep'):
            self.assertEqual(L.open_dash(), 0)
        self.assertFalse(L.STOPPED.exists()); self.assertEqual(run.call_args.args[0][:3], ['schtasks', '/Run', '/TN']); wb.assert_called_once()
    def test_shortcut_icon_is_the_omni_pro_logo(self):
        self.assertTrue(L.LOGO_ICO.exists()); p = L.write_icon(L.ICON); b = p.read_bytes()
        self.assertEqual(b, L.LOGO_ICO.read_bytes()); n = struct.unpack('<HHH', b[:6])
        self.assertEqual(n[:2], (0, 1)); self.assertGreaterEqual(n[2], 5)
        sizes = [b[6 + 16 * i] or 256 for i in range(n[2])]; self.assertIn(16, sizes); self.assertIn(256, sizes)
    def test_icon_is_a_valid_multi_size_ico(self):
        with patch.object(L, 'LOGO_ICO', self.dir / 'missing.ico'):   # fallback when the logo file is missing
            p = L.write_icon(L.ICON); b = p.read_bytes()
        self.assertEqual(struct.unpack('<HHH', b[:6]), (0, 1, 6))
        self.assertEqual(b[6 + 16 * 6:6 + 16 * 6 + 8], b'\x89PNG\r\n\x1a\n')
        self.assertTrue(all(len(r) == 16 for r in L.ART))
    def test_task_needs_no_admin(self):
        scripts = []
        with patch.object(L, 'ps', side_effect=lambda s: scripts.append(s) or (1, 'Access is denied')):
            r = L.register()
        self.assertIn('-RunLevel Limited', scripts[0]); self.assertNotIn('Highest', ' '.join(scripts))
        self.assertIn('-RestartInterval (New-TimeSpan -Minutes 1)', scripts[0]); self.assertIn('-AtStartup', scripts[0])
        self.assertIn('-AtLogOn', scripts[1]); self.assertIn('-LogonType Interactive', scripts[1])      # fallback without admin
        self.assertEqual(set(r), {'startup+loggedoff', 'logon'})

class Server(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        d.HOME = Path(tmp.name); d.init()
    def test_stop_button_pauses_auto_restart(self):
        with patch.object(d, 'clean_stop'): self.assertEqual(d.action(dict(op='shutdown')), 'Stopping OmniDesk cleanly')
        self.assertTrue((d.HOME / 'stopped.flag').exists())
    def test_keep_awake_and_background_start(self):
        with patch('ctypes.windll.kernel32.SetThreadExecutionState', return_value=1) as st:
            self.assertTrue(d.awake()); self.assertEqual(st.call_args.args[0], 0x80000001)
            d.awake(False); self.assertEqual(st.call_args.args[0], 0x80000000)
        src = Path(d.__file__).read_text(encoding='utf8'); self.assertIn("os.environ.get('OMNI_NO_BROWSER')!='1'", src)
    def test_cmd_files(self):
        here = Path(d.__file__).parent
        self.assertIn('stopped.flag', (here / 'Stop.cmd').read_text()); self.assertIn('del "%OMNI_DATA%\\stopped.flag"', (here / 'Start.cmd').read_text())
        self.assertIn('launcher.py --install', (here / 'OfficeSetup.cmd').read_text())

if __name__ == '__main__':
    unittest.main()
