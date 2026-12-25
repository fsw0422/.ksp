"""The project that a file belongs to, so that the editor opens it with the file and indexes the code around it.

A repository in a workspace, such as ~/projects, opens as that workspace, so every link lands in one window. Any other
repository opens by itself.
"""
import os
import sys
from pathlib import Path
from typing import Optional

from at_commit import checkout_of

# The git-worktrees skill keeps both editors' workspaces, so its scripts know how to read them.
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir, 'skills', 'git-worktrees',
                             'scripts'))
from intellij_workspace import intellij_workspaces  # noqa: E402
from workspace import WorkspaceError, listed_folders  # noqa: E402


def project_of(editor: str, file: str) -> Optional[str]:
    """What the editor opens as the file's project: the workspace that holds its checkout, or else the checkout. None
    for a file in neither."""
    checkout = checkout_of(file)
    start = Path(checkout or file)
    workspace = vscode_workspace(start) if editor == 'vscode' else intellij_workspace(start)
    return str(workspace) if workspace else checkout


def vscode_workspace(start: Path) -> Optional[Path]:
    """The nearest .code-workspace file above the path that lists it, or a folder that holds it."""
    for folder in start.parents:
        for file in sorted(folder.glob('*.code-workspace')):
            if any(listed == start or listed in start.parents for listed in folders_of(file)):
                return file
    return None


def folders_of(file: Path) -> list:
    try:
        return listed_folders(file)
    except (WorkspaceError, OSError):  # such as one with comments, which the skill's scripts don't read
        return []


def intellij_workspace(start: Path) -> Optional[Path]:
    """The nearest folder above the path that is an IntelliJ multi-project workspace."""
    for inside in (start, *start.parents):
        if intellij_workspaces(inside):
            return inside.parent
    return None
