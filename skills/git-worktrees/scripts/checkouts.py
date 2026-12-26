"""Git commands that find a repository's checkouts, add or remove worktrees, and keep local files out of Git."""
import subprocess
from pathlib import Path


class GitError(Exception):
    """A git command failed. The message is git's own error text."""


def git(cwd, *args):
    """Run git in cwd and return its output, or raise GitError."""
    result = subprocess.run(['git', '-C', str(cwd), *args], capture_output=True, text=True)
    if result.returncode != 0:
        raise GitError(result.stderr.strip() or f'git {args[0]} failed')
    return result.stdout.strip()


def git_succeeds(cwd, *args):
    return subprocess.run(['git', '-C', str(cwd), *args], capture_output=True).returncode == 0


def git_try(cwd, *args):
    """Run git in cwd and return its output, or None if it fails."""
    try:
        return git(cwd, *args)
    except GitError:
        return None


def checkouts(repo):
    """List (path, branch) for every checkout of the repository, the main checkout first."""
    found = []
    for line in git(repo, 'worktree', 'list', '--porcelain').splitlines():
        if line.startswith('worktree '):
            found.append([Path(line[len('worktree '):]).resolve(), None])
        elif line.startswith('branch refs/heads/'):
            found[-1][1] = line[len('branch refs/heads/'):]
    return [tuple(entry) for entry in found]


def main_checkout(repo):
    return checkouts(repo)[0][0]


def checkout_of(repo, branch):
    """Return the checkout that has the branch checked out, or None."""
    return next((path for path, name in checkouts(repo) if name == branch), None)


def branch_exists(repo, branch):
    return git_succeeds(repo, 'show-ref', '--verify', '--quiet', f'refs/heads/{branch}')


def sibling_folder(main, branch):
    """Return <repo folder>-<branch> beside the main checkout, with / in the branch as -."""
    return main.parent / f'{main.name}-{branch.replace("/", "-")}'


def forget_missing(repo, folder):
    """Clear Git's record of a worktree whose folder is gone, such as one deleted by hand. Git refuses to make a
    worktree in a folder that it still has on record. Return whether there was such a record."""
    if folder.exists() or folder not in [path for path, _ in checkouts(repo)]:
        return False
    git(repo, 'worktree', 'remove', str(folder))
    return True


def add_worktree(repo, branch, start, folder):
    """Check out the branch in folder, creating the branch when needed. Return how."""
    if branch_exists(repo, branch):
        git(repo, 'worktree', 'add', str(folder), branch)
        return f'existing branch {branch}'
    remote = None if start else remote_branch(repo, branch)
    if remote:
        git(repo, 'worktree', 'add', '--track', '-b', branch, str(folder), remote)
        return f'new branch {branch}, tracking {remote}'
    git(repo, 'worktree', 'add', '-b', branch, str(folder), start)
    return f'new branch {branch} from {start} at {git(repo, "rev-parse", "--short", branch)}'


def commit_named(repo, named):
    """The commit that a hash or a tag names, or None. When the repository lacks it, such as a release that was
    deployed since the last fetch, fetch it from origin first: as a tag, as a commit, and at last with all the rest."""
    for fetch in (None, ('tag', named), (named,), ()):
        if fetch is not None:
            git_succeeds(repo, 'fetch', '-q', 'origin', *fetch)
        full = git_try(repo, 'rev-parse', '--verify', '--quiet', f'{named}^{{commit}}')
        if full:
            return full
    return None


def add_detached(repo, folder, commit, named):
    """Check out the commit in folder, with no branch. Return how, with the tag that named it."""
    git(repo, 'worktree', 'add', '--detach', str(folder), commit)
    tag = '' if commit.startswith(named) else f', which {named} names'
    return f'commit {commit[:12]}{tag}, with no branch'


def remove_worktree(main, folder):
    """Remove the worktree. Git refuses one with changes, untracked files, or a lock."""
    git(main, 'worktree', 'remove', str(folder))


def keep_out_of_git(worktree, path):
    """Add a local Git exclusion for the path, such as .env, unless Git already ignores it."""
    if git_succeeds(worktree, 'check-ignore', '-q', path):
        return
    exclude = Path(worktree, git(worktree, 'rev-parse', '--git-path', 'info/exclude'))
    exclude.parent.mkdir(parents=True, exist_ok=True)
    text = exclude.read_text() if exclude.exists() else ''
    separator = '' if not text or text.endswith('\n') else '\n'
    exclude.write_text(f'{text}{separator}/{path}\n')


def remote_branch(repo, branch):
    """Return the one remote branch with this name, such as origin/fix-login, or None."""
    names = git(repo, 'for-each-ref', '--format=%(refname:short)', f'refs/remotes/*/{branch}').splitlines()
    return names[0] if len(names) == 1 else None
