"""The recording proxy between the app and its backend, so each step can keep the requests that it sent.

The app reaches the backend through adb reverse, on a port of its own, such as 3000. That forward is pointed at the
proxy instead, and the proxy passes each request on to the backend. So the app and its settings stay as they are,
and the proxy sees only the app's traffic to the backend. A test's own calls to the backend, such as one that sets
an account up, don't pass through it.

It runs mitmdump from the tests' own Python, so mitmproxy goes among the tests' packages, with its version pinned.
Keep this file in one package with flow_requests.py and request_proxy_addon.py.
"""

import os
import socket
import subprocess
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Protocol
from urllib.parse import urlsplit

from .flow_requests import RequestLog

ADDON = Path(__file__).resolve().with_name("request_proxy_addon.py")
LOOPBACK_HOSTS = ("127.0.0.1", "localhost", "::1")
START_SECONDS = 30
STOP_SECONDS = 10


class Device(Protocol):
    """The test emulator: `run` runs `adb -s <serial>` with the arguments given."""

    def run(self, *args: str, check: bool = True, timeout: int = 30) -> subprocess.CompletedProcess[str]: ...


class ProxyFailed(RuntimeError):
    """The proxy didn't start. Its message names its log."""


def reverse_port(api_base_url: str) -> int | None:
    """The backend's port, when the app reaches it through adb reverse, on the emulator's own loopback address. None
    when the app reaches the backend by another address, such as the Mac's Tailscale address, where no proxy can
    stand between them."""
    api = urlsplit(api_base_url)
    return api.port if api.hostname in LOOPBACK_HOSTS and api.port else None


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def wait_until_listening(port: int, process: subprocess.Popen, log: Path) -> None:
    deadline = time.monotonic() + START_SECONDS
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise ProxyFailed(f"The recording proxy quit as it started. Its log, {log}:\n{log.read_text(errors='replace')[-2000:]}")
        with socket.socket() as probe:
            if probe.connect_ex(("127.0.0.1", port)) == 0:
                return
        time.sleep(0.2)
    raise ProxyFailed(f"The recording proxy didn't listen within {START_SECONDS} seconds. Its log: {log}")


def start_proxy(backend: int, folder: Path) -> tuple[subprocess.Popen, int, Path]:
    """mitmdump, from this Python's own folder, in front of the backend. Its settings stay in `folder`, so it writes
    nothing into the home folder."""
    port, file, log = free_port(), folder / "requests.jsonl", folder / "proxy.log"
    command = [
        str(Path(sys.executable).with_name("mitmdump")),
        "--quiet",
        "--mode", f"reverse:http://127.0.0.1:{backend}",
        "--listen-host", "127.0.0.1",
        "--listen-port", str(port),
        "--set", f"confdir={folder / 'mitmproxy'}",
        "--set", "keep_host_header=true",
        "-s", str(ADDON),
    ]
    with log.open("w") as output:
        process = subprocess.Popen(command, env={**os.environ, "FLOW_REQUESTS_FILE": str(file)}, stdout=output, stderr=subprocess.STDOUT)
    try:
        wait_until_listening(port, process, log)
    except ProxyFailed:
        stop(process)
        raise
    return process, port, file


def stop(process: subprocess.Popen) -> None:
    process.terminate()
    try:
        process.wait(timeout=STOP_SECONDS)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


@contextmanager
def recording_proxy(adb: Device, backend: int, folder: Path) -> Iterator[RequestLog]:
    """While the block runs, the app's requests to the backend on port `backend` pass through the proxy, and the log
    holds them. Afterwards, also after an error, the forward goes straight to the backend again, and the proxy stops.

    `folder` is a temporary folder of the run's own, for the proxy's settings, its log and the requests.
    """
    process, port, file = start_proxy(backend, folder)
    try:
        adb.run("reverse", f"tcp:{backend}", f"tcp:{port}")
        yield RequestLog(file)
    finally:
        adb.run("reverse", f"tcp:{backend}", f"tcp:{backend}", check=False)
        stop(process)
