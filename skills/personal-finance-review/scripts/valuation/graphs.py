"""The graph of each model: its figure over the last years, with its normal as a dashed line. The normal itself is taken from
the whole history.

A period is a month, or a day for the newest figure. A quarter is named by its last month, so that all periods sort as text."""

YEARS = 11  # full years before the newest one, so the page can show the last ten
HINDSIGHT = ("The end of each quarter, and the newest day. Every reading is against today's normal, which is taken from the whole history. "
             "So it is not what the models would have said back then.")


def points(periods, values, places):
    """[period, value] pairs of the last years, oldest first. Two figures of one period leave the later one."""
    start = str(int(periods[-1][:4]) - YEARS)
    return [[period, round(value, places)] for period, value in dict(zip(periods, values)).items() if period >= start]


def bands(mean, spread, places=1, suffix="", words=((1, "overvalued above"), (2, "strongly overvalued above")), name="average"):
    """The normal, and where a word begins, counted in standard deviations from it."""
    level = lambda value, label: {"value": round(value, places), "label": f"{label} {value:.{places}f}{suffix}"}
    return [level(mean, name)] + [level(mean + count * spread, label) for count, label in words]


def graph(title, source, series, places=1, **more):
    """series holds (name, periods, values) for each line."""
    return {"title": title, "kind": "line", "sources": [source], "places": places,
            "series": [{"label": name, "points": points(periods, values, places)} for name, periods, values in series], **more}


def average_graph(pasts, newest, average, sources):
    """The mean distance of the price models at each quarter's end that all of them have, then the newest day's.
    pasts holds each model's distances as {period: standard deviations}."""
    shared = sorted(month for month in set.intersection(*map(set, pasts)) if len(month) == 7 and month < newest[:7])
    means = [sum(past[month] for past in pasts) / len(pasts) for month in shared]
    return {**graph("Average of the price models", sources[0], [("Average", [*shared, newest], [*means, average])], 2,
                    measure="Standard deviations from normal, the average of the price models.", note=HINDSIGHT,
                    levels=[{"value": 1, "label": "overvalued above 1"}, {"value": 2, "label": "strongly overvalued above 2"}, {"value": -1, "label": "undervalued below -1"}]),
            "sources": list(dict.fromkeys(sources))}
