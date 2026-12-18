"""Serve a folder of drawn pages on this computer only, so a page runs with its scripts on.

A page opened as a local file, or sent as a file, may show with its scripts off: its tabs and
period selector then do nothing. Run this in the background and open the URL it prints.

    python3 scripts/serve_page.py charts                 # http://127.0.0.1:8781/comparison.html
    python3 scripts/serve_page.py charts --page taxes-and-insurance.html
"""

import argparse
import functools
import http.server
import socket
import sys
from pathlib import Path

FIRST_PORT = 8781
PORTS_TO_TRY = 20


def free_port(first=FIRST_PORT, tries=PORTS_TO_TRY):
    """The first port from `first` on that nothing listens on, on 127.0.0.1."""
    for port in range(first, first + tries):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
            if probe.connect_ex(("127.0.0.1", port)) != 0:
                return port
    raise SystemExit(f"No free port from {first} to {first + tries - 1}.")


class FreshHandler(http.server.SimpleHTTPRequestHandler):
    """Serves files with a header that tells the browser not to keep a copy.

    Without it a browser may show the page drawn before, even after a reload.
    """

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def page_url(port, page):
    return f"http://127.0.0.1:{port}/{page}"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folder", type=Path, help="the folder draw_charts.py wrote, holding only its files")
    parser.add_argument("--page", default="comparison.html", help="the page to open (default: comparison.html)")
    parser.add_argument("--port", type=int, help=f"port to use (default: the first free one from {FIRST_PORT})")
    args = parser.parse_args(argv)
    folder = args.folder.resolve()
    if not (folder / args.page).is_file():
        raise SystemExit(f"{folder / args.page} does not exist; draw the page first.")
    port = args.port or free_port()
    handler = functools.partial(FreshHandler, directory=str(folder))
    with http.server.ThreadingHTTPServer(("127.0.0.1", port), handler) as server:
        print(f"Open {page_url(port, args.page)}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
