"""Tests for serve_page.py; no personal records. They need only the standard library."""

import functools
import http.server
import socket
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path

from serve_page import FreshHandler, free_port, main, page_url


class QuietHandler(FreshHandler):
    def log_message(self, *args):
        pass


class ServePageTests(unittest.TestCase):
    def test_a_busy_port_is_skipped(self):
        with socket.socket() as busy:
            busy.bind(("127.0.0.1", 0))
            busy.listen()
            taken = busy.getsockname()[1]
            self.assertNotEqual(free_port(taken, 5), taken)

    def test_the_url_names_this_computer_and_the_page(self):
        self.assertEqual(page_url(8781, "comparison.html"), "http://127.0.0.1:8781/comparison.html")

    def test_a_missing_page_stops_before_serving(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(SystemExit) as stop:
                main([folder])
            self.assertIn("draw the page first", str(stop.exception))
            self.assertFalse(any(Path(folder).iterdir()))

    def test_the_browser_is_told_not_to_keep_a_copy(self):
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, "comparison.html").write_text("<p>page</p>")
            handler = functools.partial(QuietHandler, directory=folder)
            with http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
                threading.Thread(target=server.serve_forever, daemon=True).start()
                try:
                    with urllib.request.urlopen(page_url(server.server_address[1], "comparison.html")) as answer:
                        self.assertEqual(answer.headers["Cache-Control"], "no-store")
                        self.assertEqual(answer.read(), b"<p>page</p>")
                finally:
                    server.shutdown()


if __name__ == "__main__":
    unittest.main()
