"""Opens a file at a line in VS Code or IntelliJ IDEA, from a plain http link.

The Claude desktop app makes only http links clickable in its replies, so a reply links
http://127.0.0.1:8770/vscode/<abs path>:<line> or .../idea/<abs path>:<line>, and this
server runs the editor's own launcher. It opens only existing files in the allowed folders.
"""
import html
import os
import re
import subprocess
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import List, Optional, Tuple

HOME = os.path.expanduser('~')
# ~/projects, and ~/.ksp with its worktrees beside it, such as ~/.ksp-editor-links.
ALLOWED = re.compile(re.escape(HOME) + r'/(projects|\.ksp(-[^/]+)?)/')
EDITORS = {
    'vscode': ('VS Code', '/usr/local/bin/code'),
    'idea': ('IDEA', os.path.join(HOME, 'Library/Application Support/JetBrains/Toolbox/scripts/idea')),
}


def parse(url_path: str) -> Tuple[str, str, str]:
    """Splits /vscode/Users/kev/a.ts:12 into ('vscode', '/Users/kev/a.ts', '12')."""
    editor, _, rest = url_path.lstrip('/').partition('/')
    path, _, line = urllib.parse.unquote('/' + rest).rpartition(':')
    return editor, path, line


def command(editor: str, path: str, line: str) -> Optional[List[str]]:
    """The launcher command that opens the file at the line, or None if it isn't allowed."""
    path = os.path.realpath(path)
    if editor not in EDITORS or not line.isdigit() or not os.path.isfile(path):
        return None
    if not ALLOWED.match(path):
        return None
    launcher = EDITORS[editor][1]
    if editor == 'vscode':
        # -r reuses the last window, instead of a new one for a folder no window has open.
        return [launcher, '-r', '-g', f'{path}:{line}']
    return [launcher, '--line', line, path]


def opened_location(editor: str, path: str, line: str) -> str:
    """The page that a tab is sent on to after opening, such as /opened?editor=idea&file=...&line=12."""
    return '/opened?' + urllib.parse.urlencode({'editor': editor, 'file': path, 'line': line})


def opened_page(query: str) -> Optional[str]:
    """The text of the /opened page. It opens nothing, so reloading it leaves the editor alone."""
    fields = urllib.parse.parse_qs(query)
    editor, path, line = (fields.get(key, [''])[0] for key in ('editor', 'file', 'line'))
    if editor not in EDITORS or not line.isdigit():
        return None
    return f'<p>Opened {html.escape(os.path.basename(path))}:{line} in {EDITORS[editor][0]}.</p>'


class OpenInEditor(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urllib.parse.urlsplit(self.path)
        if url.path == '/opened':
            self.show(opened_page(url.query))
            return
        # Any web page can make the browser call this address, but browsers mark those requests.
        if self.headers.get('Sec-Fetch-Site') in ('cross-site', 'same-site'):
            self.send_error(403)
            return
        editor, path, line = parse(url.path)
        args = command(editor, path, line)
        if args is None:
            self.send_error(404)
            return
        subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        # 303 sends the tab on to a page that opens nothing, so a reload or a restored tab doesn't open it again.
        self.send_response(303)
        self.send_header('Location', opened_location(editor, os.path.realpath(path), line))
        self.end_headers()

    def show(self, page: Optional[str]) -> None:
        if page is None:
            self.send_error(404)
            return
        self.reply(page)

    def reply(self, page: str) -> None:
        self.send_response(200)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.end_headers()
        self.wfile.write(page.encode())

    def log_message(self, *args):
        pass


if __name__ == '__main__':
    HTTPServer(('127.0.0.1', int(sys.argv[1])), OpenInEditor).serve_forever()
