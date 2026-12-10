"""Read the flows a test run left behind: one folder for each flow, with a numbered picture of each step.

A step without a screen, such as a call to a public API, has a text in flow.json in place of its picture.

A walk of the real product leaves its notes beside those folders, in walk.json. Its "environment" names where the
run walked, such as "staging", and each flow of the run keeps it.
"""
import json
import re
from datetime import datetime

WALK_NOTES = 'walk.json'
STEP_PICTURE = re.compile(r'^(\d+)-(.+)\.png$')
RULE_IN_FILE_NAME = re.compile(r'^([a-z][a-z0-9]*)-(\d{3,})-(.+)$')


def read_run(pictures):
    """The run's flows, by folder name. A folder with no step pictures and no step texts isn't a flow."""
    flows = {folder.name: read_flow(folder) for folder in sorted(pictures.iterdir()) if folder.is_dir()}
    where = environment_of(pictures)
    return {name: {**flow, **({'environment': where} if where else {})} for name, flow in flows.items() if flow}


def environment_of(pictures):
    """Where the run walked, as its notes say, such as "staging". None for a run without notes, such as on a mock."""
    notes = pictures / WALK_NOTES
    return json.loads(notes.read_text(encoding='utf-8')).get('environment') if notes.is_file() else None


def undrawn_clips(pictures):
    """The flows that recorded frames, and whose clips and sheets flow_sheets.py hasn't drawn yet: no flow.png."""
    return [folder.name for folder in sorted(pictures.iterdir())
            if (folder / 'recording' / 'frames.jsonl').is_file() and not (folder / 'flow.png').is_file()]


def read_flow(folder):
    told = told_by(folder)
    steps = steps_told(folder, told) or steps_by_file_name(folder)
    if not steps:
        return None
    return {'title': told.get('title') or title_from(folder.name), 'outcome': told.get('outcome'),
            'walked': walked(folder, steps), 'steps': steps}


def walked(folder, steps):
    """When the flow was walked: the time of its newest picture, or of its flow.json when all its steps are text."""
    times = [step['picture'].stat().st_mtime for step in steps if 'picture' in step]
    newest = max(times) if times else (folder / 'flow.json').stat().st_mtime
    return datetime.fromtimestamp(newest).strftime('%Y-%m-%d %H:%M')


def told_by(folder):
    """What the flow's own flow.json says: its title, its outcome, and its steps' exact names and descriptions."""
    file = folder / 'flow.json'
    return json.loads(file.read_text(encoding='utf-8')) if file.is_file() else {}


def steps_told(folder, told):
    """The steps that flow.json names, as far as each has something to show."""
    steps = []
    for step in told.get('steps', []):
        showing = shown_by(folder, step)
        if showing:
            steps.append({'name': step['name'], **described(step), **showing})
    return steps


def shown_by(folder, step):
    """What a step shows: its picture, as far as the file is there, or the text of a step that names no picture."""
    if step.get('picture'):
        picture = folder / step['picture']
        return {'picture': shown(picture)} if picture.is_file() else None
    text = step.get('text')
    return {'text': text} if isinstance(text, str) and text.strip() else None


def described(step):
    """The step's description on one line, however its test wrapped it. A step without one gets no key for it."""
    description = ' '.join((step.get('description') or '').split())
    return {'description': description} if description else {}


def steps_by_file_name(folder):
    """The steps in the order of their numbers, each named after its file."""
    found = []
    for file in folder.iterdir():
        match = STEP_PICTURE.match(file.name)
        if match:
            found.append((int(match[1]), file.name, file, match[2]))
    return [{'name': name_from(words), 'picture': shown(file)} for _, _, file, words in sorted(found)]


def shown(picture):
    """The step's clip when it has one, because the map shows what moves. Its still picture otherwise."""
    clip = picture.with_suffix('.gif')
    return clip if clip.is_file() else picture


def name_from(words):
    """`ident-002-the-email-screen` becomes `IDENT-002: the email screen`, and `welcome` becomes `Welcome`."""
    rule = RULE_IN_FILE_NAME.match(words)
    if rule:
        return f'{rule[1].upper()}-{rule[2]}: {rule[3].replace("-", " ")}'
    return capitalized(words.replace('-', ' '))


def title_from(folder_name):
    """`test-sign-up` becomes `Sign up`."""
    words = folder_name[5:] if folder_name.startswith('test-') else folder_name
    return capitalized(words.replace('-', ' '))


def capitalized(text):
    return text[:1].upper() + text[1:]
