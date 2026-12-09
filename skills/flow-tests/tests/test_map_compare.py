"""Tests of what the map keeps so its page can compare two maps: the family's links, the digests, the snapshots of
each landing, the other changes' maps drawn again after one lands, and what a change's page holds of its parent."""
import hashlib
import importlib.util
import json
import shutil
import subprocess
import sys
import unittest
from unittest import mock

from test_change_maps import ChangeMapTest
from test_flow_map import SCRIPT, draw, draw_again
from test_landing import LandingTest, land
from test_pages import HAS_MARKDOWN, a_picture, draw_by_hand, drawn_page, write

sys.path.insert(0, str(SCRIPT.parent))
import family  # noqa: E402
import map_digests  # noqa: E402
import snapshots  # noqa: E402
from map_folder import load, one_at_a_time, save  # noqa: E402


def saved(folder):
    return json.loads((folder / 'flows.json').read_text(encoding='utf-8'))


def digests(folder):
    return json.loads((folder / 'digests.json').read_text(encoding='utf-8'))


class FamilyLinks(ChangeMapTest):
    def test_a_change_s_map_is_listed_once_among_its_parent_s_children(self):
        a = self.map_of('001-initial-pause')

        draw(self.walk('a', 'pause'), a, '--parent', str(self.parent))
        draw(self.walk('a', 'player'), a)

        self.assertEqual(saved(self.parent)['children'], ['../../001-initial-pause/android'])

    def test_a_child_moved_to_the_trash_leaves_the_list_at_the_parent_s_next_draw(self):
        a = self.map_of('001-initial-pause')
        draw(self.walk('a', 'pause'), a, '--parent', str(self.parent))

        shutil.rmtree(a.parent)
        draw_again(self.parent)

        self.assertEqual(saved(self.parent)['children'], [])

    def test_a_child_whose_flows_can_t_be_read_doesn_t_stop_its_parent_s_draw(self):
        a = self.map_of('001-initial-pause')
        draw(self.walk('a', 'pause'), a, '--parent', str(self.parent))
        for broken in ('{"flows": ', 'null', '{"flows": {}, "parent": 5}'):  # half written, or not a map's
            (a / 'flows.json').write_text(broken)

            draw_again(self.parent)

            self.assertEqual(saved(self.parent)['children'], [], broken)

    def test_a_parent_drawn_by_older_scripts_gets_its_digests_when_a_change_builds_on_it(self):
        (self.parent / 'digests.json').unlink()  # as a map drawn before digests
        a = self.map_of('001-initial-pause')

        draw(self.walk('a', 'pause'), a, '--parent', str(self.parent))

        self.assertEqual(sorted(digests(self.parent)['flows']), sorted(saved(self.parent)['flows']))

    def test_an_older_parent_that_can_t_be_read_gets_no_digests_and_stops_nothing(self):
        (self.parent / 'digests.json').unlink()
        (self.parent / 'flows.json').write_text('{"flows": ')  # half written

        map_digests.write_missing(self.parent)

        self.assertFalse((self.parent / 'digests.json').exists())

    def test_a_map_older_than_the_list_is_listed_at_its_next_draw(self):
        a = self.map_of('001-initial-pause')
        draw(self.walk('a', 'pause'), a, '--parent', str(self.parent))
        up = saved(self.parent)
        del up['children']
        (self.parent / 'flows.json').write_text(json.dumps(up))

        draw_again(a)

        self.assertEqual(saved(self.parent)['children'], ['../../001-initial-pause/android'])


class SavingAMap(ChangeMapTest):
    def test_a_save_that_fails_leaves_the_flows_as_they_were(self):
        before = saved(self.parent)

        with mock.patch('map_folder.os.replace', side_effect=OSError('disk full')), self.assertRaises(OSError):
            save(self.parent, {'flows': {}})

        self.assertEqual(saved(self.parent), before)
        self.assertEqual([file.name for file in self.parent.glob('flows.json*')], ['flows.json'])

    def test_a_save_leaves_only_flows_json_behind(self):
        save(self.parent, saved(self.parent))

        self.assertEqual([file.name for file in self.parent.glob('flows.json*')], ['flows.json'])


@unittest.skipUnless(importlib.util.find_spec('fcntl'), 'Windows has no such lock')
class OneDrawAtATime(ChangeMapTest):
    def test_a_draw_waits_while_another_script_writes_the_maps_beside_it(self):
        import fcntl
        with open(self.root / 'flow-map' / '.flow-map.lock', 'w') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)  # as a landing that is still running
            waiting = subprocess.Popen([sys.executable, '-I', str(SCRIPT), str(self.parent)], text=True,
                                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            self.addCleanup(waiting.stdout.close)
            self.assertEqual(waiting.stdout.readline(), 'Waiting for another draw of these maps to finish.\n')
            self.assertIsNone(waiting.poll())

        self.assertEqual(waiting.wait(timeout=30), 0)

    def test_a_draw_alone_does_not_wait(self):
        self.assertNotIn('Waiting', draw_again(self.parent))


    def test_a_map_outside_a_flow_map_folder_draws_without_a_lock(self):
        elsewhere = self.root / 'maps' / 'main' / 'android'
        elsewhere.mkdir(parents=True)

        with one_at_a_time(elsewhere):
            pass

        self.assertEqual(list(self.root.rglob('.flow-map.lock')), [])


class Digests(ChangeMapTest):
    def test_the_map_keeps_a_digest_of_each_picture_and_each_flow_s_fingerprint(self):
        kept = digests(self.parent)

        picture = 'screens/pause/01-screen.png'
        self.assertEqual(kept['files'][picture], hashlib.sha256(b'parent').hexdigest()[:16])
        self.assertEqual(kept['flows']['pause'], family.mark(self.parent, 'pause', load(self.parent)['flows']))
        self.assertEqual(sorted(kept['flows']), ['login', 'pause', 'player'])

    def test_each_drawn_page_is_listed_with_its_title_and_the_digests_of_its_markdown(self):
        drawn_page(self.parent, 'architecture', 'Architecture')
        write(self.parent, 'data-model', '# Data model\n')  # not drawn yet

        draw_again(self.parent)

        page = digests(self.parent)['pages']
        self.assertEqual(list(page), ['architecture'])
        source = hashlib.sha256(b'# Architecture\n').hexdigest()
        self.assertEqual(page['architecture'], {'title': 'Architecture', 'source': source, 'drawn': source})


class Snapshots(LandingTest):
    def test_the_first_landing_keeps_the_parent_s_map_before_it_and_after_it(self):
        self.walk_all()

        out = land(self.a, self.code)

        kept = saved(self.parent)['snapshots']
        self.assertEqual([snapshot['name'] for snapshot in kept],
                         ['after 001-initial-pause landed', 'before 001-initial-pause landed'])
        commit = self.short(self.code)
        self.assertEqual([snapshot['commits'] for snapshot in kept], [{'app-001-initial-pause': commit}, {}])
        after, before = (self.parent / snapshot['folder'] for snapshot in kept)
        self.assertEqual(self.walked(after), {'pause': 'a', 'player': 'a', 'login': 'a'})
        self.assertEqual(self.walked(before), {'pause': 'parent', 'player': 'parent', 'login': 'parent'})
        self.assertIn(f"Kept the parent's map as it is now, in {after}", out)

    def test_each_map_keeps_the_commits_it_was_drawn_on_for_the_log(self):
        self.walk_all()
        walked = saved(self.a)['log']
        land(self.a, self.code)

        after, before = saved(self.parent)['snapshots']
        commit = {'commit': self.short(self.code), 'subject': 'Work', 'author': 'Test'}
        self.assertEqual({name: {key: value[key] for key in commit} for name, value in walked.items()},
                         {'app-001-initial-pause': commit})
        self.assertEqual(after['log'], saved(self.parent)['log'])
        self.assertEqual(after['log']['app-001-initial-pause']['commit'], self.short(self.code))
        self.assertRegex(after['log']['app-001-initial-pause']['at'], r'^\d{4}-\d\d-\d\d \d\d:\d\d$')
        self.assertEqual(before['log'], {})  # the parent's map was never drawn on known code

    def test_a_snapshot_is_a_map_of_its_own_with_no_family(self):
        self.walk_all()
        land(self.a, self.code)

        snapshot = self.parent / saved(self.parent)['snapshots'][0]['folder']

        frozen = saved(snapshot)
        self.assertEqual(frozen['snapshot']['of'], '../..')
        for tie in ('parent', 'children', 'snapshots', 'own', 'gone'):
            self.assertNotIn(tie, frozen)
        self.assertTrue((snapshot / 'index.html').is_file())
        self.assertTrue((snapshot / 'digests.json').is_file())
        self.assertFalse((snapshot / 'landed').exists())

    def test_a_snapshot_keeps_its_pictures_when_the_map_is_walked_again(self):
        self.walk_all()
        land(self.a, self.code)
        snapshot = self.parent / saved(self.parent)['snapshots'][0]['folder']
        picture = snapshot / 'screens' / 'pause' / '01-screen.png'
        self.assertEqual(picture.stat().st_nlink, 2)  # shared with the map until a run replaces it

        draw(self.walk('later', 'pause'), self.parent)

        self.assertEqual(picture.read_text(), 'a')
        self.assertEqual(self.walked(self.parent)['pause'], 'later')

    def test_landing_a_change_that_changes_nothing_keeps_no_second_snapshot(self):
        self.walk_all()
        land(self.a, self.code)

        out = land(self.a, self.code)

        self.assertEqual(len(saved(self.parent)['snapshots']), 2)
        self.assertIn("The parent's map is the same as when it was last kept", out)

    def test_a_parent_drawn_by_older_scripts_is_drawn_again_before_its_first_snapshot(self):
        self.walk_all()
        (self.parent / 'digests.json').unlink()  # as a map drawn before digests
        (self.parent / 'index.html').write_text('an older page')

        land(self.a, self.code)

        before = self.parent / saved(self.parent)['snapshots'][1]['folder']
        self.assertTrue((before / 'digests.json').is_file())
        self.assertIn('id="compare"', (before / 'index.html').read_text())

    def test_a_snapshot_s_folder_is_one_name_inside_landed(self):
        self.assertTrue(snapshots.is_snapshot('landed/2026-12-07-101500-after-pause-landed'))
        for place in ('landed/..', 'landed/.', 'landed/a/b', '../landed/a', 'landed/'):
            self.assertFalse(snapshots.is_snapshot(place), place)

    def test_a_map_keeps_its_newest_snapshots_only(self):
        up = load(self.parent)
        for number in range(snapshots.KEEP + 2):
            snapshots.keep(self.parent, up, f'landing {number}', {}, {})

        kept = [snapshot['name'] for snapshot in up['snapshots']]
        self.assertEqual(kept, [f'landing {number}' for number in range(snapshots.KEEP + 1, 1, -1)])
        self.assertEqual(len(list((self.parent / 'landed').iterdir())), snapshots.KEEP)

    def short(self, checkout):
        import subprocess
        return subprocess.run(['git', '-C', str(checkout), 'rev-parse', '--short', 'HEAD'], capture_output=True,
                              text=True, check=True).stdout.strip()


class OtherChangesAfterALanding(LandingTest):
    def test_landing_draws_every_other_change_s_map_again_so_it_shows_what_landed(self):
        b = self.map_of('001-initial-player')
        draw(self.walk('b', 'player'), b, '--parent', str(self.parent))
        self.walk_all()

        out = land(self.a, self.code)

        self.assertEqual(self.walked(b), {'pause': 'a', 'player': 'b', 'login': 'a'})
        self.assertIn(f'Drawn again, since the map it builds on changed: {b}', out)
        self.assertIn("Changed on the parent's map since this change walked them: Player.", out)

    def test_a_map_that_builds_on_another_change_is_drawn_again_too(self):
        b, c = self.map_of('001-initial-player'), self.map_of('001-initial-player-volume')
        draw(self.walk('b', 'player'), b, '--parent', str(self.parent))
        draw(self.walk('c', 'login'), c, '--parent', str(b))
        self.walk_all()

        land(self.a, self.code)

        self.assertEqual(self.walked(c), {'pause': 'a', 'player': 'b', 'login': 'c'})

    def test_a_map_that_can_t_be_drawn_again_doesn_t_stop_the_others(self):
        b, c = self.map_of('001-initial-player'), self.map_of('001-initial-login')
        draw(self.walk('b', 'player'), b, '--parent', str(self.parent))
        draw(self.walk('c', 'login'), c, '--parent', str(self.parent))
        (b / 'pictures.json').unlink()
        (b / 'pictures.json').mkdir()  # writing pictures.json now fails with an OSError
        self.walk_all()

        out = land(self.a, self.code)

        self.assertIn("Couldn't draw it again", out)
        self.assertEqual(self.walked(c), {'pause': 'a', 'player': 'a', 'login': 'c'})

    def test_the_change_that_landed_is_not_drawn_again(self):
        self.walk_all()

        out = land(self.a, self.code)

        self.assertNotIn('Drawn again', out)


class WhatAChangesPageHolds(ChangeMapTest):
    def data(self, folder):
        page = (folder / 'index.html').read_text(encoding='utf-8')
        marker = '<script type="application/json" id="compare-data">'
        start = page.index(marker) + len(marker)
        return json.loads(page[start:page.index('</script>', start)])

    def test_a_change_s_page_holds_its_parent_s_flows_and_pages_for_when_it_is_published(self):
        drawn_page(self.parent, 'architecture', 'Architecture')
        draw_again(self.parent)
        a = self.map_of('001-initial-pause')

        draw(self.walk('a', 'pause'), a, '--parent', str(self.parent))

        held = self.data(a)
        self.assertEqual(held['parent']['label'], '001-initial')
        self.assertEqual(sorted(held['parent']['flows']), ['login', 'pause', 'player'])
        self.assertEqual(held['parent']['pages']['architecture']['html'], '<h1>Architecture</h1>\n')
        self.assertEqual(held['self']['label'], '001-initial-pause')
        self.assertEqual(held['self']['digests']['files']['screens/pause/01-screen.png'],
                         hashlib.sha256(b'a').hexdigest()[:16])

    def test_a_map_without_a_parent_holds_nothing_of_another_map(self):
        self.assertNotIn('id="compare-data"', (self.parent / 'index.html').read_text(encoding='utf-8'))

    def test_what_it_holds_cannot_end_its_script_early(self):
        write(self.parent, 'architecture', '# Architecture\n')
        draw_by_hand(self.parent, 'architecture', '</script><b>Architecture')
        draw_again(self.parent)
        a = self.map_of('001-initial-pause')

        draw(self.walk('a', 'pause'), a, '--parent', str(self.parent))

        page = (a / 'index.html').read_text(encoding='utf-8')
        marker = '<script type="application/json" id="compare-data">'
        held = page[page.index(marker) + len(marker):]
        self.assertNotIn('<', held[:held.index('</script>')])
        self.assertEqual(self.data(a)['parent']['pages']['architecture']['title'], '</script><b>Architecture')



@unittest.skipUnless(HAS_MARKDOWN, 'map_pages.py needs markdown-it-py')
class DiagramParts(ChangeMapTest):
    PARTS = {'kind': 'boxes', 'boxes': ['App', 'API'], 'arrows': [['App', 'API', False]]}

    def setUp(self):
        super().setUp()
        self.read = []
        write(self.parent, 'architecture', '# Architecture\n\n```mermaid\nflowchart TD\n    App --> API\n```\n')

    def reader(self, sources):
        self.read.append(sources)
        return [self.PARTS for _ in sources]

    def draw(self, read_parts):
        import map_pages
        return map_pages.draw_pages(self.parent, a_picture, read_parts)

    def test_the_boxes_and_arrows_of_each_diagram_are_kept_beside_its_picture(self):
        self.draw(self.reader)

        kept = json.loads((self.parent / 'pages' / 'architecture' / 'parts.json').read_text())
        picture = json.loads((self.parent / 'pages' / 'architecture' / 'page.json').read_text())['pictures'][0]
        self.assertEqual(kept, {picture.rsplit('/', 1)[1]: self.PARTS})
        self.assertEqual(self.read, [['flowchart TD\n    App --> API\n']])

    def test_a_diagram_that_did_not_change_is_not_read_again(self):
        self.draw(self.reader)

        self.draw(self.reader)

        self.assertEqual(len(self.read), 1)

    def test_when_the_parts_cannot_be_read_the_page_is_still_drawn_and_the_report_says_so(self):
        notes = self.draw(lambda sources: 'Chrome for Testing was not found (no browser.sh)')

        self.assertIn("pages/architecture.md: the boxes and arrows of its diagrams can't be read: Chrome for Testing "
                      'was not found (no browser.sh). A comparison of two maps shows their pictures only.', notes)
        self.assertTrue((self.parent / 'pages' / 'architecture' / 'page.html').is_file())
        self.assertFalse((self.parent / 'pages' / 'architecture' / 'parts.json').exists())


if __name__ == '__main__':
    unittest.main()
