"""The recording proxy's addon: mitmproxy loads it, and it writes each request that passes, with its answer.

Each goes on a line of the file that FLOW_REQUESTS_FILE names, masked before it's written, with when it started and
when it ended. mitmproxy calls `response` before it passes the answer on, so a request's line is written before the
app sees its answer.
"""

import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from flow_requests import MOST_READ  # noqa: E402
from flow_requests import is_text  # noqa: E402
from flow_requests import kept_request  # noqa: E402


def body_of(message) -> str | None:
    """A message's body as text, when it's text and no larger than MOST_READ."""
    if message is None or not is_text(message.headers.get("content-type")) or len(message.raw_content or b"") > MOST_READ:
        return None
    return message.get_text(strict=False)


def line_of(flow) -> dict:
    request, response, error = flow.request, flow.response, flow.error
    ended = (response.timestamp_end if response else None) or time.time()
    return {
        "started": request.timestamp_start,
        "ended": ended,
        **kept_request(
            request.method,
            request.path,
            status=response.status_code if response else None,
            failed=error.msg if error else None,
            sent=body_of(request),
            answer=body_of(response),
        ),
    }


class KeepRequests:
    def __init__(self, file: Path) -> None:
        self.file = file
        self.kept: set[str] = set()

    def response(self, flow) -> None:
        self.keep(flow)

    def error(self, flow) -> None:
        self.keep(flow)

    def keep(self, flow) -> None:
        """Write a request once: a request whose answer fails after its start is written by `response`."""
        if flow.id in self.kept:
            return
        self.kept.add(flow.id)
        with self.file.open("a", encoding="utf-8") as lines:
            lines.write(json.dumps(line_of(flow), ensure_ascii=False) + "\n")


addons = [KeepRequests(Path(os.environ["FLOW_REQUESTS_FILE"]))] if "FLOW_REQUESTS_FILE" in os.environ else []
