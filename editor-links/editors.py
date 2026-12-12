"""The editors' launchers, which open a file at a line in VS Code or IntelliJ IDEA, and macOS notifications that say
what happens meanwhile."""
import subprocess
import threading
import urllib.parse
from typing import List, Optional

EDITORS = {
    'vscode': ('VS Code', '/usr/local/bin/code'),
    # macOS hands IDEA's own idea:// link, or a project with its file, to the app, however it was installed, with or
    # without Toolbox's scripts.
    'idea': ('IDEA', '/usr/bin/open'),
}
IDEA_APP = 'com.jetbrains.intellij'  # IntelliJ IDEA's bundle ID, by which macOS finds the app


def command(editor: str, path: str, line: str, project: Optional[str] = None) -> List[str]:
    """The launcher command that opens the file at the line. With a project, such as a checkout of a commit, it opens
    the file in that project's own window, so that the editor indexes the project."""
    launcher = EDITORS[editor][1]
    if editor == 'vscode' and project:
        return [launcher, project, '-g', f'{path}:{line}']
    if editor == 'vscode':
        # -r reuses the last window, instead of a new one for a folder no window has open.
        return [launcher, '-r', '-g', f'{path}:{line}']
    if project:
        return [launcher, '-nb', IDEA_APP, '--args', project, '--line', line, path]
    return [launcher, f'idea://open?file={urllib.parse.quote(path, safe="/")}&line={line}']


def launch(args: List[str]) -> None:
    subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def notify(text: str) -> None:
    """Shows the text in a macOS notification, such as while a checkout is made."""
    launch(['/usr/bin/osascript', '-e', 'on run argv', '-e',
            'display notification (item 1 of argv) with title "Editor links"', '-e', 'end run', text])


def in_background(work, *args) -> None:
    threading.Thread(target=work, args=args, daemon=True).start()
