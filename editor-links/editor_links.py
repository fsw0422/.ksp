"""Opens a file at a line in VS Code or IntelliJ IDEA, from a plain http link.

The Claude desktop app makes only http links clickable in its replies, so a reply links
http://127.0.0.1:8770/vscode/<abs path>:<line> or .../idea/<abs path>:<line>, and this
server runs the editor's own launcher. It opens only files in the allowed folders: those that exist, or with
?at=<commit>, the file in a checkout of that commit, which it makes at the first click. With &from=<commit> too, the
commit that the line was read at, the line moves to where it is at the first one. The file opens in its project: the
Git checkout that holds it, in a window of its own, so the editor indexes the code around it.
"""
import html
import os
import re
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import NamedTuple, Optional, Tuple

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # so `python3 -I` finds the modules beside this file
import editors  # noqa: E402
from at_commit import Checkout, NotAtCommit, checkout_of, make  # noqa: E402
from at_line import place  # noqa: E402
from editors import EDITORS, open_file  # noqa: E402

HOME = os.path.expanduser('~')
# ~/projects, and ~/.ksp with its worktrees beside it, such as ~/.ksp-editor-links.
ALLOWED = re.compile(re.escape(HOME) + r'/(projects|\.ksp(-[^/]+)?)/')
THIS_MACHINE = ('127.0.0.1', 'localhost', '::1')
CLOSE_TAB = '<script>window.close()</script>'


def parse(url_path: str) -> Tuple[str, str, str]:
    """Splits /vscode/Users/kev/a.ts:12 into ('vscode', '/Users/kev/a.ts', '12')."""
    editor, _, rest = url_path.lstrip('/').partition('/')
    path, _, line = urllib.parse.unquote('/' + rest).rpartition(':')
    return editor, path, line


class Target(NamedTuple):
    file: str                     # the file that the link opens
    checkout: Optional[Checkout]  # the checkout of the commit that holds it, or None for the file as it is now
    line: str                     # the line to open
    note: str = ''                # what to tell the user about the line, such as that its text changed


def target(editor: str, path: str, line: str, at: str = '', origin: str = '') -> Optional[Target]:
    """The file and line that the link opens, or None if it isn't allowed. With a commit, the file opens in its
    checkout of that commit, and NotAtCommit says why it can't. With `origin` too, the commit that the line was read
    at, the line moves to where it is at the commit."""
    path = os.path.realpath(path)
    if editor not in EDITORS or not line.isdigit() or not ALLOWED.match(path):
        return None
    if at:
        checkout, line, note = place(path, at, line, origin)
        return Target(checkout.file, checkout, line, note)
    return Target(path, None, line) if os.path.isfile(path) else None


def open_after_making(editor: str, line: str, checkout: Checkout) -> None:
    """Makes the checkout of the commit, which can take a minute, then opens the file in it."""
    editors.notify(f'Making {os.path.basename(checkout.folder)}, a checkout of commit {checkout.commit[:12]}. '
                   f'{EDITORS[editor][0]} opens {os.path.basename(checkout.file)} from it when it is ready.')
    try:
        make(checkout)
        open_file(editor, checkout.file, line, checkout.folder)
    except (NotAtCommit, OSError) as error:
        editors.notify(f"Couldn't open {os.path.basename(checkout.file)}: {error}")


def clicked_on_this_machine(headers) -> bool:
    """Whether a person clicked the link on a page that this machine serves, such as a flow map at
    http://localhost:8765. A page can't click by itself, and a website can't name this machine as the page."""
    clicked = headers.get('Sec-Fetch-Mode') == 'navigate' and headers.get('Sec-Fetch-User') == '?1'
    return clicked and urllib.parse.urlsplit(headers.get('Referer') or '').hostname in THIS_MACHINE


def opened_location(editor: str, path: str, line: str, at: str = '') -> str:
    """The page that a tab is sent on to after opening, such as /opened?editor=idea&file=...&line=12."""
    fields = {'editor': editor, 'file': path, 'line': line, **({'at': at} if at else {})}
    return '/opened?' + urllib.parse.urlencode(fields)


def opened_page(query: str) -> Optional[str]:
    """The text of the /opened page. It opens nothing, so reloading it leaves the editor alone. Its tab closes itself,
    where the browser lets it, such as the one that a click in a terminal opened."""
    fields = urllib.parse.parse_qs(query)
    editor, path, line, at = (fields.get(key, [''])[0] for key in ('editor', 'file', 'line', 'at'))
    if editor not in EDITORS or not line.isdigit():
        return None
    as_of = f' as of {html.escape(at)}' if at else ''
    return f'<p>Opened {html.escape(os.path.basename(path))}:{line}{as_of} in {EDITORS[editor][0]}.</p>{CLOSE_TAB}'


class OpenInEditor(BaseHTTPRequestHandler):
    timeout = 30  # seconds before a connection that sends nothing is closed

    def do_GET(self):
        url = urllib.parse.urlsplit(self.path)
        if url.path == '/opened':
            self.show(opened_page(url.query))
            return
        # Any web page can make the browser call this address, but browsers mark those requests.
        from_page = self.headers.get('Sec-Fetch-Site') in ('cross-site', 'same-site')
        if from_page and not clicked_on_this_machine(self.headers):
            self.send_error(403)
            return
        editor, path, line = parse(url.path)
        asked = urllib.parse.parse_qs(url.query)
        at, origin = (asked.get(key, [''])[0] for key in ('at', 'from'))
        try:
            found = target(editor, path, line, at, origin)
        except NotAtCommit as reason:
            self.reply(f'<p>{html.escape(str(reason), quote=False)}</p>', 404)
            return
        if found is None:
            self.send_error(404)
            return
        file, checkout, line, note = found
        if note:
            editors.notify(note)
        if checkout and not os.path.isdir(checkout.folder):
            editors.in_background(open_after_making, editor, line, checkout)
        else:
            try:
                open_file(editor, file, line, checkout_of(file))
            except OSError as error:  # such as a launcher that isn't installed
                self.reply(f"<p>{EDITORS[editor][0]} didn't start: {html.escape(str(error), quote=False)}</p>", 500)
                return
        # A file that the commit lacks opened as the commit that the line was read at has it.
        opened_at = origin if checkout and not checkout.commit.startswith(at) else at
        self.after_opening(from_page, opened_location(editor, os.path.realpath(path), line, opened_at))

    def after_opening(self, from_page: bool, location: str) -> None:
        if from_page:
            # 204 leaves the page that holds the link, such as the flow map, where it is.
            self.send_response(204)
        else:
            # 303 sends the tab on to a page that opens nothing, so a reload or a restored tab doesn't open it again.
            self.send_response(303)
            self.send_header('Location', location)
        self.end_headers()

    def show(self, page: Optional[str]) -> None:
        if page is None:
            self.send_error(404)
            return
        self.reply(page)

    def reply(self, page: str, status: int = 200) -> None:
        self.send_response(status)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.end_headers()
        self.wfile.write(page.encode())

    def log_message(self, *args):
        pass


def server(port: int) -> ThreadingHTTPServer:
    """Serves each connection in its own thread. A browser opens connections ahead of a click and can leave them idle,
    which would hold up every other request on a server that serves one at a time."""
    return ThreadingHTTPServer(('127.0.0.1', port), OpenInEditor)


if __name__ == '__main__':
    server(int(sys.argv[1])).serve_forever()
