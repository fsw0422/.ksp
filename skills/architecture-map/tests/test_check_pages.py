"""Tests of the page check, on this skill's example page and a made-up checkout that holds every line it names."""
import importlib.util
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
SCRIPT = SKILL / 'scripts' / 'check_pages.py'
PLACE = re.compile(r'`([^`\s:]+):(\d+)`(?: "([^"]+)")?')
COMMIT = re.compile(r'^\| (\w+) \| `([0-9a-f]{7})` \|$', re.MULTILINE)


def has_chrome():
    """Whether the mermaid-image skill finds its Chrome for Testing, which reads the diagrams."""
    spec = importlib.util.spec_from_file_location('render', SKILL.parent / 'mermaid-image' / 'scripts' / 'render.py')
    try:
        render = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(render)
        return Path(render.find_browser()).is_file()
    except (OSError, SystemExit, AttributeError):
        return False


needs_chrome = unittest.skipUnless(has_chrome(), "the mermaid-image skill's Chrome for Testing reads the diagrams")


def git(checkout, *command):
    done = subprocess.run(['git', '-C', str(checkout), '-c', 'user.name=Test', '-c', 'user.email=test@example.com',
                           '-c', 'commit.gpgsign=false', *command], capture_output=True, text=True, check=True)
    return done.stdout.strip()


class CheckTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name).resolve()
        self.map, self.code = root / 'flow-map', root / 'code'
        self.source = self.map / 'pages' / 'architecture.md'
        self.source.parent.mkdir(parents=True)
        self.example = (SKILL / 'assets' / 'architecture.md').read_text(encoding='utf-8')
        self.write_code()
        self.write_page()

    def write_code(self):
        """A checkout for each repository the example page names, holding each file it names, long enough, with
        each test's title on its line."""
        lines = {}
        for path, line, title in PLACE.findall(self.example):
            held = lines.setdefault(path, {})
            held[int(line)] = title or held.get(int(line), '')
        for path, held in lines.items():
            file = self.code / path
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(''.join(f"it('{held.get(number, '')}')\n" for number in range(1, max(held) + 1)))
        self.checkouts, self.heads = {}, {}
        for checkout in sorted(self.code.iterdir()):
            git(checkout, 'init', '-q')
            git(checkout, 'add', '-A')
            git(checkout, 'commit', '-q', '-m', 'The code')
            self.checkouts[checkout.name] = checkout
            self.heads[checkout.name] = git(checkout, 'rev-parse', '--short=7', 'HEAD')

    def write_page(self, changed=None):
        """The example page, read from these checkouts' commits, with its changes: old text to new text."""
        text = self.example
        for repository, commit in COMMIT.findall(text):
            text = text.replace(f'`{commit}`', f'`{self.heads[repository]}`')
        for old, new in (changed or {}).items():
            self.assertIn(old, text)
            text = text.replace(old, new)
        self.source.write_text(text, encoding='utf-8')

    def check(self, *options, code=True, env=None, leave_out=()):
        given = [f'--code={name}={path}' for name, path in self.checkouts.items() if code and name not in leave_out]
        done = subprocess.run([sys.executable, '-I', str(SCRIPT), str(self.map), *given, *options],
                              capture_output=True, text=True, env={**os.environ, **(env or {})})
        return done.returncode, (done.stdout + done.stderr).splitlines()

    @needs_chrome
    def test_the_example_page_passes(self):
        code, lines = self.check()

        self.assertEqual(lines, [
            'Checked: 3 diagrams, and 26 rows read from 13 files.',
            "Not in the code, by the page's own words: Learner."])
        self.assertEqual(code, 0)

    def test_a_missing_section_is_told(self):
        self.write_page({'## Containers': '## What runs'})

        code, lines = self.check()

        self.assertIn('pages/architecture.md has no "## Containers" section.', lines)
        self.assertEqual(code, 1)

    def test_a_missing_page_is_told(self):
        self.source.unlink()

        code, lines = self.check()

        self.assertIn(f'{self.source} is missing.', lines)
        self.assertEqual(code, 1)

    def test_a_place_in_a_repository_without_a_commit_is_told(self):
        self.write_page({f'| frontend | `{self.heads["frontend"]}` |\n': ''})

        code, lines = self.check()

        self.assertIn('pages/architecture.md, line 22: "Class Player": frontend/package.json starts with no '
                      'repository that the commit table names.', lines)
        self.assertEqual(code, 1)

    @needs_chrome
    def test_a_box_and_an_arrow_of_a_c4_diagram_without_a_row_are_told(self):
        self.write_page({
            '| Speech service | `backend/src/adapters/secondary/speech/SpeechClient.ts:14` |\n| Learner →':
                '| Learner →',
            '| Class Player → Speech service | `backend/src/adapters/secondary/speech/SpeechClient.ts:31` |\n': ''})

        code, lines = self.check()

        self.assertIn('pages/architecture.md, line 23: the box "Speech service" has no row.', lines)
        self.assertIn('pages/architecture.md, line 23: the arrow "Class Player → Speech service" has no row.', lines)
        self.assertEqual(code, 1)

    @needs_chrome
    def test_an_arrow_of_a_flowchart_without_a_row_is_told(self):
        self.write_page({
            '| Product API → Speech service | `backend/src/adapters/secondary/speech/SpeechClient.ts:31` |\n': ''})

        _, lines = self.check()

        self.assertIn('pages/architecture.md, line 48: the arrow "Product API → Speech service" has no row.', lines)

    @needs_chrome
    def test_a_flowchart_is_read_as_mermaid_reads_it(self):
        self.write_page({'```mermaid\nflowchart TD\n': '```mermaid\n%% What runs\nflowchart TD\n',
                         '    App -->|"HTTPS"| API\n': '    App -->|"HTTPS"| API --> Table\n'})

        code, lines = self.check()

        self.assertEqual([line for line in lines if line.startswith('pages/')], [])
        self.assertEqual(code, 0)

    @needs_chrome
    def test_a_participant_without_a_row_is_told(self):
        self.write_page({'## Rules that a test proves': '## Reopening a Class\n\n```mermaid\nsequenceDiagram\n'
                         '    participant App as Mobile app\n    participant API as Product API\n'
                         '    App->>API: Reopen the Class\n```\n\n| Part | Read from |\n| --- | --- |\n'
                         '| Mobile app | `frontend/package.json:12` |\n\n## Rules that a test proves'})

        _, lines = self.check()

        self.assertIn('pages/architecture.md, line 109: the participant "Product API" has no row.', lines)

    @needs_chrome
    def test_a_chart_needs_a_row_that_says_where_it_was_read_from(self):
        self.write_page({'## Rules that a test proves': '## Plays\n\n```mermaid\npie\n    "Plays" : 3\n'
                         '    "Pauses" : 1\n```\n\n| Part | Read from |\n| --- | --- |\n\n'
                         '## Rules that a test proves'})

        _, lines = self.check()

        self.assertIn('pages/architecture.md, line 108: the pie diagram has no row that says where it was read from.',
                      lines)

    @needs_chrome
    def test_a_diagram_that_mermaid_cannot_read_is_told(self):
        self.write_page({'    App -->|"HTTPS"| API\n': '    App -->|"HTTPS| API\n'})

        _, lines = self.check()

        told = [line for line in lines if line.startswith('pages/')]
        self.assertEqual(len(told), 1)
        self.assertTrue(told[0].startswith(
            "pages/architecture.md, line 35: Mermaid can't read the diagram: Parse error"))

    def test_without_chrome_the_diagrams_are_not_read_and_it_says_so(self):
        self.write_page({'| Learner | Not in the code: the person who uses the app |\n': ''})

        code, lines = self.check(env={'MERMAID_IMAGE_BROWSER': str(self.map / 'no-chrome')})

        self.assertTrue(lines[-1].startswith('Chrome for Testing did not start ('))
        self.assertTrue(lines[-1].endswith("so no diagram's parts were checked against its table. "
                                           'The mermaid-image skill sets it up.'))
        self.assertEqual(code, 0)

    @needs_chrome
    def test_a_row_for_something_the_diagram_does_not_show_is_told(self):
        self.write_page({'| Learner | Not in the code': '| Teacher | Not in the code'})

        _, lines = self.check()

        self.assertIn('pages/architecture.md, line 23: "Teacher" is no box and no arrow of the diagram.', lines)

    @needs_chrome
    def test_an_arrow_with_two_heads_takes_a_row_in_either_direction(self):
        self.write_page({'| Product API → Product table |': '| Product table → Product API |'})

        code, _ = self.check()

        self.assertEqual(code, 0)

    def test_a_diagram_without_its_table_is_told(self):
        self.write_page({'| Part | Read from |\n| --- | --- |\n| Mobile app |':
                         '| Step | Where |\n| --- | --- |\n| Mobile app |'})

        _, lines = self.check()

        self.assertIn('pages/architecture.md, line 35: the diagram has no table with "Part" and "Read from" right '
                      'after it.', lines)

    def test_a_place_that_the_code_does_not_have_is_told(self):
        self.write_page({'`backend/src/Main.ts:18`': '`backend/src/Main.ts:900`',
                         '`frontend/src/api/classClient.ts:8`': '`frontend/src/api/gone.ts:8`'})

        _, lines = self.check()

        self.assertIn('pages/architecture.md, line 48: "Product API": backend/src/Main.ts has no line 900.', lines)
        self.assertIn('pages/architecture.md, line 48: "Mobile app → Product API": src/api/gone.ts is not in the '
                      'frontend checkout.', lines)

    def test_a_place_is_looked_up_only_in_its_own_repository(self):
        self.write_page({'| Mobile app | `frontend/package.json:12` |': '| Mobile app | `frontend/src/Main.ts:18` |'})

        _, lines = self.check()

        self.assertIn('pages/architecture.md, line 48: "Mobile app": src/Main.ts is not in the frontend checkout.',
                      lines)

    def test_a_place_in_a_repository_that_no_code_names_is_told(self):
        _, lines = self.check(leave_out=('frontend',))

        self.assertIn('pages/architecture.md, line 23: "Class Player": frontend/package.json starts with frontend, '
                      'which no --code names.', lines)

    def test_a_checkout_must_be_named_by_its_repository(self):
        done = subprocess.run([sys.executable, '-I', str(SCRIPT), str(self.map), '--code', str(self.code / 'backend')],
                              capture_output=True, text=True)

        self.assertIn('give it as <repository>=<checkout>', done.stderr)
        self.assertEqual(done.returncode, 2)

    def test_a_row_with_no_place_and_no_reason_is_told(self):
        self.write_page({'Not in the code: the person who uses the app': 'The person who uses the app'})

        _, lines = self.check()

        self.assertIn('pages/architecture.md, line 23: "Learner" names no place in the code, such as '
                      '`backend/src/Main.ts:41`, and no reason after "Not in the code:".', lines)

    def test_a_rule_whose_test_has_another_title_is_told(self):
        self.write_page({'"the core imports no adapter"': '"the core imports no port"'})

        _, lines = self.check()

        self.assertIn('pages/architecture.md, line 102: "The core imports nothing from an adapter": line 8 of '
                      'backend/test/structure.spec.ts doesn\'t hold the title "the core imports no port".', lines)

    def test_a_rule_needs_its_test_title_in_quotes(self):
        self.write_page({'`backend/test/structure.spec.ts:8` "the core imports no adapter"':
                         '`backend/test/structure.spec.ts:8`'})

        _, lines = self.check()

        self.assertIn('pages/architecture.md, line 102: "The core imports nothing from an adapter" names no test title '
                      'in quotes after its place, such as `backend/test/a.spec.ts:12` "keeps the audio private".',
                      lines)

    @needs_chrome
    def test_an_escaped_pipe_stays_in_its_cell(self):
        self.write_page({'App["Mobile app\\nReact Native"]': 'App["Mobile app | tablet\\nReact Native"]',
                         '| Mobile app | `frontend': '| Mobile app \\| tablet | `frontend',
                         '| Mobile app → Product API |': '| Mobile app \\| tablet → Product API |'})

        code, lines = self.check()

        self.assertEqual([line for line in lines if line.startswith('pages/')], [])
        self.assertEqual(code, 0)

    def test_a_rule_needs_a_test_and_takes_no_reason_in_its_place(self):
        self.write_page({'`backend/test/structure.spec.ts:8` "the core imports no adapter"':
                         'Not in the code: everyone knows it'})

        _, lines = self.check()

        self.assertIn('pages/architecture.md, line 102: "The core imports nothing from an adapter" names no place in '
                      'the code, such as `backend/src/Main.ts:41`.', lines)

    def test_a_page_read_at_another_commit_than_the_checkout_holds_is_told(self):
        backend = self.checkouts['backend']
        (backend / 'new.txt').write_text('later\n')
        git(backend, 'add', '-A')
        git(backend, 'commit', '-q', '-m', 'Later')

        code, lines = self.check()

        later = git(backend, 'rev-parse', '--short=7', 'HEAD')
        self.assertIn(f"pages/architecture.md doesn't name {later} for backend, the commit that {backend} is at, "
                      'or a commit with the same files. Read the page from the code at one commit, and name it.', lines)
        self.assertEqual(code, 1)

    def test_a_page_read_at_a_commit_that_a_squash_merged_passes(self):
        backend = self.checkouts['backend']
        squash = git(backend, 'commit-tree', 'HEAD^{tree}', '-m', 'The squash, on the parent')
        git(backend, 'reset', '-q', '--hard', squash)

        _, lines = self.check()

        self.assertNotEqual(git(backend, 'rev-parse', '--short=7', 'HEAD'), self.heads['backend'])
        self.assertFalse([line for line in lines if "doesn't name" in line], lines)

    def test_a_page_read_at_a_commit_that_git_no_longer_has_is_told(self):
        self.write_page({f'`{self.heads["backend"]}`': '`0000000`'})

        code, lines = self.check()

        told = f"pages/architecture.md doesn't name {self.heads['backend']} for backend"
        self.assertTrue([line for line in lines if line.startswith(told)], lines)
        self.assertEqual(code, 1)

    def test_without_a_checkout_only_the_shape_is_checked_and_it_says_so(self):
        self.write_page({'`backend/src/Main.ts:18`': '`backend/src/Main.ts:900`'})

        code, lines = self.check(code=False)

        self.assertEqual(lines[-1], 'No --code was given, so no place and no commit was checked against the code.')
        self.assertEqual(code, 0)


if __name__ == '__main__':
    unittest.main()
