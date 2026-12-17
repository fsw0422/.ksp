"""Tests of map_server.py, which serves the folder of all maps with a server that outlives the script, and the
session, that started it, and that tells the browser to ask again before it shows a copy that it saved."""
import os
import re
import signal
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / 'scripts' / 'map_server.py'
DIRECT = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def free_port():
    with socket.socket() as found:
        found.bind(('127.0.0.1', 0))
        return found.getsockname()[1]


class MapServerTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / 'flow-map'
        (self.root / '001-initial' / 'web').mkdir(parents=True)
        (self.root / '001-initial' / 'web' / 'index.html').write_text('the map', encoding='utf-8')
        self.port = free_port()

    def serve(self, folder=None):
        done = subprocess.run([sys.executable, '-I', str(SCRIPT), str(folder or self.root), '--port', str(self.port)],
                              capture_output=True, text=True, timeout=30)
        started = re.search(r'as process (\d+)\.', done.stdout)
        if started:
            self.addCleanup(self.stop, int(started.group(1)))
        return done, started and int(started.group(1))

    @staticmethod
    def stop(server):
        try:
            os.kill(server, signal.SIGTERM)
        except ProcessLookupError:
            pass

    def read(self, place):
        with DIRECT.open(f'http://127.0.0.1:{self.port}/{place}', timeout=5) as answer:
            return answer.read().decode()

    def headers(self, place, **sent):
        """The status and the headers of an answer, also of one that says "not modified"."""
        asked = urllib.request.Request(f'http://127.0.0.1:{self.port}/{place}', headers=sent)
        try:
            with DIRECT.open(asked, timeout=5) as answer:
                return answer.status, answer.headers
        except urllib.error.HTTPError as answer:
            return answer.code, answer.headers

    def started_another_way(self):
        """A plain http.server on the port, as a session started one before this script."""
        plain = subprocess.Popen([sys.executable, '-I', '-m', 'http.server', str(self.port), '--bind', '127.0.0.1',
                                  '--directory', str(self.root)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(plain.wait)
        self.addCleanup(plain.kill)
        until = time.monotonic() + 10
        while time.monotonic() < until:
            with socket.socket() as probe:
                if probe.connect_ex(('127.0.0.1', self.port)) == 0:
                    return
            time.sleep(0.05)
        self.fail('the plain server did not start')

    def test_it_serves_the_folder_and_names_each_map_s_address(self):
        done, server = self.serve()

        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn(f'Serving {self.root} at http://127.0.0.1:{self.port}/, as process {server}.', done.stdout)
        self.assertIn(f'  http://127.0.0.1:{self.port}/001-initial/web/\n', done.stdout)
        self.assertEqual(self.read('001-initial/web/'), 'the map')

    def test_the_server_outlives_the_script_in_a_session_of_its_own(self):
        _, server = self.serve()

        self.assertEqual(os.getpgid(server), server)  # it leads its own group, so nothing of the script's holds it
        self.assertNotEqual(os.getpgid(server), os.getpgid(0))
        self.assertEqual(self.read('001-initial/web/'), 'the map')

    def test_it_tells_the_browser_to_ask_again_before_it_shows_a_saved_copy(self):
        self.serve()

        status, headers = self.headers('001-initial/web/')

        self.assertEqual((status, headers['Cache-Control']), (200, 'no-cache'))

    def test_a_file_that_is_the_same_is_not_sent_again(self):
        self.serve()
        _, first = self.headers('001-initial/web/index.html')

        status, headers = self.headers('001-initial/web/index.html', **{'If-Modified-Since': first['Last-Modified']})

        self.assertEqual((status, headers['Cache-Control']), (304, 'no-cache'))

    def test_a_server_that_was_started_another_way_is_reused_and_the_report_says_what_it_lacks(self):
        self.started_another_way()

        done, server = self.serve()

        self.assertEqual((done.returncode, server), (0, None))
        self.assertIn(f"Already serving {self.root} at http://127.0.0.1:{self.port}/, by a server that this script "
                      "didn't start.", done.stdout)
        self.assertIn(f'Find it with: lsof -nP -iTCP:{self.port} -sTCP:LISTEN', done.stdout)

    def test_a_second_start_reuses_the_server(self):
        self.serve()

        done, server = self.serve()

        self.assertIsNone(server)
        self.assertIn(f'Already serving {self.root} at http://127.0.0.1:{self.port}/\n', done.stdout)

    def test_a_port_that_shows_another_folder_is_refused(self):
        self.serve()

        done, server = self.serve(self.root / '001-initial')

        self.assertEqual((done.returncode, server), (1, None))
        self.assertIn(f"Port {self.port} is taken by something that doesn't serve {self.root / '001-initial'}.",
                      done.stderr)

    def test_it_leaves_no_file_behind_in_the_folder(self):
        self.serve()
        self.serve()

        self.assertEqual(sorted(path.name for path in self.root.iterdir()), ['001-initial'])

    def test_a_folder_that_does_not_exist_is_refused(self):
        done, server = self.serve(self.root / 'nowhere')

        self.assertEqual((done.returncode, server), (2, None))
        self.assertIn('is no folder', done.stderr)


if __name__ == '__main__':
    unittest.main()
