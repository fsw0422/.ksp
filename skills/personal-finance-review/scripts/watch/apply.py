"""Write fetched readings and release days into an outlook input, and say what is left for a search.

Only what was read today changes: a line whose figure could not be fetched keeps its last readings and their dates,
so it never looks checked when it was not, and never comes off by a failure."""

from datetime import date

KEPT = 3  # readings shown for a line, or as many as it needs in a row
DAYS_BETWEEN_SEARCHES = 7
MONDAY = 0


def wanted(model):
    """The series its lines and alarms name, and the releases its facts name."""
    checked = [check.get("series") for item in (model.get("events") or []) + (model.get("alarms") or []) for check in item.get("checks") or []]
    return sorted({name for name in checked + [fact.get("release") for fact in model.get("facts") or []] if name})


def starts(period):
    """The first day of a reading's day, month or quarter: 2030-03-04, 2030-03 or 2030-Q1."""
    if "Q" in period:
        return date(int(period[:4]), 3 * int(period[-1]) - 2, 1)
    return date.fromisoformat(period if len(period) == 10 else f"{period}-01")


def read_checks(item, series, as_of):
    """Give each check of a line or alarm its newest readings. True when every one of them was read."""
    done, today = True, date.fromisoformat(as_of)
    for check in item.get("checks") or []:
        rows = [row for row in (series.get(check.get("series")) or {}).get("rows") or [] if starts(row["date"]) <= today]
        if not rows:
            done = False
            continue
        found = series[check["series"]]
        check.update({"recent": rows[-max(KEPT, check.get("times", 1)):], "source": found["source"]})
        check.setdefault("what", found["what"])
        check.setdefault("unit", found["unit"])
    return done


def release_days(fact, release, as_of):
    """The release a fact's figure can come from now, and the next one. A calendar that lists only the days ahead
    still tells when one has passed: the day saved as next is then the newest release."""
    latest, passed = release.get("latest"), fact.get("next_release")
    if latest is None and passed and passed <= as_of:
        latest = passed
    if latest:
        fact["release_latest"] = latest
    fact["next_release"] = release.get("next")


def apply(model, fetched, last_search=None):
    """The input with today's readings and release days, and the report of what the run still has to look up."""
    as_of, series, releases = model["as_of"], fetched.get("series") or {}, fetched.get("releases") or {}
    read, unread = [], []
    for item in model.get("events") or []:
        if not item.get("checks") or item.get("retired"):
            continue
        if read_checks(item, series, as_of):
            item["checked_on"] = as_of
            read.append(item["id"])
        else:
            unread.append(item["id"])
    alarms_unread = [item["id"] for item in model.get("alarms") or [] if not read_checks(item, series, as_of)]
    for fact in model.get("facts") or []:
        if fact.get("release") in releases:
            release_days(fact, releases[fact["release"]], as_of)
            fact["checked_on"] = as_of
    due = [{"label": fact["label"], "release": fact["release"], "out_since": fact["release_latest"], "has": fact.get("release_taken")}
           for fact in model.get("facts") or [] if fact.get("release") and fact.get("release_latest") and fact.get("release_taken") != fact["release_latest"]]
    today = date.fromisoformat(as_of)
    since = (today - date.fromisoformat(last_search)).days if last_search else None
    weekly = ("no search for new lines is on record" if since is None else "it is Monday" if today.weekday() == MONDAY and since > 0
              else f"the last search for new lines was {since} days ago" if since >= DAYS_BETWEEN_SEARCHES else None)
    return model, {
        "as_of": as_of, "lines_read": read, "lines_not_read": unread, "alarms_not_read": alarms_unread,
        "facts_to_look_up": due, "failed": fetched.get("failed") or {},
        "lines_for_a_search": [{"id": item["id"], "label": item["label"]} for item in model.get("events") or []
                               if not item.get("checks") and not item.get("retired") and not item.get("proposed")],
        "weekly_search": {"due": weekly is not None, "why": weekly},
    }
