"""The commits that a map was drawn on, for the comparison's log: for each repository, its commit, subject, author
and date, as a Git log shows them.

A run with --code records the checkouts it walked. A map drawn without one keeps what it recorded, or else takes
the checkouts that its pages were read from. A landing's snapshot records the checkouts that it landed on.
"""
import subprocess
from pathlib import Path

import page_code

FORMAT = '%h%x00%s%x00%an%x00%ad'


def log_of(checkouts):
    """Each checkout's last commit, by its repository's name. A folder that Git can't read is left out."""
    found = {}
    for checkout in checkouts:
        shown = git(checkout, 'log', '-1', f'--format={FORMAT}', '--date=format:%Y-%m-%d %H:%M')
        if shown and shown.count('\0') == 3:
            commit, subject, author, at = shown.split('\0')
            found[repository_of(checkout)] = {'commit': commit, 'subject': subject, 'author': author, 'at': at}
    return found


def record(folder, saved, walked):
    """Keep the commits of the checkouts that a run walked, or, when the map has none yet, of its pages' checkouts."""
    if walked:
        saved['log'] = log_of(walked)
    elif 'log' not in saved:
        checkouts = [where for entry in page_code.kept_by(folder).values() if (where := page_code.present(entry))]
        if checkouts:
            saved['log'] = log_of(checkouts)


def repository_of(checkout):
    """The repository's name: its main checkout's folder, so a worktree such as client-fix-login says "client"."""
    common = git(checkout, 'rev-parse', '--path-format=absolute', '--git-common-dir')
    return Path(common).parent.name if common else Path(checkout).name


def git(checkout, *command):
    done = subprocess.run(['git', '-C', str(checkout), *command], capture_output=True, text=True)
    return done.stdout.strip() if done.returncode == 0 else None
