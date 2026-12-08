"""What Git says about a checkout that a page was read from: its commit, and the files that changed since another."""
import subprocess


def git(checkout, *command):
    done = subprocess.run(['git', '-C', str(checkout), *command], capture_output=True, text=True)
    if done.returncode != 0:
        raise SystemExit(f'{checkout} is no Git checkout with a commit: {done.stderr.strip()}')
    return done.stdout.strip()


def same_code(checkout, named, head):
    """The page names the head, or a commit with the same files, such as the change's commit that a squash merged."""
    if len(named) < 7:
        return False
    if head.startswith(named):
        return True
    found = subprocess.run(['git', '-C', str(checkout), 'rev-parse', '--verify', '--quiet', f'{named}^{{tree}}'],
                           capture_output=True, text=True, check=False)
    return found.stdout.strip() == git(checkout, 'rev-parse', 'HEAD^{tree}')


def changed_since(checkout, named):
    """The files that differ between the named commit and the checkout as it is now, committed or not, or None when
    Git doesn't have the commit.

    A file that was renamed is listed under its old path too, which is the path that a page names.
    """
    found = subprocess.run(['git', '-C', str(checkout), 'diff', '--name-only', '--no-renames', named],
                           capture_output=True, text=True, check=False)
    return set(found.stdout.splitlines()) if found.returncode == 0 else None
