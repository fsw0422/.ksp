"""Tests for browser.sh's hook. They run on a throwaway home folder and a stand-in
browser that only answers the version check, never the real one."""
import json, os, subprocess, tempfile, threading, time, unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / 'browser.sh'
IDLE = 300


class Browser(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200 if self.server.running.exists() else 503)
        self.end_headers()
        if self.path == '/json/list':
            pages = [{'type': 'page', 'id': '1', 'url': 'about:blank'}, {'type': 'page', 'id': '2', 'url': 'https://example.com'}]
            self.wfile.write(json.dumps(pages).encode())

    def log_message(self, *args):
        pass


class HookTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.running = self.home / 'running'
        self.running.touch()
        (self.home / 'browsers/chromium-1/chrome-mac-arm64/Google Chrome for Testing.app').mkdir(parents=True)
        # A ps that lists nothing, so the hook finds no stray browser to quit, and an
        # open that starts the stand-in browser.
        bin_dir = self.home / 'bin'
        bin_dir.mkdir()
        for name, command in ('ps', ''), ('open', f'touch "{self.running}"'):
            (bin_dir / name).write_text(f'#!/bin/sh\n{command}\n')
            (bin_dir / name).chmod(0o755)
        server = HTTPServer(('127.0.0.1', 0), Browser)
        server.running = self.running
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.env = {**os.environ, 'HOME': str(self.home), 'PATH': f'{bin_dir}:{os.environ["PATH"]}',
                    'PLAYWRIGHT_BROWSERS_PATH': str(self.home / 'browsers'),
                    'PW_BROWSER_PORT': str(server.server_port), 'PW_BROWSER_IDLE_SECONDS': str(IDLE)}

    def hook(self, tool, session='one', **tool_input):
        """Return why the hook refuses the action, or None when it allows it."""
        call = {'session_id': session, 'tool_name': f'mcp__playwright-chromium-browser__{tool}', 'tool_input': tool_input}
        run = subprocess.run(['bash', str(SCRIPT), 'hook'], input=json.dumps(call), env=self.env,
                             capture_output=True, text=True, check=True)
        return json.loads(run.stdout)['hookSpecificOutput']['permissionDecisionReason'] if run.stdout else None

    def stay_quiet(self, seconds, session='one'):
        (self.home / '.playwright-chromium-browser/picked-tab' / session).write_text(str(int(time.time()) - seconds))

    def assert_refused(self, reason):
        self.assertIn('List the tabs', reason or 'allowed')

    def test_first_action_must_pick_a_tab(self):
        self.assert_refused(self.hook('browser_navigate', url='https://example.com'))
        self.assertIsNone(self.hook('browser_tabs', action='new', url='https://example.com'))
        self.assertIsNone(self.hook('browser_navigate', url='https://example.com/next'))

    def test_a_quiet_session_must_pick_its_tab_again(self):
        self.hook('browser_tabs', action='new')
        self.stay_quiet(IDLE)
        self.assert_refused(self.hook('browser_click', target='e1'))
        self.assertIsNone(self.hook('browser_tabs', action='list'))
        self.assert_refused(self.hook('browser_click', target='e1'))
        self.assertIsNone(self.hook('browser_tabs', action='select', index=1))
        self.assertIsNone(self.hook('browser_click', target='e1'))

    def test_it_gives_up_before_the_disconnect(self):
        self.hook('browser_tabs', action='new')
        self.stay_quiet(IDLE * 4 // 5 - 10)
        self.assertIsNone(self.hook('browser_snapshot'))
        self.stay_quiet(IDLE * 4 // 5)
        self.assert_refused(self.hook('browser_snapshot'))

    def test_every_action_restarts_the_quiet_time(self):
        self.hook('browser_tabs', action='new')
        for action in ({'tool': 'browser_snapshot'}, {'tool': 'browser_tabs', 'action': 'list'}):
            self.stay_quiet(IDLE // 2)
            self.assertIsNone(self.hook(**action))
            last = int((self.home / '.playwright-chromium-browser/picked-tab/one').read_text())
            self.assertLess(time.time() - last, 10)

    def test_sessions_do_not_share_a_picked_tab(self):
        self.hook('browser_tabs', action='new')
        self.assert_refused(self.hook('browser_snapshot', session='two'))

    def test_a_new_browser_forgets_the_picked_tabs(self):
        self.hook('browser_tabs', action='new')
        self.running.unlink()
        self.assert_refused(self.hook('browser_snapshot'))
        self.assertTrue(self.running.exists())

    def test_closing_a_tab_is_refused(self):
        self.assertIn('Closing tabs is turned off', self.hook('browser_tabs', action='close', index=0))


if __name__ == '__main__':
    unittest.main()
