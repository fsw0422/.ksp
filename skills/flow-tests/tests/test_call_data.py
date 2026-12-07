"""Tests of what the calls carry: the requests that a run recorded, and the data that a calls file gives a call."""
import html
import json
import re
import sys
import unittest
from types import SimpleNamespace

from test_calls import CallsTest, calls
from test_flow_map import SCRIPT, draw, walk

sys.path.insert(0, str(SCRIPT.parent))

from calls_data import landing  # noqa: E402
from seen_requests import LONGEST, lands_on, masked, requests_of, shown  # noqa: E402

CARRIED = re.compile(r'data-screen="(\d+)" data-chains="[^"]*" data-carried="([^"]*)"')
PUT_TITLE = {'method': 'PUT', 'url': '/api/v1/classes/42/title?draft=1', 'status': 200,
             'sent': '{"title": "Morning yoga"}', 'answer': '{"id": 42, "title": "Morning yoga"}',
             'headers': {'Cookie': 'a made-up cookie'}}
PUT_TITLE_SHOWN = 'PUT /api/v1/classes/42/title {"title":"Morning yoga"} → 200 {"id":42,"title":"Morning yoga"}'
SIGN_IN = {'method': 'POST', 'url': '/api/v1/sessions', 'status': 201,
           'sent': '{"email": "ada@example.com", "password": "a made-up password"}',
           'answer': '{"accessToken": "a made-up token", "name": "Ada"}'}


def carried_on(page):
    """What each screen's calls carry, by the screen's number."""
    return {int(screen): json.loads(html.unescape(data)) for screen, data in CARRIED.findall(page)}


class Masking(unittest.TestCase):
    def test_a_secret_is_hidden_at_any_depth_of_a_json_body(self):
        body = '{"user": "ada", "password": "made-up", "session": {"id": 7}, "items": [{"apiKey": "made-up"}]}'

        self.assertEqual(masked(body),
                         '{"user":"ada","password":"****","session":"****","items":[{"apiKey":"****"}]}')

    def test_a_form_body_is_masked_field_by_field(self):
        self.assertEqual(masked('user=ada&password=made-up&code=12'), 'user=ada&password=****&code=12')

    def test_a_long_body_is_cut(self):
        self.assertEqual(masked('x' * (LONGEST + 5)), 'x' * LONGEST + '…')

    def test_a_body_that_is_no_text_is_none(self):
        self.assertEqual([masked(None), masked({'password': 'made-up'}), masked('  ')], ['', '', ''])

    def test_short_secret_names_are_hidden_only_as_words_of_their_own(self):
        body = '{"pin":"1234","userPin":"9","pwd":"x","jwt":"y","credentials":"z","shipping":"post","footprint":2}'

        self.assertEqual(masked(body), '{"pin":"****","userPin":"****","pwd":"****","jwt":"****","credentials":"****",'
                                       '"shipping":"post","footprint":2}')

    def test_a_secret_inside_a_text_is_hidden(self):
        query = json.dumps({'query': 'mutation{signIn(email:"ada@example.com",password:"hunter2")}',
                            'note': 'Bearer abc.def', 'value': 'eyJhbGciOi.eyJzdWIiOi.c2lnbmF0dXJl'})

        self.assertEqual(masked(query), '{"query":"mutation{signIn(email:\\"ada@example.com\\",password:****)}",'
                                        '"note":"Bearer ****","value":"****"}')

    def test_a_number_stays_as_it_was_sent(self):
        body = '{"id": 3458764512345678901, "price": 1.10, "rate": 1e2, "note": "1.10", "pin": 1234}'

        self.assertEqual(masked(body), '{"id":3458764512345678901,"price":1.10,"rate":1e2,"note":"1.10","pin":"****"}')


class KeepingRequests(unittest.TestCase):
    def test_a_request_keeps_its_method_its_path_its_status_and_its_masked_bodies_and_nothing_else(self):
        self.assertEqual(requests_of({'requests': [PUT_TITLE, SIGN_IN]}), {'requests': [
            {'method': 'PUT', 'url': '/api/v1/classes/42/title', 'status': 200,
             'sent': '{"title":"Morning yoga"}', 'answer': '{"id":42,"title":"Morning yoga"}'},
            {'method': 'POST', 'url': '/api/v1/sessions', 'status': 201,
             'sent': '{"email":"ada@example.com","password":"****"}', 'answer': '{"accessToken":"****","name":"Ada"}'}]})

    def test_a_request_without_a_known_method_or_a_path_is_left_out(self):
        found = [{'method': 'FETCH', 'url': '/a'}, {'method': 'GET', 'url': 'https://example.com/a'}, 'GET /a',
                 {'method': 'GET', 'url': '/a#top', 'status': 'ok'}]

        self.assertEqual(requests_of({'requests': found}), {'requests': [{'method': 'GET', 'url': '/a'}]})

    def test_requests_that_are_no_list_are_none(self):
        self.assertEqual([requests_of({'requests': 5}), requests_of({'requests': 'GET /a'}), requests_of({})],
                         [{}, {}, {}])

    def test_a_path_keeps_no_piece_that_may_be_secret(self):
        paths = ['/api/password-reset/9f8c2a71e1', '/app/data;jsessionid=ABC123', '/invites/a1b2c3d4e5f6a7b8c9d0e1f2',
                 '/api/sessions/7', '/auth/callback', '/classes/42']

        self.assertEqual([request['url'] for request in requests_of({'requests': [
            {'method': 'GET', 'url': path} for path in paths]})['requests']],
            ['/api/password-reset/****', '/app/data;jsessionid=****', '/invites/****', '/api/sessions/****',
             '/auth/callback', '/classes/42'])

    def test_a_request_that_failed_says_why(self):
        failed = {'method': 'POST', 'url': '/classes', 'sent': '{"title": "Yoga"}', 'failed': 'net::ERR_ABORTED'}

        kept_one = requests_of({'requests': [failed]})['requests'][0]
        self.assertEqual((kept_one['failed'], shown(kept_one)),
                         ('net::ERR_ABORTED', 'POST /classes {"title":"Yoga"} → failed: net::ERR_ABORTED'))

    def test_a_request_shows_on_one_line_with_its_answer_after_the_arrow(self):
        self.assertEqual(shown(requests_of({'requests': [PUT_TITLE]})['requests'][0]), PUT_TITLE_SHOWN)
        self.assertEqual(shown({'method': 'GET', 'url': '/me'}), 'GET /me')


class LandingOnAnOperation(unittest.TestCase):
    def test_a_request_lands_on_the_operation_of_its_method_and_its_path(self):
        request = {'method': 'PUT', 'url': '/api/v1/classes/42/title'}

        self.assertTrue(lands_on(request, 'PUT /classes/{id}/title'))
        self.assertTrue(lands_on(request, 'PUT /api/v1/classes/{id}/title'))
        self.assertTrue(lands_on(request, 'PUT /classes/{id}/title/'))
        self.assertTrue(lands_on({**request, 'url': '/api/v1/classes/42/title/'}, 'PUT /classes/{id}/title'))

    def test_a_request_lands_on_no_operation_of_another_method_or_another_path(self):
        request = {'method': 'PUT', 'url': '/api/v1/classes/42/title'}

        self.assertFalse(lands_on(request, 'GET /classes/{id}/title'))
        self.assertFalse(lands_on(request, 'PUT /classes/{id}'))
        self.assertFalse(lands_on(request, 'PUT /classes/{id}/title/history'))
        self.assertFalse(lands_on(request, 'saveTitle'))
        self.assertFalse(lands_on(request, 'PUT /'))

    def test_a_request_that_matches_more_operations_lands_only_on_the_one_that_names_most_of_its_path(self):
        names = ['loadClass', 'GET /{id}', 'GET /classes/{id}', 'GET /teachers/{id}/classes/{id}', 'GET /classes/mine']
        part = {name: SimpleNamespace(name=name) for name in names}
        step_calls = [(part['loadClass'], part[name]) for name in names[1:]]

        def landed(url):
            return [callee.name for _, callee in landing(step_calls, {'method': 'GET', 'url': url})]

        self.assertEqual(landed('/api/teachers/3/classes/42'), ['GET /teachers/{id}/classes/{id}'])
        self.assertEqual(landed('/classes/mine'), ['GET /classes/mine'])
        self.assertEqual(landed('/classes/42'), ['GET /classes/{id}'])

    def test_a_request_lands_on_the_call_out_of_its_operation_where_the_calls_start_there_as_an_api_s_do(self):
        part = {name: SimpleNamespace(name=name)
                for name in ('GET /schools/{id}/classes', 'SchoolController.classes', 'ClassStore.list')}
        step_calls = [(part['GET /schools/{id}/classes'], part['SchoolController.classes']),
                      (part['SchoolController.classes'], part['ClassStore.list'])]

        self.assertEqual(landing(step_calls, {'method': 'GET', 'url': '/api/v1/schools/7/classes'}), [step_calls[0]])


class WhatACallCarries(CallsTest):
    PARTS = {'Title screen': 'frontend', 'saveTitle': 'frontend', 'PUT /classes/{id}/title': 'contract',
             'ClassService.rename': 'backend'}
    CHAIN = 'Title screen > saveTitle > PUT /classes/{id}/title > ClassService.rename'

    def rename(self, requests=(), data=None, welcome=()):
        """Rename a Class walks Welcome, screen 0, which sent `welcome`, then Title, screen 1, which sent `requests`.

        Its calls are Title screen → saveTitle, wire 0, saveTitle → PUT, wire 1, and PUT → ClassService.rename,
        wire 2. `data` is what the calls file says Title's calls carry.
        """
        steps = [{'name': 'Welcome', 'picture': '01-welcome.png', 'requests': list(welcome)},
                 {'name': 'Title', 'picture': '02-title.png', 'requests': list(requests)}]
        walk(self.pictures, 'test-rename', ['welcome', 'title'], told={'title': 'Rename a Class', 'steps': steps})
        file = calls(self.map, 'test-rename', self.PARTS, {'Title': [self.CHAIN]})
        if data is not None:
            told = json.loads(file.read_text(encoding='utf-8'))
            told['steps'][0]['data'] = data
            file.write_text(json.dumps(told), encoding='utf-8')
        return draw(self.pictures, self.map)

    def test_a_recorded_request_lands_on_the_call_into_its_operation(self):
        self.rename([PUT_TITLE])

        labels = [{'wire': 1, 'from': 'saveTitle', 'to': 'PUT /classes/{id}/title', 'kind': 'seen',
                   'values': [PUT_TITLE_SHOWN]}]
        self.assertEqual(carried_on(self.page()), {1: {'0': labels, 'all': labels}})
        self.assertIn('getPointAtLength', self.page())

    def test_the_map_keeps_no_secret_no_header_and_no_query_of_a_request(self):
        self.rename([PUT_TITLE, SIGN_IN])

        kept = (self.map / 'flows.json').read_text(encoding='utf-8')
        for secret in ('a made-up password', 'a made-up token', 'a made-up cookie', 'draft=1'):
            self.assertNotIn(secret, kept)
            self.assertNotIn(secret, self.page())
        self.assertEqual(json.loads(kept)['flows']['test-rename']['steps'][1]['requests'][0]['url'],
                         '/api/v1/classes/42/title')

    def test_a_calls_file_gives_the_shape_of_what_a_call_carries(self):
        self.rename(data=[{'from': 'Title screen', 'to': 'saveTitle', 'shape': 'the new title,\n  a text'}])

        self.assertEqual(carried_on(self.page())[1]['0'], [
            {'wire': 0, 'from': 'Title screen', 'to': 'saveTitle', 'kind': 'shape',
             'values': ['the new title, a text']}])

    def test_a_trace_of_a_call_shows_as_seen_and_masked(self):
        self.rename(data=[{'from': 'PUT /classes/{id}/title', 'to': 'ClassService.rename',
                           'seen': '{"id": 42, "title": "Morning yoga", "token": "made-up"}'}])

        self.assertEqual(carried_on(self.page())[1]['0'], [
            {'wire': 2, 'from': 'PUT /classes/{id}/title', 'to': 'ClassService.rename', 'kind': 'seen',
             'values': ['{"id":42,"title":"Morning yoga","token":"****"}']}])

    def test_what_was_seen_wins_over_a_shape_on_the_same_call(self):
        self.rename([PUT_TITLE], data=[{'from': 'saveTitle', 'to': 'PUT /classes/{id}/title', 'shape': '{title}'}])

        self.assertEqual([(label['kind'], label['values']) for label in carried_on(self.page())[1]['0']],
                         [('seen', [PUT_TITLE_SHOWN])])

    def test_a_call_shows_three_values_once_each_and_counts_the_rest(self):
        renames = [{'method': 'PUT', 'url': '/classes/42/title', 'sent': json.dumps({'title': f'Title {number}'})}
                   for number in (1, 1, 2, 3, 4, 5)]

        self.rename(renames)

        label = carried_on(self.page())[1]['0'][0]
        self.assertEqual((label['values'], label['more']), ([
            'PUT /classes/42/title {"title":"Title 1"}', 'PUT /classes/42/title {"title":"Title 2"}',
            'PUT /classes/42/title {"title":"Title 3"}'], 2))

    def test_a_screen_that_flows_share_shows_their_values_together_and_counts_each_once(self):
        for name, numbers in (('test-rename', range(1, 6)), ('test-retitle', range(4, 9))):
            renames = [{'method': 'PUT', 'url': '/classes/42/title', 'sent': json.dumps({'title': f'Title {number}'})}
                       for number in numbers]
            steps = [{'name': 'Welcome', 'picture': '01-welcome.png'},
                     {'name': 'Title', 'picture': '02-title.png', 'requests': renames}]
            walk(self.pictures, name, ['welcome', 'title'], told={'title': name, 'steps': steps})
            calls(self.map, name, self.PARTS, {'Title': [self.CHAIN]})

        draw(self.pictures, self.map)

        title = carried_on(self.page())[1]
        self.assertEqual({flow: (labels[0]['values'][0], labels[0]['more']) for flow, labels in title.items()}, {
            '0': ('PUT /classes/42/title {"title":"Title 1"}', 2), '1': ('PUT /classes/42/title {"title":"Title 4"}', 2),
            'all': ('PUT /classes/42/title {"title":"Title 1"}', 5)})

    def test_the_report_says_what_the_calls_carry_and_how_many_requests_land_on_a_call(self):
        out = self.rename([PUT_TITLE, {'method': 'POST', 'url': '/telemetry'}],
                          data=[{'from': 'Title screen', 'to': 'saveTitle', 'shape': 'the new title'}])

        self.assertEqual(self.calls_lines(out)[1], 'Data: 1 call shows what was seen, and 1 their shape. '
                                                   '1 of the 2 requests that the flows with calls recorded lands on a call.')

    def test_the_report_counts_the_requests_of_a_step_without_calls_too(self):
        out = self.rename([PUT_TITLE], welcome=[{'method': 'GET', 'url': '/api/v1/me', 'status': 200}])

        self.assertEqual(self.calls_lines(out)[1], 'Data: 1 call shows what was seen, and 0 their shape. '
                                                   '1 of the 2 requests that the flows with calls recorded lands on a call.')

    def test_data_on_a_call_that_the_step_has_not_is_named_in_the_report(self):
        out = self.rename(data=[{'from': 'saveTitle', 'to': 'ClassService.rename', 'shape': 'the new title'}])

        self.assertIn('calls/test-rename.json: "Title" says what "saveTitle" sends to "ClassService.rename", '
                      'but none of its chains has that call.', self.calls_lines(out))
        self.assertNotIn('data-carried', self.page())

    def test_data_with_both_kinds_leaves_its_file_out(self):
        out = self.rename(data=[{'from': 'Title screen', 'to': 'saveTitle', 'seen': 'a', 'shape': 'b'}])

        self.assertIn('calls/test-rename.json can\'t be read: the "data" of "Title" must be a list, each with its '
                      '"from" and its "to", and with "seen" or "shape".', self.calls_lines(out))

    def test_calls_that_carry_nothing_give_the_page_and_the_report_nothing_of_it(self):
        out = self.rename()

        self.assertNotIn('data-carried', self.page())
        self.assertFalse([line for line in self.calls_lines(out) if line.startswith('Data: ')])


if __name__ == '__main__':
    unittest.main()
