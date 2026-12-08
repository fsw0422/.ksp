#!/usr/bin/env python3
"""Purge dead sessions for exactly one host platform and their tied data.

  purge.py jobs                          list ~/.claude/jobs rows (job id, session id, name, state, last change)
  purge.py plan  --platform claude [--older-than DAYS] [--also-purge ID..] [--live ID..] [--manifest F]
  purge.py plan  --platform claude --archived [--keep-folder DIR..] [--live ID..] [--manifest F]
  purge.py plan  --platform codex [--manifest F]
  purge.py apply --manifest F

`plan` never deletes. `apply` only touches what the manifest lists, and every
path is re-checked against the allowed roots first.
"""
import argparse, glob, json, os, re, shutil, sqlite3, sys, tempfile, time

HOME = os.path.realpath(os.path.expanduser('~'))
CLAUDE = HOME + '/.claude'
CODEX = HOME + '/.codex'
PW = HOME + '/.playwright-chromium-browser'
DESKTOP = HOME + '/Library/Application Support/Claude'
UUID = re.compile(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}')
UUID_BYTES = re.compile(UUID.pattern.encode())
THREAD_COLS = ('thread_id', 'parent_thread_id', 'child_thread_id', 'session_id')


def size(p):
    if os.path.isfile(p) or os.path.islink(p):
        return os.lstat(p).st_size
    return sum(os.lstat(os.path.join(d, f)).st_size
               for d, _, fs in os.walk(p) for f in fs if os.path.lexists(os.path.join(d, f)))


def pid_alive(pid):
    try:
        os.kill(int(pid), 0)
        return True
    except ProcessLookupError:
        return False
    except Exception:
        return True


def uuid_of(name):
    m = UUID.match(name)
    return m.group(0) if m else None


def read_jsonl(p):
    try:
        with open(p) as f:
            for line in f:
                try:
                    yield line, json.loads(line)
                except ValueError:
                    yield line, None
    except FileNotFoundError:
        return


def short(path):
    return (path or '-').replace(HOME, '~', 1)


# ---------- jobs ----------
def job_rows():
    rows = []
    for sp in sorted(glob.glob(CLAUDE + '/jobs/*/state.json')):
        try:
            s = json.load(open(sp))
        except Exception:
            continue
        age = int((time.time() - os.path.getmtime(sp)) / 3600)
        rows.append((os.path.basename(os.path.dirname(sp)), s.get('sessionId'), s.get('name'),
                     s.get('state'), f'{age}h ago'))
    return rows


def cmd_jobs(_):
    for r in job_rows():
        print('\t'.join(str(x) for x in r))


# ---------- Claude: shared ----------
class Keep:
    """Session ids that stay, each with the first reason found."""

    def __init__(self):
        self.ids, self.why = set(), {}

    def add(self, u, reason):
        self.ids.add(u)
        self.why.setdefault(u, reason)


def keep_always(keep, cand, live_args, also_purge, min_age):
    """Kept in every Claude mode: dashboard rows, --live, this session, running
    processes, and transcripts touched in the last min_age minutes."""
    def matches(u, prefixes):
        return any(u.startswith(a) for a in prefixes)

    # Every dashboard row has a ~/.claude/jobs/<job>/ folder, so those are kept
    # by default. --also-purge removes a dashboard row on purpose.
    for jid, s, name, *_ in job_rows():
        if s and not matches(s, also_purge):
            keep.add(s, f'on dashboard: {name or jid}')
    for u in cand:
        if matches(u, live_args):
            keep.add(u, 'kept by --live')
    cur = os.environ.get('CLAUDE_JOB_DIR')
    if cur:
        for jid, s, *_ in job_rows():
            if jid == os.path.basename(cur.rstrip('/')) and s:
                keep.add(s, 'this session')
    for sp in glob.glob(CLAUDE + '/sessions/*.json'):
        try:
            d = json.load(open(sp))
        except Exception:
            continue
        if d.get('sessionId') and pid_alive(d.get('pid', 0)):
            keep.add(d['sessionId'], 'process running')
    now = time.time()
    for p in glob.glob(CLAUDE + '/projects/*/*.jsonl'):
        u = uuid_of(os.path.basename(p))
        if u and now - os.path.getmtime(p) < min_age * 60:
            keep.add(u, f'active in last {min_age} min')


def files_of(u):
    out = []
    for pat in (f'projects/*/{u}*', f'file-history/{u}', f'session-env/{u}',
                f'tasks/{u}', f'debug/{u}*'):
        out += glob.glob(f'{CLAUDE}/{pat}')
    return out


def removal_paths(purge):
    """Files of the purged sessions, their job folders, and dead sessions/*.json."""
    rm = [p for u in sorted(purge) for p in files_of(u)]
    for jid, s, *_ in job_rows():
        if s in purge:
            rm.append(f'{CLAUDE}/jobs/{jid}')
    for sp in glob.glob(CLAUDE + '/sessions/*.json'):
        try:
            d = json.load(open(sp))
        except Exception:
            continue
        if d.get('sessionId') in purge and not pid_alive(d.get('pid', 0)):
            rm.append(sp)
    return rm


# ---------- Claude: hidden sessions (default) ----------
def desktop_ids(candidates, tries=5):
    """Session ids that Claude Desktop's UI storage still mentions (sidebar).

    The app rewrites its LevelDB files while it runs, so one read can miss a file
    it swapped out. Read again until two whole reads in a row agree, and keep every
    id any read saw: a missed mention would purge a live session.
    """
    seen, last = set(), None
    for attempt in range(tries):
        hits, whole = scan_desktop(candidates)
        seen |= hits
        if whole and hits == last:
            return seen
        last = hits if whole else None
        if attempt < tries - 1:
            time.sleep(0.2)
    print(f'  Claude Desktop storage changed during {tries} reads; kept every id any read saw',
          file=sys.stderr)
    return seen


def scan_desktop(candidates):
    """One read of the app's storage: the candidate ids it mentions, and whether
    every file listed could be read (False when the app removed one meanwhile)."""
    hits, whole = set(), True
    for sub in ('Local Storage', 'IndexedDB', 'Session Storage', 'claude-code-sessions'):
        for d, _, fs in os.walk(os.path.join(DESKTOP, sub)):
            for f in fs:
                try:
                    with open(os.path.join(d, f), 'rb') as fh:
                        data = fh.read()
                except FileNotFoundError:
                    whole = False
                    continue
                except OSError:
                    continue
                hits.update(u for u in (m.decode() for m in UUID_BYTES.findall(data)) if u in candidates)
    return hits, whole


def claude_candidates():
    cand = set()
    for pat in ('projects/*/*', 'file-history/*', 'session-env/*', 'tasks/*', 'debug/*'):
        for p in glob.glob(f'{CLAUDE}/{pat}'):
            u = uuid_of(os.path.basename(p))
            if u:
                cand.add(u)
    for _, s, *_ in job_rows():
        if s:
            cand.add(s)
    for _, d in read_jsonl(CLAUDE + '/history.jsonl'):
        if d and d.get('sessionId'):
            cand.add(d['sessionId'])
    return cand


def history_info():
    hist = {}
    for _, d in read_jsonl(CLAUDE + '/history.jsonl'):
        if d and d.get('sessionId'):
            h = hist.setdefault(d['sessionId'], {'first': d.get('display', ''),
                                                 'project': d.get('project', ''), 'ts': 0})
            h['ts'] = max(h['ts'], (d.get('timestamp') or 0) / 1000)
    return hist


def transcript_info(u):
    """Folder, title, and first prompt from a session's own transcript, which
    history.jsonl may lack, or which may not exist at all."""
    info = {'project': '', 'title': '', 'first': '', 'transcript': False}
    for p in glob.glob(f'{CLAUDE}/projects/*/{u}.jsonl'):
        info['transcript'] = True
        for _, d in read_jsonl(p):
            if not d:
                continue
            info['project'] = info['project'] or d.get('cwd', '')
            if d.get('type') == 'custom-title':
                info['title'] = d.get('customTitle', '')
            elif not info['first'] and d.get('type') == 'user' and not d.get('isMeta'):
                info['first'] = prompt_text(d.get('message', {}).get('content'))
    return info


def prompt_text(content):
    """A user line's typed text. Command and tool output, which start with a tag, count as none."""
    if isinstance(content, list):
        content = ' '.join(c.get('text', '') for c in content if isinstance(c, dict) and c.get('type') == 'text')
    text = ' '.join(content.split()) if isinstance(content, str) else ''
    return '' if text.startswith('<') else text


def described(u, hist):
    """What the plan shows of a hidden session: history.jsonl first, then its transcript."""
    h, t = hist.get(u, {}), transcript_info(u)
    return {'project': h.get('project') or t['project'], 'title': t['title'],
            'first': h.get('first') or t['first'], 'transcript': t['transcript']}


def plan_claude(live_args, also_purge, older_than, min_age):
    cand = claude_candidates()
    keep = Keep()
    keep_always(keep, cand, live_args, also_purge, min_age)
    for u in desktop_ids(cand):
        keep.add(u, 'in Claude Desktop UI storage')

    # Last activity per session: newest mtime of its files, or its newest
    # history.jsonl line when no files are left.
    hist = history_info()
    now = time.time()
    last = {}
    for u in cand - keep.ids:
        ts = [os.path.getmtime(p) for p in files_of(u) if os.path.lexists(p)]
        last[u] = max(ts + [hist.get(u, {}).get('ts', 0)])
    if older_than:
        for u in cand - keep.ids:
            if now - last[u] < older_than * 86400:
                keep.add(u, f'newer than {older_than:g} days (still restorable)')

    purge = cand - keep.ids
    filt = [{'path': CLAUDE + '/history.jsonl', 'key': 'sessionId', 'ids': sorted(purge)}]
    info = {u: {'last': last.get(u, 0), **described(u, hist)} for u in purge}
    return {'purge': purge, 'keep': keep, 'rm': removal_paths(purge), 'filt': filt, 'info': info}


def report_hidden(c):
    print(f"Claude: purge {len(c['purge'])} sessions, keep {len(c['keep'].ids)} live")
    for u in sorted(c['keep'].ids):
        print(f"  keep {u}  ({c['keep'].why[u]})")
    now = time.time()
    for u in sorted(c['purge'], key=lambda u: -c['info'][u]['last']):
        i = c['info'][u]
        age = f"{(now - i['last']) / 86400:.0f}d ago" if i['last'] else 'unknown'
        name = ' '.join((i['title'] or i['first']).split())[:70]
        name = f'"{name}"' if name or i['transcript'] else '(no transcript, leftovers only)'
        print(f"  purge {u[:8]}  {age:>8}  {short(i['project'])}  {name}")
    if c['purge']:
        print('  Purged sessions can no longer be brought back with /claude-restore-session.')


# ---------- Claude: archived Desktop sessions (--archived) ----------
def desktop_records():
    """Claude Desktop's Code sessions: one local_<id>.json per sidebar entry,
    archived or not. Deleting one in the app leaves only a deleted_<id> tombstone."""
    recs = []
    for p in glob.glob(DESKTOP + '/claude-code-sessions/**/local_*.json', recursive=True):
        try:
            with open(p) as f:
                d = json.load(f)
        except Exception:
            continue
        if isinstance(d, dict) and d.get('sessionId'):
            recs.append(d)
    return recs


def record_cli_ids(rec):
    """The transcripts a Desktop session wrote: its CLI session ids, old and new."""
    ids = {rec.get('cliSessionId'), rec.get('lastAssistantCliSessionId'),
           rec['sessionId'].removeprefix('local_'), *(rec.get('priorCliSessionIds') or [])}
    return {u for u in ids if isinstance(u, str) and UUID.fullmatch(u)}


def under(path, folders):
    if not path:
        return False
    p = os.path.realpath(os.path.expanduser(path))
    return any(p == f or p.startswith(f + '/') for f in folders)


def released_markers(purge):
    """The app writes <id>.desktop-released.json beside a transcript when it
    deletes the session, so list those paths before they exist."""
    return [p[:-len('.jsonl')] + '.desktop-released.json'
            for u in sorted(purge) for p in glob.glob(f'{CLAUDE}/projects/*/{u}.jsonl')]


def plan_archived(keep_folders, live_args, also_purge, min_age):
    folders = [os.path.realpath(os.path.expanduser(f)) for f in keep_folders]
    recs = desktop_records()
    archived = [r for r in recs if r.get('isArchived')]
    targets = [r for r in archived if not under(r.get('cwd'), folders)]
    target_ids = {r['sessionId'] for r in targets}
    cand = set().union(*map(record_cli_ids, targets))

    keep = Keep()
    keep_always(keep, cand, live_args, also_purge, min_age)
    for r in recs:
        if r['sessionId'] not in target_ids:
            for u in record_cli_ids(r) & cand:
                keep.add(u, f"also used by \"{r.get('title') or r['sessionId']}\"")

    purge = cand - keep.ids
    files = {}
    for r in targets:
        ids = record_cli_ids(r) & purge
        files[r['sessionId']] = removal_paths(ids) + released_markers(ids)
    return {'purge': purge, 'keep': keep, 'cand': cand, 'targets': targets, 'files': files,
            'kept_folders': [r for r in archived if r['sessionId'] not in target_ids],
            'rm': [p for ps in files.values() for p in ps]}


def still_in_app(man):
    """Files of Desktop sessions the app has not deleted yet: it skips sessions
    that are running, pinned, or open, and apply must not empty them."""
    files = man.get('desktop_files') or {}
    present = {r['sessionId'] for r in desktop_records()} if files else set()
    kept = sorted(d for d in files if d in present)
    if kept:
        print(f'kept the files of {len(kept)} sessions still in the app: ' + ', '.join(kept))
    return {p for d in kept for p in files[d]}


def report_archived(c):
    print(f"Claude archived: delete {len(c['targets'])} Desktop sessions, "
          f"keep {len(c['kept_folders'])} in kept folders")
    for r in c['kept_folders']:
        print(f"  keep    {r['sessionId']}  {short(r.get('cwd'))}  \"{r.get('title', '')}\"")
    now = time.time()
    for r in sorted(c['targets'], key=lambda r: -(r.get('lastActivityAt') or 0)):
        last = (r.get('lastActivityAt') or 0) / 1000
        age = f'{(now - last) / 86400:.0f}d ago' if last else 'unknown'
        ids = record_cli_ids(r) & c['purge']
        mb = sum(size(p) for u in ids for p in files_of(u)) / 1e6
        title = ' '.join((r.get('title') or '').split())[:60]
        print(f"  delete  {r['sessionId']}  {age:>8}  {short(r.get('cwd'))}  \"{title}\"  {mb:.1f} MB")
    for u in sorted(c['cand'] & c['keep'].ids):
        print(f"  keep transcript {u}  ({c['keep'].why[u]})")
    if c['targets']:
        print('  Delete these sessions in the app first (manifest: desktop_sessions), then apply.')
        print('  Deleted sessions cannot be unarchived or brought back with /claude-restore-session.')


# ---------- Codex ----------
def plan_codex():
    db = CODEX + '/state_5.sqlite'
    purge, alive = set(), set()
    rm, rollout = [], []
    if os.path.exists(db):
        c = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
        for i, path, arch in c.execute('select id, rollout_path, archived from threads'):
            if arch:
                purge.add(i)
                rollout.append(path)
            else:
                alive.add(i)
        c.close()
    for p in glob.glob(CODEX + '/archived_sessions/*.jsonl'):
        m = UUID.findall(os.path.basename(p))
        if m and m[-1] not in alive:
            purge.add(m[-1])
    for u in purge:
        for pat in ('sessions/**/*%s*', 'archived_sessions/*%s*', 'shell_snapshots/*%s*',
                    'generated_images/%s*', 'attachments/%s*', 'thread-writer-locks/*%s*'):
            rm += glob.glob(f'{CODEX}/{pat % u}', recursive=True)
    rm += [p for p in rollout if os.path.exists(p)]
    filt = [{'path': CODEX + '/session_index.jsonl', 'key': 'id', 'ids': sorted(purge)},
            {'path': CODEX + '/history.jsonl', 'key': 'session_id', 'ids': sorted(purge)}]
    sql = []
    for dbp in sorted(glob.glob(CODEX + '/*.sqlite') + glob.glob(CODEX + '/sqlite/*.db')):
        try:
            c = sqlite3.connect(f'file:{dbp}?mode=ro', uri=True)
            for (t,) in c.execute("select name from sqlite_master where type='table'"):
                cols = [r[1] for r in c.execute(f'pragma table_info("{t}")')]
                use = [x for x in cols if x in THREAD_COLS] or (['id'] if t == 'threads' else [])
                for col in use:
                    sql.append({'db': dbp, 'table': t, 'col': col})
            c.close()
        except Exception as e:
            print(f'  skip {dbp}: {e}', file=sys.stderr)
    return purge, sorted(set(rm)), filt, sql


# ---------- Playwright ----------
def plan_playwright(include_profile, min_age):
    """Output files are temporary, so clear them even while the MCP server runs
    (skipping files touched in the last min_age minutes). The profile holds
    logins and needs the browser closed: its Chromium process has --user-data-dir."""
    if not os.path.isdir(PW):
        return []
    now = time.time()
    rm = [p for p in glob.glob(PW + '/output/*') if now - os.path.getmtime(p) >= min_age * 60]
    if include_profile:
        procs = os.popen('ps -axo command').read().splitlines()
        if any(PW + '/profile' in c and 'playwright-mcp' not in c and 'npm exec' not in c
               and not c.startswith('node ') for c in procs):
            print('  playwright browser is open - skipping profile (close it first)', file=sys.stderr)
        else:
            rm += glob.glob(PW + '/profile/*')
    return rm


# ---------- safety + apply ----------
def roots_for(platform):
    if platform == 'claude':
        return CLAUDE, PW
    if platform == 'codex':
        return CODEX, PW
    raise SystemExit(f'unknown platform: {platform}')


def safe(p, platform):
    r = os.path.realpath(p)
    for root in roots_for(platform):
        if r.startswith(root + '/') and r.count('/') >= root.count('/') + 2:
            return r
    raise SystemExit(f'refusing unsafe path: {p}')


def safe_file(p, platform):
    """Index/history/DB files sit directly in a root; they must be regular files."""
    r = os.path.realpath(p)
    if any(r.startswith(root + '/') for root in roots_for(platform)) and os.path.isfile(r):
        return r
    raise SystemExit(f'refusing unsafe file: {p}')


def cmd_plan(a):
    claude, desktop_files, purge_x, filt, sql = None, {}, set(), [], []
    if a.platform == 'codex':
        purge_x, rm, filt, sql = plan_codex()
    elif a.archived:
        claude = plan_archived(a.keep_folder, a.live, a.also_purge, a.min_age)
        rm = claude['rm']
        desktop_files = {d: sorted({safe(p, a.platform) for p in ps})
                         for d, ps in sorted(claude['files'].items())}
    else:
        claude = plan_claude(a.live, a.also_purge, a.older_than, a.min_age)
        rm, filt = claude['rm'], claude['filt']
    rm_p = [] if a.no_playwright else plan_playwright(a.playwright_profile, a.min_age)
    rm = sorted({safe(p, a.platform) for p in rm + rm_p})
    filt = [f for f in filt if f['ids'] and os.path.exists(f['path'])]
    man = {'version': 2, 'platform': a.platform, 'created': time.time(), 'rm': rm,
           'filter': filt, 'sql': sql, 'codex_ids': sorted(purge_x),
           'desktop_sessions': list(desktop_files), 'desktop_files': desktop_files}
    job_tmp = os.environ.get('CLAUDE_JOB_DIR')
    path = a.manifest or os.path.join(job_tmp + '/tmp' if job_tmp else tempfile.gettempdir(), 'purge-manifest.json')
    with open(path, 'w') as f:
        json.dump(man, f)
    print(f'Platform: {a.platform}')
    if a.platform == 'codex':
        print(f'Codex: purge {len(purge_x)} archived threads')
    elif a.archived:
        report_archived(claude)
    else:
        report_hidden(claude)
    present = [p for p in rm if os.path.lexists(p)]
    print(f'Playwright: {len(rm_p)} items')
    print(f'Files/dirs to delete: {len(present)}  ({sum(size(p) for p in present) / 1e6:.1f} MB)')
    print(f'DB cleanups: {len(sql)} table/column pairs; JSONL filters: {len(man["filter"])}')
    print('manifest:', path)


def cmd_apply(a):
    with open(a.manifest) as f:
        man = json.load(f)
    if man.get('version') != 2 or man.get('platform') not in ('claude', 'codex'):
        raise SystemExit('unsupported manifest - run a new platform-specific plan')
    platform = man['platform']
    if time.time() - man['created'] > 3600:
        raise SystemExit('manifest older than 1h - run plan again')
    held = still_in_app(man)
    n = 0
    for p in man['rm']:
        r = safe(p, platform)
        if r in held or not os.path.lexists(r):
            continue
        shutil.rmtree(r) if os.path.isdir(r) and not os.path.islink(r) else os.remove(r)
        n += 1
    print('deleted', n, 'items')
    for f in man['filter']:
        ids = set(f['ids'])
        if not ids or not os.path.exists(f['path']):
            continue
        p = safe_file(f['path'], platform)
        keep, dropped = [], 0
        for line, d in read_jsonl(p):
            if d is not None and d.get(f['key']) in ids:
                dropped += 1
            else:
                keep.append(line)
        tmp = p + '.purge.tmp'
        open(tmp, 'w').writelines(keep)
        os.chmod(tmp, os.stat(p).st_mode & 0o777)
        os.replace(tmp, p)
        print(f'{os.path.basename(p)}: dropped {dropped} lines')
    ids = man['codex_ids']
    by_db = {}
    for s in man['sql']:
        by_db.setdefault(s['db'], []).append(s)
    for dbp, items in by_db.items():
        safe_file(dbp, platform)
        try:
            c = sqlite3.connect(dbp, timeout=30)
            c.execute('pragma foreign_keys=on')
            total = 0
            for s in items:
                for i in range(0, len(ids), 500):
                    chunk = ids[i:i + 500]
                    q = ','.join('?' * len(chunk))
                    total += c.execute(f'delete from "{s["table"]}" where "{s["col"]}" in ({q})', chunk).rowcount
            c.commit()
            c.close()
            print(f'{os.path.basename(dbp)}: deleted {total} rows')
        except Exception as e:
            print(f'{os.path.basename(dbp)}: FAILED ({e}) - is the Codex app running?', file=sys.stderr)


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    sub.add_parser('jobs').set_defaults(f=cmd_jobs)
    p = sub.add_parser('plan')
    p.add_argument('--platform', choices=('claude', 'codex'), required=True)
    p.add_argument('--live', action='append', default=[], help='Claude: extra session id or prefix to keep (dashboard rows are kept automatically)')
    p.add_argument('--also-purge', action='append', default=[], help='Claude: dashboard session id or prefix to purge on purpose')
    p.add_argument('--older-than', type=float, default=0, help='Claude: only purge hidden sessions idle for more than N days')
    p.add_argument('--archived', action='store_true', help='Claude Desktop: purge archived sessions instead of hidden ones')
    p.add_argument('--keep-folder', action='append', default=[], help='with --archived: keep archived sessions in this folder or below it')
    p.add_argument('--manifest')
    p.add_argument('--min-age', type=int, default=10, help='protect transcripts touched in the last N minutes')
    p.add_argument('--no-playwright', action='store_true')
    p.add_argument('--playwright-profile', action='store_true', help='also wipe browser profile (logs you out)')
    p.set_defaults(f=cmd_plan)
    q = sub.add_parser('apply')
    q.add_argument('--manifest', required=True)
    q.set_defaults(f=cmd_apply)
    a = ap.parse_args(argv)
    if a.cmd == 'plan':
        if a.platform == 'codex' and (a.live or a.also_purge or a.older_than or a.archived or a.keep_folder):
            raise SystemExit('--live, --also-purge, --older-than, --archived and --keep-folder are only valid for Claude plans')
        if a.keep_folder and not a.archived:
            raise SystemExit('--keep-folder only works with --archived')
        if a.archived and a.older_than:
            raise SystemExit('--older-than is for hidden sessions, not --archived')
    a.f(a)


if __name__ == '__main__':
    main()
