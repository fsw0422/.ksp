"""Tests for `worktree.py add` and `worktree.py remove`, on throwaway repositories.

Run: python3 -m unittest discover -s <this skill's folder>/tests
"""
import json
import shutil
import tempfile
import time
import unittest
from pathlib import Path

from helpers import commit, git, git_maybe, run_script, start_script


class WorktreeScriptTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.root)
        self.repo = self.root / 'app'
        self.repo.mkdir()
        git(self.repo, 'init', '-q', '-b', 'main')
        commit(self.repo, 'README.md', 'app\n', 'Start')
        env = self.repo / '.env'
        env.write_text('TOKEN=secret\n')
        env.chmod(0o600)
        self.workspace = self.root / 'demo.code-workspace'
        self.write_workspace(['app', 'zeta'])

    def write_workspace(self, paths):
        data = {'folders': [{'path': path} for path in paths], 'settings': {'editor.tabSize': 2}}
        self.workspace.write_text(json.dumps(data, indent='\t') + '\n')

    def workspace_paths(self):
        return [entry['path'] for entry in json.loads(self.workspace.read_text())['folders']]

    def test_add_puts_the_worktree_beside_the_main_checkout(self):
        result = run_script('add', self.repo, 'fix/login', '--from', 'main')
        self.assertEqual(result.returncode, 0, result.stderr)
        folder = self.root / 'app-fix-login'
        self.assertEqual(git(folder, 'branch', '--show-current'), 'fix/login')
        self.assertEqual((folder / '.env').stat().st_mode & 0o777, 0o600)
        self.assertNotIn('TOKEN', result.stdout)
        git(folder, 'check-ignore', '-q', '.env')  # fails if Git could commit the .env
        self.assertEqual(self.workspace_paths(), ['app', 'app-fix-login', 'zeta'])
        self.assertIn('\n\t"folders"', self.workspace.read_text())

    def test_new_branch_needs_from(self):
        result = run_script('add', self.repo, 'feature')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('needs --from', result.stderr)
        self.assertFalse((self.root / 'app-feature').exists())

    def test_add_records_the_parent_and_says_where_the_branch_starts(self):
        head = git(self.repo, 'rev-parse', 'main')
        result = run_script('add', self.repo, 'feature', '--from', 'main')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f'from main at {head[:7]}', result.stdout)
        self.assertIn('Parent: main', result.stdout)
        self.assertEqual(git(self.repo, 'config', 'branch.feature.worktreeParent'), 'main')
        self.assertEqual(git(self.repo, 'config', 'branch.feature.worktreeBase'), head)

    def test_add_says_when_the_parent_is_behind_its_remote_copy(self):
        remote = self.root / 'origin.git'
        git(self.root, 'init', '-q', '--bare', str(remote))
        git(self.repo, 'remote', 'add', 'origin', str(remote))
        git(self.repo, 'push', '-q', '-u', 'origin', 'main')
        other = self.root / 'other'
        git(self.root, 'clone', '-q', '-b', 'main', str(remote), str(other))
        commit(other, 'news.txt', 'news\n', 'Teammate change')
        git(other, 'push', '-q', 'origin', 'main')
        git(self.repo, 'fetch', '-q', 'origin')
        result = run_script('add', self.repo, 'feature', '--from', 'main')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('main is 1 commit behind origin/main', result.stdout)

    def test_remove_drops_the_worktree_and_its_entry_but_keeps_unmerged_work(self):
        run_script('add', self.repo, 'fix/login', '--from', 'main')
        commit(self.root / 'app-fix-login', 'login.txt', 'fixed\n', 'Fix login')
        result = run_script('remove', self.root / 'app-fix-login')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse((self.root / 'app-fix-login').exists())
        self.assertEqual(self.workspace_paths(), ['app', 'zeta'])
        self.assertIn("Kept branch fix/login: it has work that isn't in main", result.stdout)
        git(self.repo, 'show-ref', '--verify', '--quiet', 'refs/heads/fix/login')

    def test_remove_takes_the_folder_out_of_vscode_before_deleting_it(self):
        run_script('add', self.repo, 'spare', '--from', 'main')
        folder = self.root / 'app-spare'
        process = start_script('remove', folder, GIT_WORKTREES_UNLIST_PAUSE='1')
        unlisted_while_present = False
        while process.poll() is None:
            try:
                unlisted_while_present |= folder.exists() and 'app-spare' not in self.workspace_paths()
            except json.JSONDecodeError:
                pass  # read while the script was writing the file
            time.sleep(0.02)
        _, stderr = process.communicate()
        self.assertEqual(process.returncode, 0, stderr)
        self.assertTrue(unlisted_while_present, 'the folder was deleted while VS Code still listed it')
        self.assertFalse(folder.exists())

    def test_remove_that_git_refuses_puts_the_entry_back(self):
        run_script('add', self.repo, 'fix/login', '--from', 'main')
        folder = self.root / 'app-fix-login'
        (folder / 'draft.txt').write_text('not saved yet\n')
        result = run_script('remove', folder)
        self.assertEqual(result.returncode, 1)
        self.assertIn('git:', result.stderr)
        self.assertTrue((folder / 'draft.txt').exists())
        self.assertEqual(self.workspace_paths(), ['app', 'app-fix-login', 'zeta'])
        self.assertIn('demo.code-workspace: added back, because the worktree stays', result.stdout)

    def test_remove_deletes_a_branch_with_nothing_new(self):
        run_script('add', self.repo, 'spare', '--from', 'main')
        result = run_script('remove', self.root / 'app-spare')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('Deleted branch spare: main has all its work', result.stdout)
        self.assertIsNone(git_maybe(self.repo, 'rev-parse', '--verify', '--quiet', 'refs/heads/spare'))

    def test_remove_keeps_a_branch_without_a_recorded_parent(self):
        git(self.repo, 'branch', 'old-work')
        run_script('add', self.repo, 'old-work')
        result = run_script('remove', self.root / 'app-old-work')
        self.assertIn('Kept branch old-work: it has no recorded parent', result.stdout)
        git(self.repo, 'show-ref', '--verify', '--quiet', 'refs/heads/old-work')

    def test_existing_branch_without_env(self):
        git(self.repo, 'branch', 'old-work')
        (self.repo / '.env').unlink()
        result = run_script('add', self.repo, 'old-work')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('on existing branch old-work', result.stdout)
        self.assertIn('.env: skipped', result.stdout)

    def test_branch_only_on_the_remote_is_tracked(self):
        remote = self.root / 'origin.git'
        git(self.root, 'init', '-q', '--bare', str(remote))
        git(self.repo, 'remote', 'add', 'origin', str(remote))
        git(self.repo, 'push', '-q', 'origin', 'main:shared')
        result = run_script('add', self.repo, 'shared')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('tracking origin/shared', result.stdout)
        self.assertEqual(git(self.root / 'app-shared', 'rev-parse', '--abbrev-ref', '@{upstream}'), 'origin/shared')

    def test_new_branch_takes_env_from_the_checkout_of_its_start(self):
        run_script('add', self.repo, 'parent', '--from', 'main')
        (self.root / 'app-parent' / '.env').write_text('FROM=parent\n')
        result = run_script('add', self.repo, 'parent-child', '--from', 'parent')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.root / 'app-parent-child' / '.env').read_text(), 'FROM=parent\n')

    def test_workspace_with_comments_is_left_for_a_manual_edit(self):
        text = '{\n\t// my folders\n\t"folders": [{"path": "app"}]\n}\n'
        self.workspace.write_text(text)
        result = run_script('add', self.repo, 'feature', '--from', 'main')
        self.assertEqual(result.returncode, 1)
        self.assertIn('update it by hand', result.stdout)
        self.assertEqual(self.workspace.read_text(), text)
        self.assertTrue((self.root / 'app-feature').is_dir())

    def test_workspace_without_the_main_checkout_is_untouched(self):
        self.write_workspace(['other'])
        before = self.workspace.read_text()
        result = run_script('add', self.repo, 'feature', '--from', 'main')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.workspace.read_text(), before)
        self.assertIn('no .code-workspace file', result.stdout)

    def test_add_at_a_commit_checks_it_out_with_no_branch_beside_the_main_checkout(self):
        first = git(self.repo, 'rev-parse', 'HEAD')
        commit(self.repo, 'README.md', 'later\n', 'Later')
        result = run_script('add', self.repo, '--at', first[:7])
        self.assertEqual(result.returncode, 0, result.stderr)
        folder = self.root / f'app-at-{first[:12]}'
        self.assertEqual(git(folder, 'rev-parse', 'HEAD'), first)
        self.assertEqual(git(folder, 'branch', '--show-current'), '')
        self.assertEqual((folder / 'README.md').read_text(), 'app\n')
        self.assertFalse((folder / '.env').exists())
        self.assertIn('.env: left out', result.stdout)
        self.assertEqual(self.workspace_paths(), ['app', f'app-at-{first[:12]}', 'zeta'])

    def test_add_at_a_commit_that_the_repository_lacks_says_so(self):
        result = run_script('add', self.repo, '--at', 'abcdef1')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('app has no commit or tag abcdef1, even after a fetch from origin.', result.stderr)

    def test_add_at_a_tag_checks_out_the_commit_that_it_names(self):
        first = git(self.repo, 'rev-parse', 'HEAD')
        git(self.repo, 'tag', '-a', 'v1.4.0', '-m', 'Release 1.4.0')
        commit(self.repo, 'README.md', 'later\n', 'Later')
        result = run_script('add', self.repo, '--at', 'v1.4.0')
        self.assertEqual(result.returncode, 0, result.stderr)
        folder = self.root / f'app-at-{first[:12]}'
        self.assertEqual(git(folder, 'rev-parse', 'HEAD'), first)
        self.assertIn(f'Created {folder} at commit {first[:12]}, which v1.4.0 names, with no branch', result.stdout)

    def test_add_at_takes_nothing_that_git_reads_as_an_option(self):
        result = run_script('add', self.repo, '--at=--upload-pack=x')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('is no commit: give its hash or a tag', result.stderr)

    def test_add_takes_a_branch_or_a_commit(self):
        for args in ([], ['feature', '--at', 'main'], ['--at', 'main', '--from', 'main']):
            self.assertNotEqual(run_script('add', self.repo, *args).returncode, 0, args)

    def test_remove_drops_a_commit_s_checkout_and_touches_no_branch(self):
        first = git(self.repo, 'rev-parse', 'HEAD')
        run_script('add', self.repo, '--at', first)
        branches = git(self.repo, 'branch', '--list')
        result = run_script('remove', self.root / f'app-at-{first[:12]}')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse((self.root / f'app-at-{first[:12]}').exists())
        self.assertEqual(git(self.repo, 'branch', '--list'), branches)
        self.assertEqual(self.workspace_paths(), ['app', 'zeta'])

    def test_refuses_an_existing_folder(self):
        (self.root / 'app-feature').mkdir()
        result = run_script('add', self.repo, 'feature', '--from', 'main')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('already exists', result.stderr)


if __name__ == '__main__':
    unittest.main()
