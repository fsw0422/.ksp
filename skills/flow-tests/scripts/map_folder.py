"""The map folder: every flow the map has seen, in flows.json, each with a copy of its pictures."""
import contextlib
import json
import os
import shutil

SCREENS = 'screens'


def load(folder):
    file = folder / 'flows.json'
    return json.loads(file.read_text(encoding='utf-8')) if file.is_file() else {'flows': {}}


def save(folder, saved):
    """Write flows.json in one step, so another map's draw never reads half of it."""
    part = folder / f'flows.json.{os.getpid()}.part'
    try:
        part.write_text(json.dumps(saved, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
        os.replace(part, folder / 'flows.json')
    except BaseException:
        part.unlink(missing_ok=True)
        raise


@contextlib.contextmanager
def one_at_a_time(folder):
    """Let one script at a time write the maps beside this one: a landing rewrites other changes' maps too.

    The maps sit in flow-map/<branch>/<platform>/, and the lock in flow-map/. A map anywhere else draws unlocked.
    """
    maps = folder.resolve().parent.parent
    try:
        import fcntl
        if maps.name != 'flow-map':
            raise OSError
        lock = open(maps / '.flow-map.lock', 'w')
    except (ImportError, OSError):  # Windows has no such lock, and the folder may not be writable
        yield
        return
    with lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            print('Waiting for another draw of these maps to finish.', flush=True)
            fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def take_in(folder, saved, run, every):
    """Put the run's flows among the saved ones, with their pictures. Return the titles of what changed.

    With `every`, the run walked every flow there is, so a saved flow that it didn't walk is gone.
    """
    known = set(saved['flows'])
    gone = []
    for name in sorted(known - set(run)) if every else []:
        gone.append(saved['flows'].pop(name)['title'])
        shutil.rmtree(pictures_of(folder, name), ignore_errors=True)
    for name, flow in run.items():
        saved['flows'][name] = {**flow, 'steps': keep_pictures(folder, name, flow['steps'])}
    titles = {name: flow['title'] for name, flow in run.items()}
    return {'new': [titles[name] for name in sorted(set(run) - known)],
            'again': [titles[name] for name in sorted(set(run) & known)], 'gone': gone}


def keep_pictures(folder, name, steps):
    """Copy the flow's pictures into the map folder, in place of the ones from its earlier run.

    Each step keeps what it tells, such as its description, and points to the copy of its picture.
    A step that shows a text has no picture to copy, so it is kept as it is.
    """
    screens = pictures_of(folder, name)
    shutil.rmtree(screens, ignore_errors=True)
    return [keep_picture(screens, name, step) if 'picture' in step else step for step in steps]


def keep_picture(screens, name, step):
    screens.mkdir(parents=True, exist_ok=True)
    shutil.copy2(step['picture'], screens / step['picture'].name)
    return {**step, 'picture': f'{SCREENS}/{name}/{step["picture"].name}'}


def pictures_of(folder, name):
    """The flow's own folder of pictures. A name that would leave the map folder is refused."""
    if name in ('', '.', '..') or '/' in name or '\\' in name:
        raise ValueError(f'{name!r} is not a flow name.')
    return folder / SCREENS / name
