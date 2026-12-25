"""The editors' launchers, which open a file at a line in VS Code or IntelliJ IDEA, and macOS notifications that say
what happens meanwhile."""
import subprocess
import threading
import urllib.parse
from typing import List, Optional

EDITORS = {
    'vscode': ('VS Code', '/usr/local/bin/code'),
    # macOS hands IDEA a project and a file, or its own idea:// link, however it was installed, with or without
    # Toolbox's scripts.
    'idea': ('IDEA', '/usr/bin/open'),
}
IDEA_APP = 'com.jetbrains.intellij'  # IntelliJ IDEA's bundle ID, by which macOS finds the app


def command(editor: str, path: str, line: str, project: Optional[str] = None) -> List[str]:
    """The launcher command that opens the project, then the file in it at the line, so that the editor indexes the
    code around the file. A project that a window has open stays in that window. With no project, the file opens in the
    window last used."""
    launcher = EDITORS[editor][1]
    if editor == 'vscode' and project:
        # Without -r, which would close the project that the last window has open.
        return [launcher, project, '-g', f'{path}:{line}']
    if editor == 'vscode':
        # -r reuses the last window, instead of a new one for a folder no window has open.
        return [launcher, '-r', '-g', f'{path}:{line}']
    if project:
        # -n hands these to the IDEA that runs, since `open` passes a running app no arguments.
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
