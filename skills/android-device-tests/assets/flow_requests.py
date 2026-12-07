"""The requests that the app sends to the backend while a flow runs, kept for the step that they bring up.

The flow-tests skill draws them on the calls under the flow map, as what really went through each call. A recording
proxy between the app and the backend writes each request on a line of a file, masked: `request_proxy_addon.py`.
The flow's pictures take them from that file, step by step, with `RequestLog`.

Each keeps its method, its path, its status or why it failed, and its text bodies, masked the way the web
recorder's `flow-requests.ts` masks them: no header, no query, and a secret value as `****`. This file needs only
Python's own library, since the proxy loads it too.
"""

import json
import math
import re
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from dataclasses import field
from pathlib import Path

SECRET = re.compile(
    r"pass(word|code|phrase)?|secret|token|api[-_]?key|private[-_]?key|auth|cookie|session|csrf|credential|bearer|signature",
    re.I,
)
SECRET_WORDS = {"pin", "pwd", "jwt", "otp", "cvv", "cvc", "ssn", "key"}  # these count only as a word of their own
WORDS = re.compile(r"[A-Z]?[a-z0-9]+|[A-Z]+(?![a-z])")  # the words of a name, such as user and Pin in userPin
INLINE = re.compile(r"""([\w-]+)(\s*[:=]\s*)("[^"]*"|'[^']*'|[^\s,&)}\]]+)""")  # a name and its value, in a text
TOKEN = re.compile(r"\beyJ[\w-]+\.[\w-]+\.[\w-]+")  # a JSON web token
BEARER = re.compile(r"(\bbearer\s+)\S+", re.I)
PATH_TOKEN = re.compile(r"(?=.*[A-Za-z])(?=.*\d)[\w-]{20,}")  # a long piece of letters and digits, such as a token
NUMBER = re.compile(r'"\\u0000([^"]*)"')  # a number, as it was sent, inside its marker
TEXT_BODY = re.compile(r"json|text|x-www-form-urlencoded", re.I)
HIDDEN = "****"
LONGEST = 1000  # the most characters of a body that is kept
MOST_READ = 1_000_000  # a larger answer isn't read, so a picture or an audio file costs nothing


def is_secret(name: str) -> bool:
    """Whether a name sounds secret. A short one, such as pin, counts only as a word of its own, as in userPin."""
    return bool(SECRET.search(name)) or any(word.lower() in SECRET_WORDS for word in WORDS.findall(name))


def hidden_in(text: str) -> str:
    """A text with each token hidden, and the value after a secret name, such as password=x in a form."""
    text = BEARER.sub(rf"\1{HIDDEN}", TOKEN.sub(HIDDEN, text))
    return INLINE.sub(lambda found: f"{found[1]}{found[2]}{HIDDEN}" if is_secret(found[1]) else found[0], text)


def hidden(value: object) -> object:
    if isinstance(value, str):
        return hidden_in(value)
    if isinstance(value, list):
        return [hidden(inner) for inner in value]
    if isinstance(value, dict):
        return {key: HIDDEN if is_secret(key) else hidden(inner) for key, inner in value.items()}
    return value


def marked(number: str) -> str:
    """A number, kept as the text it was sent as, inside a marker while the body is data."""
    return f"\u0000{number}"


def masked(body: str | None) -> str:
    """A body as it's kept: in JSON, the value under a secret name hidden at any depth, and every number as it was
    sent. In any other text, each token, and the value after a secret name. Cut after LONGEST characters."""
    if not body or not body.strip():
        return ""
    try:
        data = json.loads(body, parse_int=marked, parse_float=marked, parse_constant=marked)
        text = NUMBER.sub(r"\1", json.dumps(hidden(data), separators=(",", ":"), ensure_ascii=False))
    except ValueError:
        text = hidden_in(" ".join(body.split()))
    return text if len(text) <= LONGEST else f"{text[:LONGEST]}…"


def hidden_path(address: str) -> str:
    """The path alone, without its query, with each piece that may be secret hidden: a long token, a piece with a
    digit after a secret name, such as /password-reset/<code>, and a secret path parameter, such as ;jsessionid=…"""
    pieces = address.split("?")[0].split("#")[0].split("/")
    return "/".join(
        HIDDEN
        if PATH_TOKEN.fullmatch(piece) or (place and is_secret(pieces[place - 1]) and any(sign.isdigit() for sign in piece))
        else hidden_in(piece)
        for place, piece in enumerate(pieces)
    )


def is_text(content_type: str | None) -> bool:
    return bool(content_type and TEXT_BODY.search(content_type))


def kept_request(
    method: str,
    address: str,
    status: int | None = None,
    failed: str | None = None,
    sent: str | None = None,
    answer: str | None = None,
) -> dict:
    """A request as a step keeps it: its method, its path, its status or why it failed, and its bodies, masked."""
    bodies = {"sent": masked(sent), "answer": masked(answer)}
    reason = " ".join((failed or "").split())[:200]
    return {
        "method": method,
        "url": hidden_path(address),
        **({"status": status} if status is not None else {}),
        **({"failed": reason} if reason else {}),
        **{key: body for key, body in bodies.items() if body},
    }


@dataclass
class RequestLog:
    """The requests that the recording proxy wrote, handed to each step in turn.

    A request goes to the first step whose picture is taken after it ended, in the order the app sent them. One that
    hasn't ended yet, such as a long poll, goes to a later step, or to none. A request that started while a secret
    was typed keeps no body.
    """

    file: Path
    read_to: int = field(default=0, init=False)
    waiting: list[dict] = field(default_factory=list, init=False)
    # The times when a secret was typed, each from its start to its end.
    secrets: list[tuple[float, float]] = field(default_factory=list, init=False)

    def skip(self) -> None:
        """Forget every request so far, such as those of an earlier test, so the next step gets none of them."""
        self.read()
        self.waiting.clear()

    def take(self, until: float) -> list[dict]:
        """The requests that ended by `until`, the time of a step's picture, and that no step took yet."""
        self.read()
        ended = [request for request in self.waiting if request["ended"] <= until]
        self.waiting = [request for request in self.waiting if request["ended"] > until]
        return [self.shown(request) for request in sorted(ended, key=lambda request: request["started"])]

    @contextmanager
    def secret(self) -> Iterator[None]:
        """While a secret is typed, a request that starts keeps no body. After an error, the secret may still be on
        screen, so no request keeps a body from then on."""
        start = time.time()
        try:
            yield
        except BaseException:
            self.secrets.append((start, math.inf))
            raise
        self.secrets.append((start, time.time()))

    def shown(self, request: dict) -> dict:
        kept = {key: value for key, value in request.items() if key not in ("started", "ended")}
        if any(start <= request["started"] <= end for start, end in self.secrets):
            kept.pop("sent", None)
            kept.pop("answer", None)
        return kept

    def read(self) -> None:
        """Take in each whole line that the proxy wrote since the last read. A line it's still writing waits."""
        if not self.file.exists():
            return
        with self.file.open("rb") as lines:
            lines.seek(self.read_to)
            written = lines.read()
        whole = written[: written.rfind(b"\n") + 1]
        self.read_to += len(whole)
        for line in whole.decode("utf-8").splitlines():
            if line.strip():
                self.waiting.append(json.loads(line))
