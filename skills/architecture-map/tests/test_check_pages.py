"""Tests of the page check, on this skill's example pages and a made-up checkout that holds every line they name."""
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


class Checkouts(unittest.TestCase):
    """A map folder with the example page, and a checkout for each repository that the example pages name."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name).resolve()
        self.map, self.code = root / 'flow-map', root / 'code'
        self.source = self.map / 'pages' / 'architecture.md'
        self.source.parent.mkdir(parents=True)
        self.example = (SKILL / 'assets' / 'architecture.md').read_text(encoding='utf-8')
        self.sequence = (SKILL / 'assets' / 'sequence.md').read_text(encoding='utf-8')
        self.write_code()
        self.write_page()

    def write_code(self):
        """A checkout for each repository the example pages name, holding each file they name, long enough, with
        each test's title on its line."""
        lines = {}
        for path, line, title in PLACE.findall(self.example + self.sequence):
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

    def write_page(self, changed=None, example=None, name='architecture'):
        """An example page, read from these checkouts' commits, with its changes: old text to new text. Without
        `example`, it's the example Architecture page."""
        text = example or self.example
        for repository, commit in COMMIT.findall(text):
            text = text.replace(f'`{commit}`', f'`{self.heads[repository]}`')
        for old, new in (changed or {}).items():
            self.assertIn(old, text)
            text = text.replace(old, new)
        self.source.with_name(f'{name}.md').write_text(text, encoding='utf-8')

    def write_sequence(self, changed=None, name='reopen-a-class'):
        self.write_page(changed, self.sequence, name)

    def check(self, *options, code=True, env=None, leave_out=()):
        given = [f'--code={name}={path}' for name, path in self.checkouts.items() if code and name not in leave_out]
        done = subprocess.run([sys.executable, '-I', str(SCRIPT), str(self.map), *given, *options],
                              capture_output=True, text=True, env={**os.environ, **(env or {})})
        return done.returncode, (done.stdout + done.stderr).splitlines()


class CheckTest(Checkouts):
    @needs_chrome
    def test_the_example_page_passes(self):
        code, lines = self.check()

        self.assertEqual(lines, [
            'Checked: 1 page with 3 diagrams, and 26 rows read from 13 files.',
            "Not in the code, by the pages' own words: Learner."])
        self.assertEqual(code, 0)

    def test_a_missing_section_is_told(self):
        self.write_page({'## Containers': '## What runs'})

        code, lines = self.check()

        self.assertIn('pages/architecture.md has no "## Containers" section.', lines)
        self.assertEqual(code, 1)

    def test_a_missing_page_is_told(self):
        self.source.unlink()

        code, lines = self.check()

        self.assertIn(f"{self.source} is missing, and no other page's title starts with a spec ID.", lines)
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

    def test_a_place_outside_a_table_is_opened_too(self):
        self.write_page({'What runs, and what each one talks to.\n':
                         'What runs, and what each one talks to.\n\n'
                         '- **The API starts here:** `backend/src/Main.ts:18`, and never at `backend/src/Main.ts:900`.\n'})

        code, lines = self.check()

        self.assertEqual([line for line in lines if line.startswith('pages/')], [
            'pages/architecture.md, line 35: "backend/src/Main.ts:900": backend/src/Main.ts has no line 900.'])
        self.assertEqual(code, 1)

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
                      f'or a commit with the same files. None of the files it names changed since '
                      f'{self.heads["backend"]}.', lines)
        self.assertEqual(code, 1)

    def test_a_page_read_before_a_file_it_names_changed_names_that_file(self):
        backend = self.checkouts['backend']
        with (backend / 'src' / 'Main.ts').open('a') as file:
            file.write('later\n')
        git(backend, 'mv', 'src/core/ports/AudioStore.ts', 'src/core/ports/Audio.ts')
        git(backend, 'commit', '-q', '-a', '-m', 'Later')

        _, lines = self.check()

        told = [line for line in lines if "doesn't name" in line]
        self.assertEqual(len(told), 1)
        self.assertTrue(told[0].endswith(f'Of the files it names, 2 changed since {self.heads["backend"]}: '
                                         'backend/src/Main.ts, backend/src/core/ports/AudioStore.ts.'), told)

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

        told = [line for line in lines
                if line.startswith(f"pages/architecture.md doesn't name {self.heads['backend']} for backend")]
        self.assertEqual(len(told), 1, lines)
        self.assertTrue(told[0].endswith('Read the page from the code at one commit, and name it.'))
        self.assertEqual(code, 1)

    def test_without_a_checkout_only_the_shape_is_checked_and_it_says_so(self):
        self.write_page({'`backend/src/Main.ts:18`': '`backend/src/Main.ts:900`'})

        code, lines = self.check(code=False)

        self.assertEqual(lines[-1], 'No --code was given, so no place and no commit was checked against the code.')
        self.assertEqual(code, 0)


class SequencePages(Checkouts):
    """A page whose title starts with spec IDs shows the sequence of those rules: the calls that cross the network."""

    @needs_chrome
    def test_the_example_sequence_page_passes_beside_the_architecture_page(self):
        self.write_sequence()

        code, lines = self.check()

        self.assertEqual(lines, [
            'Checked: 2 pages with 4 diagrams, and 36 rows read from 13 files.',
            "Not in the code, by the pages' own words: 6, Learner."])
        self.assertEqual(code, 0)

    @needs_chrome
    def test_a_sequence_page_is_checked_without_an_architecture_page(self):
        self.source.unlink()
        self.write_sequence()

        code, lines = self.check()

        self.assertEqual(lines[0], 'Checked: 1 page with 1 diagram, and 10 rows read from 7 files.')
        self.assertEqual(code, 0)

    def test_lines_prints_each_place_with_the_text_of_its_line(self):
        self.source.unlink()
        self.write_sequence()

        code, lines = self.check('--lines')

        self.assertEqual(lines[:5], [
            'pages/reopen-a-class.md',
            '  Mobile app: frontend/package.json:12',
            "      it('')",
            '  Product API: backend/src/Main.ts:18',
            "      it('')"])
        self.assertIn('  backend/src/adapters/primary/rest/ClassController.ts:14', lines)  # under the table
        self.assertEqual(code, 0)

    def test_a_page_with_any_other_title_is_not_checked(self):
        self.write_sequence({'# AUDIO-001, AUDIO-002: Reopening a Class': '# Notes'}, name='notes')

        code, lines = self.check(code=False)

        self.assertEqual(lines[0], 'Checked: 1 page with 3 diagrams, and 26 rows read from 13 files.')
        self.assertEqual(code, 0)

    @needs_chrome
    def test_a_message_without_a_row_is_told_by_its_number_and_its_text(self):
        self.write_sequence({'| 3 | `id`, `title`, `audioKey` | '
                             '`backend/src/adapters/secondary/dynamo/ClassTable.ts:27` |\n': ''})

        code, lines = self.check()

        self.assertIn('pages/reopen-a-class.md, line 28: message 3, "Product table → Product API: {id, title, '
                      'audioKey}", has no row.', lines)
        self.assertEqual(code, 1)

    @needs_chrome
    def test_a_row_for_a_message_that_the_diagram_does_not_have_is_told(self):
        self.write_sequence({'| 6 | The audio file |': '| 7 | The audio file |'})

        _, lines = self.check()

        told = [line for line in lines if line.startswith('pages/reopen-a-class.md')]
        self.assertEqual(told, [
            'pages/reopen-a-class.md, line 28: message 6, "Class audio → Mobile app: The audio", has no row.',
            'pages/reopen-a-class.md, line 28: "7" is no participant and no message number of the diagram.'])

    @needs_chrome
    def test_a_sequence_must_number_its_messages(self):
        self.write_sequence({'    autonumber\n': ''})

        _, lines = self.check()

        self.assertIn("pages/reopen-a-class.md, line 12: the sequence diagram doesn't number its messages from 1. "
                      'Give it one line `autonumber`, so each row names its message by the number on the picture.',
                      lines)

    @needs_chrome
    def test_a_sequence_page_needs_a_sequence_diagram(self):
        self.write_page({'# Architecture': '# AUDIO-003: Reopening a Class, when the audio fails to load'},
                        name='the-audio-fails')

        _, lines = self.check()

        self.assertIn('pages/the-audio-fails.md has no sequence diagram, and its title names AUDIO-003. A page whose '
                      'title starts with spec IDs shows their sequence.', lines)

    def test_a_spec_id_has_one_sequence_page(self):
        self.write_sequence()
        self.write_sequence({'# AUDIO-001, AUDIO-002:': '# AUDIO-002, AUDIO-003:'}, name='the-audio-fails')

        code, lines = self.check(code=False)

        self.assertIn('AUDIO-002 has 2 sequence pages: pages/reopen-a-class.md, pages/the-audio-fails.md. '
                      'Give one ID one page.', lines)
        self.assertEqual(code, 1)

    def test_a_sequence_page_read_before_its_code_changed_names_the_files_and_its_spec_ids(self):
        self.write_sequence()
        frontend = self.checkouts['frontend']
        with (frontend / 'src' / 'screens' / 'Player.tsx').open('a') as file:
            file.write('later\n')
        git(frontend, 'commit', '-q', '-a', '-m', 'Later')

        code, lines = self.check()

        later = git(frontend, 'rev-parse', '--short=7', 'HEAD')
        self.assertIn(f"pages/reopen-a-class.md doesn't name {later} for frontend, the commit that {frontend} is at, "
                      f'or a commit with the same files. Of the files it names, 1 changed since '
                      f'{self.heads["frontend"]}: frontend/src/screens/Player.tsx. They are on the path of '
                      'AUDIO-001, AUDIO-002.', lines)
        self.assertEqual(code, 1)


if __name__ == '__main__':
    unittest.main()
