"""Opens a file at a line in VS Code or IntelliJ IDEA, from a plain http link.

The Claude desktop app makes only http links clickable in its replies, so a reply links
http://127.0.0.1:8770/vscode/<abs path>:<line> or .../idea/<abs path>:<line>, and this
server runs the editor's own launcher. It opens only files in the allowed folders: those that exist, or with
?at=<commit>, a read-only copy of the file as that commit of its checkout has it.
"""
import html
import os
import re
import subprocess
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import List, Optional, Tuple

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # so `python3 -I` finds the modules beside this file
from at_commit import NotAtCommit, copy_at  # noqa: E402

HOME = os.path.expanduser('~')
# ~/projects, and ~/.ksp with its worktrees beside it, such as ~/.ksp-editor-links.
ALLOWED = re.compile(re.escape(HOME) + r'/(projects|\.ksp(-[^/]+)?)/')
EDITORS = {
    'vscode': ('VS Code', '/usr/local/bin/code'),
    # macOS hands IDEA's own idea:// link to the app, however it was installed, with or without Toolbox's scripts.
    'idea': ('IDEA', '/usr/bin/open'),
}
THIS_MACHINE = ('127.0.0.1', 'localhost', '::1')


def parse(url_path: str) -> Tuple[str, str, str]:
    """Splits /vscode/Users/kev/a.ts:12 into ('vscode', '/Users/kev/a.ts', '12')."""
    editor, _, rest = url_path.lstrip('/').partition('/')
    path, _, line = urllib.parse.unquote('/' + rest).rpartition(':')
    return editor, path, line


def command(editor: str, path: str, line: str, at: str = '') -> Optional[List[str]]:
    """The launcher command that opens the file at the line, or None if it isn't allowed. With a commit, it opens a
    read-only copy of the file as that commit has it, and raises NotAtCommit when it can't make one."""
    path = os.path.realpath(path)
    if editor not in EDITORS or not line.isdigit() or not ALLOWED.match(path):
        return None
    if at:
        path = copy_at(path, at)
    elif not os.path.isfile(path):
        return None
    launcher = EDITORS[editor][1]
    if editor == 'vscode':
        # -r reuses the last window, instead of a new one for a folder no window has open.
        return [launcher, '-r', '-g', f'{path}:{line}']
    return [launcher, f'idea://open?file={urllib.parse.quote(path, safe="/")}&line={line}']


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
    """The text of the /opened page. It opens nothing, so reloading it leaves the editor alone."""
    fields = urllib.parse.parse_qs(query)
    editor, path, line, at = (fields.get(key, [''])[0] for key in ('editor', 'file', 'line', 'at'))
    if editor not in EDITORS or not line.isdigit():
        return None
    as_of = f' as of {html.escape(at)}' if at else ''
    return f'<p>Opened {html.escape(os.path.basename(path))}:{line}{as_of} in {EDITORS[editor][0]}.</p>'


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
        at = urllib.parse.parse_qs(url.query).get('at', [''])[0]
        try:
            args = command(editor, path, line, at)
        except NotAtCommit as reason:
            self.reply(f'<p>{html.escape(str(reason), quote=False)}</p>', 404)
            return
        if args is None:
            self.send_error(404)
            return
        try:
            subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        except OSError as error:  # such as a launcher that isn't installed
            self.reply(f"<p>{EDITORS[editor][0]} didn't start: {html.escape(str(error), quote=False)}</p>", 500)
            return
        self.after_opening(from_page, opened_location(editor, os.path.realpath(path), line, at))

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
