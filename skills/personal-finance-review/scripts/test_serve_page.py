"""Tests for serve_page.py; no personal records. They need only the standard library."""

import socket
import tempfile
import unittest
from pathlib import Path

from serve_page import free_port, main, page_url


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


if __name__ == "__main__":
    unittest.main()
