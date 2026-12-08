import html
import json
import re
import subprocess
import sys
import unittest
import unittest.mock

from test_calls import calls
from test_flow_map import SCRIPT, FlowMapTest, draw, walk

sys.path.insert(0, str(SCRIPT.parent))

import code_links  # noqa: E402

CONTROLLER = '''import { Controller, Get } from '@nestjs/common';

@Controller('api/v1/users')
export class UserController {
  constructor(private readonly users: UserService) {}

  @Get(':userId/settings')
  settings() {}

  @Get(':userId')
  read() {
    return this.users.read();
  }
}
'''
SERVICE = '''export class UserService {
  // read() is called by the controller
  async read(): Promise<User> {
    return load();
  }
}
'''
SCREEN = '''import { View } from 'react-native';

export default function HomeRoute() {
  return <View />;
}
'''
PARTS = {'Home screen': ['frontend', 'frontend/app/home.tsx'],
         'GET /api/v1/users/{userId}': ['contract', 'backend/src/UserController.ts'],
         'UserService.read': ['backend', 'backend/src/UserService.ts'],
         'Users table': 'database'}
CHAIN = {'Home': ['Home screen > GET /api/v1/users/{userId} > UserService.read > Users table']}


def git(folder, *command):
    return subprocess.run(['git', '-C', str(folder), *command], capture_output=True, text=True, check=True).stdout.strip()


def repository(folder, files):
    folder.mkdir(parents=True)
    git(folder, 'init', '-q', '-b', 'main')
    commit(folder, files)
    return folder


def commit(folder, files):
    for name, text in files.items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text(text, encoding='utf-8')
    git(folder, 'add', '-A')
    git(folder, '-c', 'user.name=t', '-c', 'user.email=t@example.com', 'commit', '-q', '-m', 'files')
    return git(folder, 'rev-parse', 'HEAD')


def places(page):
    """Each part's place in the code, by the part's name."""
    found = {}
    for attributes, name in re.findall(r'<div class="part" ([^>]*)><span>(.*?)</span></div>', page):
        if code := re.search(r'data-code="([^"]*)"', attributes):
            found[html.unescape(name.replace('<wbr>', ''))] = json.loads(html.unescape(code[1]))
    return found


class WhatToLookFor(unittest.TestCase):
    def first(self, name, text):
        lines = text.splitlines()
        for wanted in code_links.looks_for(name):
            if found := next((number for number, line in enumerate(lines, 1) if wanted.search(line)), None):
                return found
        return 1

    def test_a_route_is_its_decorator_with_as_much_of_the_path_as_it_names(self):
        self.assertEqual(self.first('GET /api/v1/users/{userId}', CONTROLLER), 10)

    def test_a_method_is_where_it_is_defined_not_where_its_name_first_shows(self):
        self.assertEqual(self.first('UserService.read', SERVICE), 3)

    def test_a_screen_is_its_default_export(self):
        self.assertEqual(self.first('Home screen', SCREEN), 3)

    def test_a_name_that_shows_nowhere_is_the_first_line(self):
        self.assertEqual(self.first('UserService.gone', SERVICE), 1)


class EditorLinks(unittest.TestCase):
    def places(self, server):
        with unittest.mock.patch.object(code_links, 'listening', return_value=server):
            return code_links.Places()

    def test_they_go_through_the_editor_links_server_where_it_listens(self):
        self.assertEqual(self.places(True).links('/w/a.ts', 7), [
            ['VS Code', 'http://127.0.0.1:8770/vscode/w/a.ts:7'], ['IDEA', 'http://127.0.0.1:8770/idea/w/a.ts:7']])

    def test_otherwise_they_are_the_editors_own(self):
        self.assertEqual(self.places(False).links('/w/a.ts', 7), [
            ['VS Code', 'vscode://file/w/a.ts:7'], ['IDEA', 'idea://open?file=/w/a.ts&line=7']])


class APartsPlace(FlowMapTest):
    def setUp(self):
        super().setUp()
        root = self.map.parent
        self.backend = repository(root / 'shop-backend', {'src/UserController.ts': CONTROLLER, 'src/UserService.ts': SERVICE})
        self.frontend = repository(root / 'shop-frontend', {'app/home.tsx': SCREEN})
        walk(self.pictures, 'test-sign-in', ['welcome', 'home'])

    def draw_with_code(self, folder=None, *options):
        calls(folder or self.map, 'test-sign-in', PARTS, CHAIN)
        return draw(self.pictures, folder or self.map, *options, '--code', str(self.backend),
                    '--code', str(self.frontend))

    def test_each_part_with_a_file_opens_in_the_checkout_that_was_walked_at_its_line(self):
        self.draw_with_code()

        found = places(self.page())
        self.assertEqual({name: place['file'] for name, place in found.items()}, {
            'Home screen': 'frontend/app/home.tsx:3', 'GET /api/v1/users/{userId}': 'backend/src/UserController.ts:10',
            'UserService.read': 'backend/src/UserService.ts:3'})
        self.assertTrue(found['UserService.read']['links'][0][1].endswith(f'{self.backend}/src/UserService.ts:3'))
        self.assertEqual(found['UserService.read']['commit'], git(self.backend, 'rev-parse', '--short=7', 'HEAD'))
        self.assertNotIn('moved', found['UserService.read'])

    def test_the_map_remembers_the_checkouts_so_a_draw_without_a_run_keeps_the_links(self):
        self.draw_with_code()
        commit(self.backend, {'src/UserService.ts': '\n\n' + SERVICE})

        draw(self.map, '--title', 'Shop')

        place = places(self.page())['UserService.read']
        self.assertEqual(place['file'], 'backend/src/UserService.ts:3')  # the line in the commit that was walked
        self.assertEqual(place['moved'], git(self.backend, 'rev-parse', '--short=7', 'HEAD'))

    def test_without_code_a_part_shows_its_file_as_its_title(self):
        calls(self.map, 'test-sign-in', PARTS, CHAIN)

        draw(self.pictures, self.map)

        self.assertEqual(places(self.page()), {})
        self.assertIn('title="backend/src/UserService.ts"', self.page())

    def test_a_flow_from_the_parent_opens_in_the_parents_checkout(self):
        self.draw_with_code()
        child = self.map.parent / 'change-map'

        draw(child, '--parent', str(self.map))

        self.assertTrue(places((child / 'index.html').read_text(encoding='utf-8'))['UserService.read']['links'][0][1]
                        .endswith(f'{self.backend}/src/UserService.ts:3'))

    def test_a_landed_flow_opens_in_the_parents_checkout_once_the_change_is_merged(self):
        self.draw_with_code()
        change = self.map.parent / 'shop-backend-change'
        git(self.backend, 'worktree', 'add', '-q', '-b', 'change', str(change))
        commit(change, {'src/UserService.ts': '\n' + SERVICE})
        child = self.map.parent / 'change-map'
        draw(child, '--parent', str(self.map))
        calls(child, 'test-sign-in', PARTS, CHAIN)
        draw(self.pictures, child, '--code', str(change), '--code', str(self.frontend))
        self.assertTrue(places((child / 'index.html').read_text(encoding='utf-8'))['UserService.read']['links'][0][1]
                        .endswith(f'{change}/src/UserService.ts:4'))
        git(self.backend, 'merge', '-q', '--ff-only', 'change')

        draw(child, '--land', '--code', str(self.backend), '--code', str(self.frontend))

        self.assertTrue(places(self.page())['UserService.read']['links'][0][1]
                        .endswith(f'{self.backend}/src/UserService.ts:4'))


if __name__ == '__main__':
    unittest.main()
