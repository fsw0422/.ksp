"""The editors' launchers, which open a file at a line in VS Code or IntelliJ IDEA, and macOS notifications that say
what happens meanwhile."""
import subprocess
import threading
import urllib.parse
from typing import List

EDITORS = {
    'vscode': ('VS Code', '/usr/local/bin/code'),
    # macOS hands IDEA's own idea:// link to the app, however it was installed, with or without Toolbox's scripts.
    'idea': ('IDEA', '/usr/bin/open'),
}


def command(editor: str, path: str, line: str) -> List[str]:
    """The launcher command that opens the file at the line, in a window that the editor has open, also for a file in
    a checkout of a commit: no new window opens by itself."""
    launcher = EDITORS[editor][1]
    if editor == 'vscode':
        # -r reuses the last window, instead of a new one for a folder no window has open.
        return [launcher, '-r', '-g', f'{path}:{line}']
    return [launcher, f'idea://open?file={urllib.parse.quote(path, safe="/")}&line={line}']


def launch(args: List[str]) -> None:
    subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def notify(text: str) -> None:
    """Shows the text in a macOS notification, such as while a checkout is made."""
    launch(['/usr/bin/osascript', '-e', 'on run argv', '-e',
            'display notification (item 1 of argv) with title "Editor links"', '-e', 'end run', text])


def in_background(work, *args) -> None:
    threading.Thread(target=work, args=args, daemon=True).start()
