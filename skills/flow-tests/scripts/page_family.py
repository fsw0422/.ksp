"""A change's map shows its parent's pages, until the change writes or removes a page of its own.

flows.json remembers which pages came from the parent, as `pages_brought`, so a page that the change wrote, or
changed, stays the change's own, and lands in the parent's map with the change. `pages_own` remembers which version
of the parent's page each own page was written beside, and `pages_gone` the pages that the change removed. A page
that the parent changed since is a clash: it's told at each draw, and stops the landing.
"""
import shutil

from page_files import FOLDER, digest, drawn, is_current, sources


def bring_pages(parent, folder, saved):
    """Take the parent's pages, except the ones that this change wrote, changed or removed. A page that the parent no
    longer has leaves with it, unless the change made it its own."""
    brought, gone = saved.setdefault('pages_brought', {}), saved.setdefault('pages_gone', {})
    above, mine = sources(parent), sources(folder)
    for name in sorted(set(brought) - set(above)):
        if name in mine and digest(mine[name]) == brought[name]:
            remove(folder, name)
            mine.pop(name)
        brought.pop(name)
        gone.pop(name, None)
    for name in mine:
        gone.pop(name, None)  # a page put back is the change's again
    for name, source in above.items():
        theirs = digest(source)
        if name in gone:
            continue
        if name in brought and name not in mine:
            gone[name] = brought[name]
        elif name in mine and digest(mine[name]) != brought.get(name):
            note_written(saved, name, mine[name], theirs)
        elif name in mine and theirs == brought.get(name):
            if is_current(parent, name) and not is_current(folder, name):
                copy_drawn(parent, folder, name)
        else:
            copy_page(parent, folder, name)
            brought[name] = theirs
    for name, source in mine.items():
        if name not in above:
            note_written(saved, name, source, None)


def note_written(saved, name, source, theirs):
    """Remember which version of the parent's page the change's own page was written beside: the one it came from,
    and, each time the change writes the page again, the parent's page as it is then."""
    written = saved.setdefault('pages_own', {})
    if name not in written:
        written[name] = {'mine': digest(source), 'beside': saved['pages_brought'].get(name)}
    elif written[name]['mine'] != digest(source):
        written[name] = {'mine': digest(source), 'beside': theirs}


def page_clashes(parent, folder, saved):
    """The pages that this change wrote or removed, and that the parent's map changed since."""
    above, mine = sources(parent), sources(folder)
    brought = saved.get('pages_brought', {})

    def version(name):
        return digest(above[name]) if name in above else None
    written = [name for name, page in saved.get('pages_own', {}).items()
               if name in mine and digest(mine[name]) != brought.get(name) and version(name) != page['beside']]
    removed = [name for name, was in saved.get('pages_gone', {}).items() if version(name) != was]
    return sorted(written + removed)


def land_pages(folder, parent, saved, up):
    """Put the pages that this change wrote or changed into the parent's map, and take out the ones it removed."""
    brought = saved.get('pages_brought', {})
    for name, source in sources(folder).items():
        if digest(source) != brought.get(name):
            copy_page(folder, parent, name)
    for name in saved.get('pages_gone', {}):
        remove(parent, name)
        if name in up.get('pages_brought', {}):  # a parent with a parent of its own keeps it removed too
            up.setdefault('pages_gone', {})[name] = up['pages_brought'][name]


def copy_page(source, target, name):
    """Give the target the source's page: its Markdown, and what was drawn of it."""
    remove(target, name)
    (target / FOLDER).mkdir(parents=True, exist_ok=True)
    shutil.copy2(source / FOLDER / f'{name}.md', target / FOLDER / f'{name}.md')
    copy_drawn(source, target, name)


def copy_drawn(source, target, name):
    """Give the target what the source drew of a page, or nothing when the source drew nothing."""
    shutil.rmtree(drawn(target, name), ignore_errors=True)
    if drawn(source, name).is_dir():
        shutil.copytree(drawn(source, name), drawn(target, name))


def remove(folder, name):
    (folder / FOLDER / f'{name}.md').unlink(missing_ok=True)
    shutil.rmtree(drawn(folder, name), ignore_errors=True)
