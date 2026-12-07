"""The requests that a step sent while it ran, as its flow.json records them, and what they show on the calls.

A platform's recorder writes them, such as the web recorder from the browser's own traffic, and so can a test that
calls an API itself. Each is one request and its answer, without a header:

  {"method": "PUT", "url": "/api/v1/classes/42/title", "status": 200, "sent": "{\\"title\\": \\"Morning yoga\\"}"}

On the calls, a request lands on the call into the operation that it matches, such as `PUT /classes/{id}/title`.
"""
import json
import re

METHODS = ('GET', 'HEAD', 'POST', 'PUT', 'PATCH', 'DELETE', 'OPTIONS')
OPERATION = re.compile(r'^(%s) (/\S*)$' % '|'.join(METHODS))
SECRET = re.compile(r'pass(word|code|phrase)?|secret|token|api[-_]?key|private[-_]?key|auth|cookie|session|csrf'
                    r'|credential|bearer|signature', re.I)
SECRET_WORDS = {'pin', 'pwd', 'jwt', 'otp', 'cvv', 'cvc', 'ssn', 'key'}  # these count only as a word of their own
WORDS = re.compile(r'[A-Z]?[a-z0-9]+|[A-Z]+(?![a-z])')  # the words of a name, such as user and Pin in userPin
INLINE = re.compile(r'([\w-]+)(\s*[:=]\s*)("[^"]*"|\'[^\']*\'|[^\s,&)}\]]+)')  # a name and its value, in a text
TOKEN = re.compile(r'\beyJ[\w-]+\.[\w-]+\.[\w-]+')  # a JSON web token
BEARER = re.compile(r'(\bbearer\s+)\S+', re.I)
PATH_TOKEN = re.compile(r'(?=.*[A-Za-z])(?=.*\d)[\w-]{20,}')  # a long piece of letters and digits, such as a token
PLACEHOLDER = re.compile(r'(\{[^}/]*\})')  # a piece of a path that stands for any value, such as {id}
NUMBER = re.compile(r'"\\u0000([^"]*)"')  # a number, as it was sent, inside its marker
HIDDEN = '****'
LONGEST = 1000  # the most characters of a body that is kept


def requests_of(step):
    """The step's requests, in the order it sent them, as far as each names its method and its address.

    Each keeps only its method, its path without the query and with each piece that may be secret hidden, its
    status, or why it failed, and its bodies, masked. So the map's own files never hold more of a request than its
    page shows.
    """
    found = step.get('requests')
    requests = [kept(request) for request in found if well_formed(request)] if isinstance(found, list) else []
    return {'requests': requests} if requests else {}


def well_formed(request):
    return (isinstance(request, dict) and request.get('method') in METHODS
            and isinstance(request.get('url'), str) and request['url'].startswith('/'))


def kept(request):
    status = request.get('status')
    failed = ' '.join(str(request.get('failed') or '').split())[:200]
    bodies = {key: masked(request.get(key)) for key in ('sent', 'answer')}
    return {'method': request['method'], 'url': hidden_path(request['url'].split('?')[0].split('#')[0]),
            **({'status': status} if isinstance(status, int) else {}),
            **({'failed': failed} if failed else {}),
            **{key: body for key, body in bodies.items() if body}}


def hidden_path(path):
    """A path with each piece that may be secret hidden: a long token, a piece with a digit after a secret name,
    such as `/password-reset/<code>`, and a secret path parameter, such as `;jsessionid=…`."""
    pieces = path.split('/')
    return '/'.join(HIDDEN if PATH_TOKEN.fullmatch(piece) or (place and is_secret(pieces[place - 1])
                                                               and any(sign.isdigit() for sign in piece))
                    else hidden_in(piece) for place, piece in enumerate(pieces))


def lands_on(request, operation):
    """Whether a request is a call of the operation that a part names, such as `GET /classes/{id}/audio`.

    The request's path may start with more, such as `/api/v1`, and a slash at the end of either doesn't count.
    """
    named = OPERATION.match(operation)
    if not named or named[1] != request['method']:
        return False
    path, template = request['url'].rstrip('/'), named[2].rstrip('/')
    if not template:
        return not path
    pattern = ''.join('[^/]+' if piece.startswith('{') else re.escape(piece)
                      for piece in PLACEHOLDER.split(template))
    return re.fullmatch(f'(?:/.*)?{pattern}', path) is not None


def specific(operation):
    """How much of its path an operation names: its pieces, then its fixed letters.

    So `GET /teachers/{id}/classes/{id}` names more than `GET /classes/{id}`, and `GET /classes/mine` more than
    `GET /classes/{id}`.
    """
    template = OPERATION.match(operation)[2].rstrip('/')
    return template.count('/'), len(PLACEHOLDER.sub('', template))


def shown(request):
    """What the call carried, on one line: the request, and after the arrow, its status and its answer, or why it
    failed."""
    there = ' '.join(piece for piece in (request['method'], request['url'], masked(request.get('sent'))) if piece)
    if request.get('failed'):
        return f'{there} → failed: {request["failed"]}'
    back = ' '.join(str(piece) for piece in (request.get('status'), masked(request.get('answer'))) if piece)
    return f'{there} → {back}' if back else there


def masked(body):
    """A body with each secret in it hidden, and cut to its length.

    In a JSON body, the value under a name that sounds secret, such as a password, is hidden at any depth, and every
    number stays as it was sent. In any text, a token is hidden, and so is the value after a secret name, such as
    `password=x` in a form. The recorder masks a body before writing it. This masks it again, so a body that it
    missed is masked too.
    """
    if not isinstance(body, str) or not body.strip():
        return ''
    try:
        exact = {'parse_int': as_sent, 'parse_float': as_sent, 'parse_constant': as_sent}
        text = NUMBER.sub(r'\1', json.dumps(hidden(json.loads(body, **exact)), ensure_ascii=False, separators=(',', ':')))
    except ValueError:
        text = hidden_in(' '.join(body.split()))
    return text if len(text) <= LONGEST else text[:LONGEST] + '…'


def as_sent(number):
    """A number in its marker, so it is written back as it was sent, such as 1.10, or an ID too long for a float."""
    return '\x00' + number


def is_secret(name):
    return bool(SECRET.search(name)) or any(word.lower() in SECRET_WORDS for word in WORDS.findall(name))


def hidden_in(text):
    """A text with the secrets inside it hidden: a token, and the value after a secret name, such as `password=x`."""
    text = BEARER.sub(r'\1' + HIDDEN, TOKEN.sub(HIDDEN, text))
    return INLINE.sub(lambda named: named[1] + named[2] + HIDDEN if is_secret(named[1]) else named[0], text)


def hidden(value):
    if isinstance(value, dict):
        return {key: HIDDEN if is_secret(key) else hidden(inner) for key, inner in value.items()}
    if isinstance(value, list):
        return [hidden(inner) for inner in value]
    return hidden_in(value) if isinstance(value, str) else value
