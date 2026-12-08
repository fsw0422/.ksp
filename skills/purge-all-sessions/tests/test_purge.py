"""Tests for purge.py. They run on a throwaway home folder, never the real one."""
import contextlib, io, json, os, sys, tempfile, time, unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'scripts'))
import purge

ARCHIVED = 'aaaaaaaa-0000-4000-8000-000000000001'   # Desktop id of an archived session
ARCHIVED_CLI = 'aaaaaaaa-0000-4000-8000-0000000000c1'
ARCHIVED_OLD_CLI = 'aaaaaaaa-0000-4000-8000-0000000000c0'
KEPT = 'bbbbbbbb-0000-4000-8000-000000000001'       # archived, but in a kept folder
KEPT_CLI = 'bbbbbbbb-0000-4000-8000-0000000000c1'
ACTIVE = 'cccccccc-0000-4000-8000-000000000001'     # in the sidebar, not archived
ACTIVE_CLI = 'cccccccc-0000-4000-8000-0000000000c1'
HIDDEN_CLI = 'dddddddd-0000-4000-8000-0000000000c1'  # no Desktop record at all
DAY_AGO = time.time() - 86400


class PurgeTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = os.path.realpath(tmp.name)
        claude = self.home + '/.claude'
        desktop = self.home + '/Library/Application Support/Claude'
        for name, value in (('HOME', self.home), ('CLAUDE', claude), ('DESKTOP', desktop),
                            ('PW', self.home + '/.playwright-chromium-browser')):
            patcher = mock.patch.object(purge, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        env = mock.patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop('CLAUDE_JOB_DIR', None)
        self.app, self.jobhunt = self.home + '/app', self.home + '/jobhunt'
        os.makedirs(self.app)
        os.makedirs(self.jobhunt)
        self.manifest = self.home + '/manifest.json'

        self.record(ARCHIVED, self.app, ARCHIVED_CLI, archived=True, prior=[ARCHIVED_OLD_CLI])
        self.record(KEPT, self.jobhunt, KEPT_CLI, archived=True)
        self.record(ACTIVE, self.app, ACTIVE_CLI)
        for u in (ARCHIVED_CLI, ARCHIVED_OLD_CLI, ACTIVE_CLI, HIDDEN_CLI):
            self.transcript('-app', u)
        self.transcript('-jobhunt', KEPT_CLI)

    RECORDS = 'Library/Application Support/Claude/claude-code-sessions/acct/org'

    def record(self, desktop_id, cwd, cli, archived=False, prior=()):
        folder = self.path(self.RECORDS)
        os.makedirs(folder, exist_ok=True)
        rec = {'recordKind': 'ccd', 'sessionId': 'local_' + desktop_id, 'cwd': cwd,
               'title': f'title of {desktop_id[:8]}', 'cliSessionId': cli,
               'lastAssistantCliSessionId': cli, 'priorCliSessionIds': list(prior),
               'isArchived': archived, 'lastActivityAt': DAY_AGO * 1000}
        with open(f'{folder}/local_{desktop_id}.json', 'w') as f:
            json.dump(rec, f)

    def app_deletes(self, desktop_id, cli):
        """What the app's delete_session leaves: a tombstone and a release marker."""
        os.remove(self.path(f'{self.RECORDS}/local_{desktop_id}.json'))
        with open(self.path(f'{self.RECORDS}/deleted_{desktop_id}'), 'w') as f:
            f.write(str(int(time.time() * 1000)))
        with open(self.path(f'.claude/projects/-app/{cli}.desktop-released.json'), 'w') as f:
            f.write('{"reason": "delete"}')

    def transcript(self, project, u, when=DAY_AGO):
        path = self.path(f'.claude/projects/{project}/{u}.jsonl')
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w') as f:
            f.write('{"type": "user"}\n')
        os.makedirs(self.path(f'.claude/file-history/{u}'), exist_ok=True)
        os.utime(path, (when, when))
        return path

    def path(self, rel):
        return os.path.join(self.home, rel)

    def run_purge(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            purge.main(list(args))
        return out.getvalue()

    def plan_archived(self, *extra):
        out = self.run_purge('plan', '--platform', 'claude', '--archived',
                             '--keep-folder', self.jobhunt, '--manifest', self.manifest, *extra)
        with open(self.manifest) as f:
            return out, json.load(f)

    def planned(self, man, u):
        return [p for p in man['rm'] if u in os.path.basename(p)]

    def test_archived_plan_picks_archived_sessions_outside_kept_folders(self):
        out, man = self.plan_archived()
        self.assertEqual(man['desktop_sessions'], ['local_' + ARCHIVED])
        for u in (ARCHIVED_CLI, ARCHIVED_OLD_CLI):
            self.assertIn(self.path(f'.claude/projects/-app/{u}.jsonl'), man['rm'])
            self.assertIn(self.path(f'.claude/file-history/{u}'), man['rm'])
        for u in (KEPT_CLI, ACTIVE_CLI, HIDDEN_CLI):
            self.assertEqual(self.planned(man, u), [])
        self.assertIn('keep    local_' + KEPT, out)
        self.assertIn('delete  local_' + ARCHIVED, out)
        self.assertTrue(os.path.exists(self.path(f'.claude/projects/-app/{ARCHIVED_CLI}.jsonl')))

    def test_archived_plan_lists_the_marker_the_app_writes_on_delete(self):
        _, man = self.plan_archived()
        self.assertIn(self.path(f'.claude/projects/-app/{ARCHIVED_CLI}.desktop-released.json'), man['rm'])

    def test_transcript_another_record_uses_stays(self):
        self.record(ACTIVE, self.app, ACTIVE_CLI, prior=[ARCHIVED_OLD_CLI])
        out, man = self.plan_archived()
        self.assertEqual(self.planned(man, ARCHIVED_OLD_CLI), [])
        self.assertIn(f'keep transcript {ARCHIVED_OLD_CLI}  (also used by', out)

    def test_recently_touched_transcript_stays(self):
        self.transcript('-app', ARCHIVED_CLI, when=time.time())
        out, man = self.plan_archived()
        self.assertEqual(self.planned(man, ARCHIVED_CLI), [])
        self.assertIn(f'keep transcript {ARCHIVED_CLI}  (active in last 10 min)', out)

    def test_apply_after_the_app_delete_removes_leftovers_only(self):
        _, man = self.plan_archived()
        self.app_deletes(ARCHIVED, ARCHIVED_CLI)
        self.run_purge('apply', '--manifest', self.manifest)
        for p in man['rm']:
            self.assertFalse(os.path.lexists(p), p)
        for u, project in ((KEPT_CLI, '-jobhunt'), (ACTIVE_CLI, '-app'), (HIDDEN_CLI, '-app')):
            self.assertTrue(os.path.exists(self.path(f'.claude/projects/{project}/{u}.jsonl')), u)

    def test_apply_keeps_files_of_a_session_the_app_skipped(self):
        self.plan_archived()
        out = self.run_purge('apply', '--manifest', self.manifest)  # no app delete happened
        self.assertIn('kept the files of 1 sessions still in the app: local_' + ARCHIVED, out)
        self.assertTrue(os.path.exists(self.path(f'.claude/projects/-app/{ARCHIVED_CLI}.jsonl')))

    def test_default_plan_still_keeps_archived_sessions(self):
        self.run_purge('plan', '--platform', 'claude', '--manifest', self.manifest)
        with open(self.manifest) as f:
            man = json.load(f)
        self.assertEqual(man['desktop_sessions'], [])
        self.assertEqual(self.planned(man, ARCHIVED_CLI), [])
        self.assertIn(self.path(f'.claude/projects/-app/{HIDDEN_CLI}.jsonl'), man['rm'])

    def test_hidden_plan_names_sessions_from_their_transcript_without_history(self):
        lines = [{'type': 'queue-operation', 'content': 'Say OK'},
                 {'type': 'user', 'isMeta': True, 'cwd': self.app, 'message': {'content': 'a caveat'}},
                 {'type': 'user', 'message': {'content': '<command-name>/clear</command-name>'}},
                 {'type': 'user', 'message': {'content': [{'type': 'text', 'text': 'fix  the\nlogin'}]}},
                 {'type': 'custom-title', 'customTitle': 'Login fix'}]
        hidden = self.path(f'.claude/projects/-app/{HIDDEN_CLI}.jsonl')
        with open(hidden, 'w') as f:
            f.write(''.join(json.dumps(line) + '\n' for line in lines))
        os.utime(hidden, (DAY_AGO, DAY_AGO))
        leftover = 'eeeeeeee-0000-4000-8000-0000000000c1'
        os.makedirs(self.path(f'.claude/session-env/{leftover}'))

        out = self.run_purge('plan', '--platform', 'claude', '--manifest', self.manifest)

        self.assertIn(f'purge {HIDDEN_CLI[:8]}', out)
        self.assertIn('~/app  "Login fix"', out)
        self.assertIn(f'purge {leftover[:8]}', out)
        self.assertIn('-  (no transcript, leftovers only)', out)
        self.assertEqual(purge.transcript_info(HIDDEN_CLI)['first'], 'fix the login')

    def test_storage_scan_reads_until_two_whole_reads_agree(self):
        reads = [({'a'}, False), ({'a', 'b'}, True), ({'a', 'b'}, True), ({'c'}, True)]
        with mock.patch.object(purge, 'scan_desktop', side_effect=reads) as scan, \
                mock.patch.object(purge.time, 'sleep'):
            self.assertEqual(purge.desktop_ids({'a', 'b', 'c'}), {'a', 'b'})
        self.assertEqual(scan.call_count, 3)

    def test_storage_scan_that_never_settles_keeps_every_id_it_saw(self):
        reads = [({'a'}, True), ({'b'}, True), ({'a'}, True)]
        with mock.patch.object(purge, 'scan_desktop', side_effect=reads), \
                mock.patch.object(purge.time, 'sleep'), contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(purge.desktop_ids({'a', 'b'}, tries=3), {'a', 'b'})
        self.assertIn('changed during 3 reads', err.getvalue())

    def test_a_storage_file_that_vanishes_mid_read_makes_the_read_partial(self):
        storage = self.path('Library/Application Support/Claude/Local Storage/leveldb')
        os.makedirs(storage)
        with open(storage + '/000001.log', 'wb') as f:
            f.write(HIDDEN_CLI.encode())
        gone = [(storage, [], ['000001.log', '000002.ldb'])]  # 000002.ldb was listed, then removed
        with mock.patch.object(purge.os, 'walk', side_effect=lambda top: gone if 'Local Storage' in top else []):
            self.assertEqual(purge.scan_desktop({HIDDEN_CLI}), ({HIDDEN_CLI}, False))
        self.assertEqual(purge.scan_desktop({HIDDEN_CLI}), ({HIDDEN_CLI}, True))

    def test_keep_folder_needs_archived(self):
        with self.assertRaises(SystemExit):
            purge.main(['plan', '--platform', 'claude', '--keep-folder', self.jobhunt])


if __name__ == '__main__':
    unittest.main()
