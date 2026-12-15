"""Create, sync and remove git worktrees beside the repository's main checkout.

  python3 worktree.py add <repo> <branch> [--from <parent>] [--env-from <folder>]
  python3 worktree.py add <repo> --at <commit>
  python3 worktree.py sync <repo>
  python3 worktree.py parent <worktree> <parent>
  python3 worktree.py remove <worktree> [--close-prs]
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # so `python3 -I` finds the modules beside this file

from checkouts import (GitError, add_detached, add_worktree, branch_exists, checkout_of, commit_named,  # noqa: E402
                       git, git_try, main_checkout, remote_branch, remove_worktree, sibling_folder)
from cleanup import Plan, delete_branch, plan  # noqa: E402
from editors import intellij_stops, list_folder, tidy, unlist  # noqa: E402
from env_copy import copy_env  # noqa: E402
from idea_copy import copy_idea  # noqa: E402
from lineage import makes_loop, parent_links, record_parent  # noqa: E402
from remote_copy import remote_copy, short_name, tip_of  # noqa: E402
from sync import sync  # noqa: E402

NAMED = re.compile(r'\w[\w.+/-]*')  # a commit's hash, or a tag such as v1.4.0: nothing that Git reads as an option


def add(repo, branch, start, env_from):
    main = main_checkout(repo)
    folder = sibling_folder(main, branch)
    if folder.exists():
        sys.exit(f'{folder} already exists.')
    exists = branch_exists(repo, branch)
    if start and exists:
        sys.exit(f'Branch {branch} already exists, so --from does not apply.')
    if not start and not exists and not remote_branch(repo, branch):
        sys.exit(f'New branch {branch} needs --from <parent>, the branch it builds on.')
    tidied = create(main, folder, lambda: f'Created {folder} on {add_worktree(repo, branch, start, folder)}')
    if start:
        print(record_start(repo, branch, start))
    source = env_from or (start and checkout_of(repo, start)) or repo
    print(f'.env: {copy_env(source, folder)}')
    print(f'.idea: {copy_idea(source, folder)}')
    return show(main, folder) and tidied


def add_at(repo, commit):
    """A worktree of one commit, which a hash or a tag names, with no branch, to read and index the code as it was
    then."""
    main = main_checkout(repo)
    if not NAMED.fullmatch(commit):
        sys.exit(f'{commit} is no commit: give its hash or a tag, such as 6c671b9 or v1.4.0.')
    full = commit_named(repo, commit)
    if not full:
        sys.exit(f'{main.name} has no commit or tag {commit}, even after a fetch from origin.')
    folder = sibling_folder(main, f'at-{full[:12]}')
    if folder.exists():
        sys.exit(f'{folder} already exists.')
    tidied = create(main, folder, lambda: f'Created {folder} at {add_detached(repo, folder, full, commit)}')
    print('.env: left out, since a checkout of a commit is for reading its code')
    print(f'.idea: {copy_idea(repo, folder)}')
    return show(main, folder) and tidied


def create(main, folder, make):
    """Hide the folder in the workspace's root, then make the worktree and print how. Return whether the hiding
    worked."""
    tidied = tidy(main, ahead=folder)  # hidden before it exists, so it never shows in a root
    try:
        print(make())
    except GitError:
        tidy(main)  # takes the hiding back
        raise
    return tidied


def show(main, folder):
    """List the new worktree in the editors' workspaces. Return whether that worked."""
    listed = list_folder(main, folder)
    return tidy(main) and listed


def record_start(repo, branch, start):
    """Record start as the new branch's parent when it's a local branch. Return what happened."""
    if not branch_exists(repo, start):
        return f'Parent: none recorded, because {start} is not a local branch, so sync leaves {branch} alone'
    record_parent(repo, branch, start)
    line = f'Parent: {start}, so sync keeps {branch} on its head'
    copy = remote_copy(repo, start)
    behind = int(git(repo, 'rev-list', '--count', f'{start}..{copy.ref}')) if copy and tip_of(repo, copy) else 0
    if behind:
        line += (f'\nNote: {start} is {behind} commit{"s" if behind > 1 else ""} behind {short_name(copy)}, '
                 'as of the last fetch. Pull it, then run sync.')
    return line


def parent(worktree, parent_branch):
    if not worktree.is_dir():
        sys.exit(f'{worktree} does not exist.')
    folder = worktree.resolve()
    branch = git(folder, 'branch', '--show-current')
    if not branch:
        sys.exit(f'{folder} has no branch checked out.')
    if not branch_exists(folder, parent_branch):
        sys.exit(f'{parent_branch} is not a local branch.')
    if makes_loop(parent_links(folder), branch, parent_branch):
        sys.exit(f'{parent_branch} already follows {branch}, so it can\'t be its parent.')
    base = record_parent(folder, branch, parent_branch)
    print(f'Parent of {branch}: {parent_branch}. Its own commits start after {base[:7]}.')
    return True


def remove(worktree, close_prs):
    if not worktree.is_dir():
        sys.exit(f'{worktree} does not exist. If it was removed by hand, run `git worktree prune` '
                 'in the main checkout and remove its workspace entries yourself.')
    folder = worktree.resolve()
    main = main_checkout(folder)
    if folder == main:
        sys.exit(f'{folder} is the main checkout, not a worktree.')
    branch = git(folder, 'branch', '--show-current')
    decision = plan(main, branch, close_prs) if branch else Plan(None, [], [])
    stop = intellij_stops(main, folder) + decision.stop
    if stop:
        print('\n'.join(decision.notes + stop))
        return False
    ok, unlisted = unlist(main, folder)
    try:
        remove_worktree(main, folder)
    except GitError:
        for name, add_back in unlisted:
            print(f'{name}: {add_back()} back, because the worktree stays')
        raise
    print(f'Removed {folder}.')
    ok = tidy(main) and ok  # only now, so the folder never shows in a root while it exists
    for line in decision.notes + (delete_branch(main, branch, decision.place) if decision.place else []):
        print(line)
    return ok


def cli():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest='command', required=True)
    add_parser = commands.add_parser('add', help='create a worktree beside the main checkout')
    add_parser.add_argument('repo', type=Path, help='any checkout of the repository')
    add_parser.add_argument('branch', nargs='?')
    add_parser.add_argument('--at', metavar='COMMIT',
                            help='check out this commit, by its hash or a tag, with no branch, in '
                                 '<repo folder>-at-<commit>, to read its code. Fetched from origin when missing')
    add_parser.add_argument('--from', dest='start', help='the branch a new branch builds on, recorded as its parent')
    add_parser.add_argument('--env-from', type=Path, help="checkout to copy .env and IntelliJ's untracked files from")
    sync_parser = commands.add_parser('sync', help="move every child branch onto its parent's head")
    sync_parser.add_argument('repo', type=Path, help='any checkout of the repository')
    parent_parser = commands.add_parser('parent', help="record the branch a worktree's branch builds on")
    parent_parser.add_argument('worktree', type=Path)
    parent_parser.add_argument('parent', help='a local branch')
    remove_parser = commands.add_parser('remove', help='remove a worktree, and its branch once that is merged')
    remove_parser.add_argument('worktree', type=Path)
    remove_parser.add_argument('--close-prs', action='store_true',
                               help="delete the branch's copy on the remote even if open pull requests use it, "
                                    "or they can't be checked")
    args = parser.parse_args()
    try:
        if args.command == 'add' and bool(args.branch) == bool(args.at):
            parser.error('add takes a branch or --at <commit>, not both')
        elif args.command == 'add' and args.at and (args.start or args.env_from):
            parser.error('--at takes no --from or --env-from')
        elif args.command == 'add' and args.at:
            ok = add_at(args.repo.resolve(), args.at)
        elif args.command == 'add':
            env_from = args.env_from.resolve() if args.env_from else None
            ok = add(args.repo.resolve(), args.branch, args.start, env_from)
        elif args.command == 'sync':
            ok = sync(args.repo.resolve())
            ok = tidy(main_checkout(args.repo.resolve())) and ok  # catches checkouts made elsewhere
        elif args.command == 'parent':
            ok = parent(args.worktree, args.parent)
        else:
            ok = remove(args.worktree, args.close_prs)
    except GitError as error:
        sys.exit(f'git: {error}')
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    cli()
