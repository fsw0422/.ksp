"""The editors' launchers, which open a file at a line in VS Code or IntelliJ IDEA, and macOS notifications that say
what happens meanwhile."""
import os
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


def open_file(editor: str, path: str, line: str, project: Optional[str] = None) -> None:
    """Opens the project in its own window, so that the editor indexes it, then the file in it at the line. With no
    project, the file opens in the window last used."""
    if editor == 'idea' and project and idea_runs():
        opening = launch(idea(project, wait=True))
        in_background(show_in_project, opening, path, line, project)
    else:
        launch(command(editor, path, line, project))


def command(editor: str, path: str, line: str, project: Optional[str] = None) -> List[str]:
    """The launcher command that opens the project and the file at the line."""
    if editor == 'vscode':
        # -r reuses the last window. With a project, it would close the one that window has open.
        return [EDITORS[editor][1], project or '-r', '-g', f'{path}:{line}']
    if project:
        return idea(project, '--line', line, path)
    return [EDITORS[editor][1], f'idea://open?file={urllib.parse.quote(path, safe="/")}&line={line}']


def show_in_project(opening: subprocess.Popen, path: str, line: str, project: str) -> None:
    """Shows the file in the project's window, once IDEA has opened the project. By its path alone, a running IDEA shows
    a file in the first window whose folder holds it, such as ~/projects for a file of ~/projects/app."""
    opening.wait()
    if idea_runs():  # or else it quit meanwhile, such as at its question whether to trust the project
        launch(idea(navigate_link(path, line, project)))


def navigate_link(path: str, line: str, project: str) -> str:
    """IDEA's link to the file in the project of that name. It counts lines from 0."""
    name, file = (urllib.parse.quote(text, safe='/') for text in (project_name(project), path))
    return f'jetbrains://idea/navigate/reference?project={name}&path={file}:{max(int(line) - 1, 0)}'


def project_name(project: str) -> str:
    """The name that IDEA gives the project: the one in its .idea/.name, or else its folder's."""
    try:
        with open(os.path.join(project, '.idea', '.name'), encoding='utf-8') as file:
            return file.read().strip()
    except OSError:
        return os.path.basename(project)


def idea(*args: str, wait: bool = False) -> List[str]:
    """The command that hands the arguments to IDEA. When it runs already, -n starts a second one, which passes them on
    and ends once they're done, and -W waits for that."""
    return [EDITORS['idea'][1], *(['-W'] if wait else []), '-nb', IDEA_APP, '--args', *args]


def idea_runs() -> bool:
    asked = subprocess.run(['/usr/bin/osascript', '-e', f'application id "{IDEA_APP}" is running'],
                           capture_output=True, text=True)
    return asked.stdout.strip() == 'true'


def launch(args: List[str]) -> subprocess.Popen:
    return subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def notify(text: str) -> None:
    """Shows the text in a macOS notification, such as while a checkout is made."""
    launch(['/usr/bin/osascript', '-e', 'on run argv', '-e',
            'display notification (item 1 of argv) with title "Editor links"', '-e', 'end run', text])


def in_background(work, *args) -> None:
    threading.Thread(target=work, args=args, daemon=True).start()
