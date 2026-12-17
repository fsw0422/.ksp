#!/usr/bin/env python3
"""Serve the folder of all maps on this machine, and keep serving after the session that started it ends.

The server is Python's own http.server, on 127.0.0.1 only. It runs as a process of its own, in its own session and
with no terminal, so the end of the session that started it, or of that session's shell, doesn't stop it. Only a
restart of the machine does, or a kill of its process. A second start finds the first one's server and starts
nothing.
"""
import argparse
import secrets
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HOST = '127.0.0.1'
PORT = 8765
WAIT = 5  # seconds for a new server to answer
DIRECT = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # this machine is never behind a proxy


def serve(folder, port):
    """Make sure a server shows the folder at the port. Return the process that was started, or None."""
    if serves(folder, port):
        return None
    if taken(port):
        sys.exit(f"Port {port} is taken by something that doesn't serve {folder}. "
                 f'Give another port with --port, such as --port {port + 1}.')
    command = [sys.executable, '-I', '-m', 'http.server', str(port), '--bind', HOST, '--directory', str(folder)]
    # Its own session, and no terminal or pipe of this one: nothing of the session that started it holds it.
    server = subprocess.Popen(command, cwd=folder, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, start_new_session=True)
    until = time.monotonic() + WAIT
    while time.monotonic() < until and server.poll() is None:
        if serves(folder, port):
            return server.pid
        time.sleep(0.1)
    if server.poll() is None:
        server.kill()
    sys.exit(f"The server didn't start. Run it by hand to see why: {' '.join(command)}")


def serves(folder, port):
    """Whether what listens on the port shows this folder: it hands back a file that was just put there."""
    proof = folder / f'.serving-{secrets.token_hex(8)}'
    try:
        proof.write_text(proof.name, encoding='utf-8')
        with DIRECT.open(f'{address(port)}{proof.name}', timeout=2) as answer:
            return answer.read().decode('utf-8', 'replace') == proof.name
    except OSError:  # nothing listens there, or it doesn't have the file
        return False
    finally:
        proof.unlink(missing_ok=True)


def taken(port):
    with socket.socket() as probe:
        probe.settimeout(2)
        return probe.connect_ex((HOST, port)) == 0


def address(port):
    return f'http://{HOST}:{port}/'


def maps(folder, port):
    """Each map's own address, such as http://127.0.0.1:8765/001-initial/android/."""
    return [f'{address(port)}{page.parent.relative_to(folder).as_posix()}/'
            for page in sorted(folder.glob('*/*/index.html'))]


def main():
    parser = argparse.ArgumentParser(
        description='Serve the folder of all maps on this machine only. The server keeps running after the session '
                    'that started it ends, until the machine restarts. A second start reuses the first server.')
    parser.add_argument('folder', help='the folder that holds every map, such as <workspace>/flow-map')
    parser.add_argument('--port', type=int, default=PORT, help=f'the port to serve on. Default: {PORT}')
    args = parser.parse_args()
    folder = Path(args.folder).resolve()
    if not folder.is_dir():
        parser.error(f'{folder} is no folder.')
    started = serve(folder, args.port)
    if started:
        print(f'Serving {folder} at {address(args.port)}, as process {started}.')
        print(f'It keeps running after this session ends, until the machine restarts. To stop it: kill {started}')
    else:
        print(f'Already serving {folder} at {address(args.port)}')
    for line in maps(folder, args.port):
        print(f'  {line}')


if __name__ == '__main__':
    main()
