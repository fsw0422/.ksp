"""Check the descriptions that the steps on a map give, so the map can be read as the product's spec.

A step's name starts with the IDs of the rules it shows, and its description says the rule in plain words.
One ID has one description, whichever flow walks it. And once a map describes steps, a step that names an ID
without a description is a gap.
"""
from map_page import RULES, counted

SPELLED = {2: 'Two', 3: 'Three'}  # how many descriptions an ID has. More than three are counted in digits.


def notes(flows):
    """The lines for the report: each ID that is described in different words, then how many steps aren't described."""
    return clashes(flows) + gaps([step for flow in flows for step in flow['steps']])


def rules_of(name):
    """The spec IDs that a step's name starts with: `IDENT-004, IDENT-005: Home` names two, and `Home` none."""
    named = RULES.match(name)
    return [rule.strip() for rule in named[1].split(',')] if named else []


def clashes(flows):
    """One line for each spec ID that steps describe in different words."""
    descriptions = {}
    for rule, description, title in given(flows):
        descriptions.setdefault(rule, {}).setdefault(description, []).append(title)
    return [clash(rule, descriptions[rule]) for rule in sorted(descriptions) if len(descriptions[rule]) > 1]


def given(flows):
    """Each description that a step gives to a spec ID, as the ID, the description and the flow's title."""
    for flow in flows:
        for step in flow['steps']:
            if step.get('description'):
                for rule in rules_of(step['name']):
                    yield rule, step['description'], flow['title']


def clash(rule, descriptions):
    """The ID's descriptions, each with the flows that give it, so the one to change is quick to find."""
    each = [f'"{description}" ({", ".join(dict.fromkeys(titles))})' for description, titles in descriptions.items()]
    return (f'{SPELLED.get(len(each), len(each))} descriptions for {rule}: {", ".join(each[:-1])} and {each[-1]}. '
            'Give one ID one description.')


def gaps(steps):
    """One line that counts the steps that name a spec ID without a description.

    A map on which no step is described gets no line: it isn't asked to describe any. A step counts in each flow
    that walks it, because each flow's test says what its own steps tell.
    """
    if not any(step.get('description') for step in steps):
        return []
    bare = [rules_of(step['name']) for step in steps if not step.get('description')]
    bare = [rules for rules in bare if rules]
    if not bare:
        return []
    named = sorted({rule for rules in bare for rule in rules})
    return [f'{counted(len(bare), "step")} {"names" if len(bare) == 1 else "name"} a spec ID without a description: '
            f'{", ".join(named)}.']
