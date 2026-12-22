"""The graph of each model: its figure over the last years, with dashed lines for its normal and for where each word begins,
such as "overvalued". Both are taken from the whole history.

A period is a month, or a day for the newest figure. A quarter is named by its last month, so that all periods sort as text."""

VALUED = ((1, "overvalued", "overvalued"), (2, "strongly overvalued", "strongly overvalued"),
          (-1, "undervalued", "undervalued"), (-2, "strongly undervalued", "strongly undervalued"))
YEARS = 11  # full years before the newest one, so the page can show the last ten
HINDSIGHT = ("The end of each quarter, and the newest day. Every reading is against today's normal, which is taken from the whole history. "
             "So it is not what the models would have said back then.")


def points(periods, values, places):
    """[period, value] pairs of the last years, oldest first. Two figures of one period leave the later one."""
    start = str(int(periods[-1][:4]) - YEARS)
    return [[period, round(value, places)] for period, value in dict(zip(periods, values)).items() if period >= start]


def threshold(value, word, tone, side, label, **more):
    """Where a word begins. Past it, on its side, the graph's line takes the color of its tone. A later one in a graph's list wins."""
    return {"value": value, "label": label, "word": word, "tone": tone, "side": side, **more}


def thresholds(at, places=1, suffix="", words=VALUED, normal="average", sign=1, periods=None):
    """The normal, then where each word begins. words holds (standard deviations, word, tone).

    at gives the figure that many standard deviations from normal: one number, or with periods, one for each of them. sign is -1
    where a low figure counts as dear. The page leaves out a line for "undervalued" that the graph never reaches."""
    def placed(count):
        found = at(count)
        last = found[-1] if periods else found
        curve = {"points": points(periods, found, places + 2)} if periods else {}
        return round(last, places + 2), f"{last:,.{places}f}{suffix}{' today' if periods else ''}", curve

    value, text, curve = placed(0)
    lines = [{"value": value, "label": f"{normal} {text}", **curve}]
    for count, word, tone in words:
        side = "above" if count * sign > 0 else "below"
        value, text, curve = placed(count * sign)
        lines.append(threshold(value, word, tone, side, f"{word} {side} {text}", **curve, **({"rare": True} if "undervalued" in word else {})))
    return lines


def graph(title, source, series, places=1, **more):
    """series holds (name, periods, values) for each line. The points keep two more places than the page shows, so the newest one
    is on the same side of a threshold as the model's own word."""
    return {"title": title, "kind": "line", "sources": [source], "places": places,
            "series": [{"label": name, "points": points(periods, values, places + 2)} for name, periods, values in series], **more}


def average_graph(pasts, newest, average, sources):
    """The mean distance of the price models at each quarter's end that all of them have, then the newest day's.
    pasts holds each model's distances as {period: standard deviations}."""
    shared = sorted(month for month in set.intersection(*map(set, pasts)) if len(month) == 7 and month < newest[:7])
    means = [sum(past[month] for past in pasts) / len(pasts) for month in shared]
    return {**graph("Average of the price models", sources[0], [("Average", [*shared, newest], [*means, average])], 2,
                    measure="Standard deviations from normal, the average of the price models.", note=HINDSIGHT,
                    levels=thresholds(lambda count: count, 0, normal="normal")),
            "sources": list(dict.fromkeys(sources))}
