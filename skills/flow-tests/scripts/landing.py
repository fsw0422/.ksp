"""Land a merged change's map in its parent's map: its flows, the flows it removed, and the pages it wrote.

It lands only a map where every flow was walked by this change, on the code that the parent's checkouts hold now,
so no flow on the parent's map shows older code than the merge.
"""
import shutil

from family import calls_file, clashes, copy_calls, copy_pictures, mark, parent_of, refresh
from map_folder import load, pictures_of, save
from page_family import land_pages, page_clashes
from snapshots import before_first
from walked_code import code_of
import code_links


def land(folder, checkouts):
    """Put the change's flows into the parent's map, and return the parent's folder and what changed there."""
    saved = load(folder)
    parent = parent_of(folder, saved)
    if not parent:
        raise SystemExit(f'{folder} has no parent map to land in.')
    refresh(folder, saved)
    save(folder, saved)
    refuse(folder, saved, checkouts)
    before_first(parent, folder)
    up = load(parent)
    before = {name: mark(parent, name, up['flows']) for name in saved['own']}
    changed = {'new': [], 'again': [], 'gone': []}
    for name in sorted(saved['own']):
        changed['again' if name in up['flows'] else 'new'].append(saved['flows'][name]['title'])
        up['flows'][name] = saved['flows'][name]
        copy_pictures(folder, parent, name)
        copy_calls(folder, parent, name)
    for name in sorted(saved['gone']):
        if name in up['flows']:
            changed['gone'].append(up['flows'].pop(name)['title'])
            shutil.rmtree(pictures_of(parent, name), ignore_errors=True)
            calls_file(parent, name).unlink(missing_ok=True)
            up.get('calls_brought', {}).pop(name, None)
    land_pages(folder, parent, saved, up)
    # The landed flows' code is now the parent's, as merged: their links open its checkouts.
    code_links.remember(up, saved['own'], code_links.checkouts_of(checkouts))
    for name in saved['gone']:
        up.get('checkouts', {}).pop(name, None)
    take_up(parent, up, saved, before)
    save(parent, up)
    return parent, up, changed


def refuse(folder, saved, checkouts):
    """Stop with every reason that the map can't land yet."""
    def titles(names):
        return ', '.join(saved['flows'][name]['title'] for name in names)
    reasons = []
    if clashing := clashes(folder, saved):
        reasons.append(f"Changed on the parent's map since this change walked them: {titles(clashing)}. "
                       'Sync the branch, then walk them again here.')
    if from_parent := sorted(set(saved['flows']) - set(saved['own'])):
        reasons.append(f"Still the parent's walk: {titles(from_parent)}. Walk every flow here with --all.")
    if clashing_pages := page_clashes(parent_of(folder, saved), folder, saved):
        reasons.append(page_clash_line(clashing_pages))
    trees, dirty = code_of(checkouts)
    if dirty:
        reasons.append(f"Changes in {', '.join(map(str, dirty))} aren't committed.")
    if other := [name for name, own in sorted(saved['own'].items())
                 if name in saved['flows'] and own['code'] != trees]:
        reasons.append(f'Walked on other code than the checkouts hold now: {titles(other)}. '
                       'Walk every flow again with --all and --code, on the code as merged.')
    if reasons:
        raise SystemExit('\n'.join(['Not landed:'] + reasons))


def page_clash_line(names):
    return (f"Pages changed on the parent's map since this change wrote or removed them: {', '.join(names)}. "
            'Sync the branch, then write them again here.')


def take_up(parent, up, saved, before):
    """When the parent's map has a parent too, what landed becomes the parent's own: its change walked it.

    A flow that the parent's map took from its own parent was walked beside the version it showed, `before`.
    """
    grand = parent_of(parent, up)
    if not grand:
        return
    above = load(grand)['flows']
    for name, own in saved['own'].items():
        up['own'][name] = {'beside': up['own'].get(name, {}).get('beside', before[name]),
                           'code': own['code']}
        up['gone'].pop(name, None)
    for name in saved['gone']:
        up['own'].pop(name, None)
        if name in above:
            up['gone'][name] = mark(grand, name, above)
