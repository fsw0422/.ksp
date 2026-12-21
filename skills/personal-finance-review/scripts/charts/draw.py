"""Draw one chart spec to an image file with matplotlib.

Every picture has the same size, font and colors, so a chart looks the same wherever it is shown.
"""

from datetime import date
import math
import textwrap

import matplotlib

matplotlib.use("Agg")
from matplotlib import dates as mdates  # noqa: E402
from matplotlib import pyplot as plt  # noqa: E402
from matplotlib.patches import PathPatch, Rectangle  # noqa: E402
from matplotlib.path import Path as Outline  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

from . import style  # noqa: E402
from .numbers import compact, tick_label  # noqa: E402

plt.rcParams["font.family"] = "DejaVu Sans"  # ships with matplotlib, so it is the same on every computer
LEFT, RIGHT, KEY_WIDTH, COLUMN = 0.62, 0.3, 2.75, 0.78  # inches; a key is the list of parts beside a plot
KEY_CHARS = 44  # a name in a line chart's legend wraps after this many characters, so two columns fit the width


def frame(spec, key_rows=0):
    """A figure with the title, subtitle and notes in place. Returns it with the bottom and top of the plot area in inches."""
    fig = plt.figure(figsize=(style.WIDTH_IN, style.HEIGHT_IN), dpi=style.DPI, facecolor=style.SURFACE)
    x = LEFT / style.WIDTH_IN
    fig.text(x, 1 - 0.36 / style.HEIGHT_IN, spec["title"], fontsize=13, fontweight="bold", color=style.INK)
    fig.text(x, 1 - 0.60 / style.HEIGHT_IN, spec["subtitle"], fontsize=9, color=style.SECONDARY)
    lines = [line for note in spec.get("notes", []) for line in textwrap.wrap(note, 118)]
    for index, line in enumerate(reversed(lines)):
        fig.text(x, (0.13 + 0.15 * index) / style.HEIGHT_IN, line, fontsize=7.5, color=style.SECONDARY)
    return fig, 0.13 + 0.15 * len(lines) + 0.1, style.HEIGHT_IN - 0.82 - 0.24 * key_rows


def axes(fig, left, bottom, width, height):
    return fig.add_axes([left / style.WIDTH_IN, bottom / style.HEIGHT_IN, width / style.WIDTH_IN, height / style.HEIGHT_IN])


def quiet(ax, reach):
    """Hairline grid, no box, small gray tick labels, and a baseline at zero."""
    for side in ("top", "right", "left", "bottom"):
        ax.spines[side].set_visible(False)
    ax.grid(axis="y", color=style.GRID, linewidth=style.HAIRLINE)
    ax.set_axisbelow(True)
    ax.tick_params(length=0, labelsize=8.5, labelcolor=style.SECONDARY)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda value, _: tick_label(value, reach)))
    ax.axhline(0, color=style.BASELINE, linewidth=style.HAIRLINE, zorder=1.5)


def swatch(fig, x, y, hue):
    """A small colored square at a place given in inches."""
    side = 0.11
    fig.add_artist(Rectangle((x / style.WIDTH_IN, (y - side / 2) / style.HEIGHT_IN), side / style.WIDTH_IN, side / style.HEIGHT_IN,
                             transform=fig.transFigure, facecolor=style.HUES[hue], linewidth=0))


def key(fig, x, top, entries, width=KEY_WIDTH, columns=()):
    """A list of parts beside the plot: swatch, name and right-aligned figures. Returns the place of the next row."""
    def figure_x(index, count):
        return (x + width - COLUMN * (count - 1 - index)) / style.WIDTH_IN

    y = top
    for index, column in enumerate(columns):
        fig.text(figure_x(index, len(columns)), y / style.HEIGHT_IN, column, fontsize=8, color=style.SECONDARY, ha="right", va="center")
    y -= 0.26 if columns else 0
    for entry in entries:
        figures = entry.get("figures", [])
        room = width - 0.2 - COLUMN * len(figures)  # inches left for the name; a character takes about 0.075
        lines = textwrap.wrap(entry["label"], int(room / 0.075))
        y -= 0.07 * (len(lines) - 1)  # a name on two lines needs a taller row, with everything centered in it
        if entry.get("hue"):
            swatch(fig, x, y, entry["hue"])
        fig.text((x + 0.2) / style.WIDTH_IN, y / style.HEIGHT_IN, "\n".join(lines), fontsize=8.5, color=style.INK, va="center", linespacing=1.25)
        for index, figure in enumerate(figures):
            fig.text(figure_x(index, len(figures)), y / style.HEIGHT_IN, figure, fontsize=8.5, color=style.INK, ha="right", va="center")
        y -= 0.27 + 0.07 * (len(lines) - 1)
    return y


DOTTED = (0, (0.1, 2.2))  # round dots, in units of the line's width


def draw_line(spec, fig, bottom, top):
    ax = axes(fig, LEFT, bottom + 0.28, style.WIDTH_IN - LEFT - RIGHT, top - bottom - 0.28)
    days = [date.fromisoformat(day) for day in spec["x"]]
    known = [value for item in spec["series"] for value in item["values"] if value is not None]
    ends = []
    for item in spec["series"]:
        color = style.HUES[item["hue"]]
        values = [math.nan if value is None else value for value in item["values"]]
        first = forecast_start(item, spec["x"])
        look = {"linewidth": style.LINE, "solid_capstyle": "round", "solid_joinstyle": "round"}
        ax.plot(days[:first], values[:first], color=color, label=line_label(item), **look)
        if first < len(days):  # the forecast is dotted, and starts at the last final point, so the line has no break
            ax.plot(days[max(first - 1, 0):], values[max(first - 1, 0):], color=color, label="Forecast", linewidth=style.LINE,
                    linestyle=DOTTED, dash_capstyle="round", dash_joinstyle="round")
        last = max(index for index, value in enumerate(item["values"]) if value is not None)
        ax.plot([days[last]], [values[last]], "o", color=color,
                markersize=style.MARKER + style.GAP, markeredgecolor=style.SURFACE, markeredgewidth=style.GAP, zorder=3)
        ends.append((days[last], values[last]))
    quiet(ax, max(abs(value) for value in known))
    span = (days[-1] - days[0]).days or 1
    ax.set_xlim(mdates.date2num(days[0]) - span * 0.01, mdates.date2num(days[-1]) + span * 0.085)
    locator = mdates.AutoDateLocator(minticks=4, maxticks=9)
    ax.xaxis.set_major_locator(locator)
    ax.xaxis.set_major_formatter(mdates.ConciseDateFormatter(locator, show_offset=False))
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1.01), ncol=min(2, len(legend_labels(spec))), frameon=False, fontsize=8.5,
              labelcolor=style.SECONDARY, handlelength=1.6, borderaxespad=0, columnspacing=1.8)
    label_ends(ax, ends)


def line_label(item):
    """A line's name and return in the legend, wrapped so that two columns fit the width."""
    return textwrap.fill(", ".join(filter(None, [item["label"], item.get("return")])), KEY_CHARS)


def legend_labels(spec):
    """The legend's entries in order: each line, and "Forecast" after a line that has one."""
    return [entry for item in spec["series"]
            for entry in [line_label(item), *(["Forecast"] if forecast_start(item, spec["x"]) < len(spec["x"]) else [])]]


def line_key_rows(spec):
    """The text lines of the legend's taller column, which matplotlib fills top down, so the plot starts below it."""
    labels = legend_labels(spec)
    first = math.ceil(len(labels) / 2) if len(labels) > 1 else 1
    return max(sum(label.count("\n") + 1 for label in column) for column in (labels[:first], labels[first:] or [""]))


def forecast_start(item, days):
    """The place of the first forecast point of a line; the number of points when it has none."""
    start = item.get("forecast_from")
    return next((index for index, day in enumerate(days) if start and day >= start), len(days))


def label_ends(ax, ends):
    """A value beside each line's end, unless two ends are so close that the labels would collide."""
    heights = sorted(ax.transData.transform((mdates.date2num(day), value))[1] for day, value in ends)
    room = 13 / 72 * ax.figure.dpi
    if any(upper - lower < room for lower, upper in zip(heights, heights[1:])):
        return
    for day, value in ends:
        ax.annotate(compact(value), (day, value), xytext=(8, 0), textcoords="offset points", va="center", fontsize=8.5, color=style.INK)


def rounded_top(left, right, bottom, top, corner_x, corner_y):
    """A bar outline that is square at the baseline and rounded at its data end."""
    corner_y = min(corner_y, top - bottom)
    points = [(left, bottom), (left, top - corner_y), (left, top), (left + corner_x, top), (right - corner_x, top),
              (right, top), (right, top - corner_y), (right, bottom), (left, bottom)]
    codes = [Outline.MOVETO, Outline.LINETO, Outline.CURVE3, Outline.CURVE3, Outline.LINETO, Outline.CURVE3, Outline.CURVE3,
             Outline.LINETO, Outline.CLOSEPOLY]
    return Outline(points, codes)


def draw_stacked(spec, fig, bottom, top):
    width, height = style.WIDTH_IN - LEFT - RIGHT - KEY_WIDTH - 0.35, top - bottom - 0.3
    ax = axes(fig, LEFT, bottom + 0.3, width, height)
    count = len(spec["categories"])
    totals = [sum(item["values"][index] for item in spec["series"]) for index in range(count)]
    ax.set_xlim(-0.6, count - 0.4)
    ax.set_ylim(0, max(totals) * 1.1)
    quiet(ax, max(totals))
    x_per_point, y_per_point = count / (width * 72), max(totals) * 1.1 / (height * 72)
    half, gap = style.BAR / 2 * x_per_point, style.GAP * y_per_point
    for index in range(count):
        parts = [(item["hue"], item["values"][index]) for item in spec["series"] if item["values"][index] > 0]
        forecast = spec["categories"][index] in spec.get("forecast", ())  # a year in progress is drawn lighter
        base = 0.0
        for place, (hue, value) in enumerate(parts):
            color, end = style.light(hue) if forecast else style.HUES[hue], base + value
            if place == len(parts) - 1:
                outline = rounded_top(index - half, index + half, base, end, style.CORNER * x_per_point, style.CORNER * y_per_point)
                ax.add_patch(PathPatch(outline, facecolor=color, linewidth=0, zorder=2))
            else:  # a gap in the surface color separates touching parts; a part too thin for it keeps its full height
                shown = value - gap if value > 2 * gap else value
                ax.add_patch(Rectangle((index - half, base), 2 * half, shown, facecolor=color, linewidth=0, zorder=2))
            base = end
        ax.text(index, totals[index] + 4 * y_per_point, compact(totals[index]), ha="center", va="bottom", fontsize=8, color=style.INK)
    ax.set_xticks(range(count), spec["categories"])
    entries = [{"label": item["label"], "hue": item["hue"]} for item in reversed(spec["series"])]
    key(fig, LEFT + width + 0.4, top - 0.1, entries)


def draw_pie(spec, fig, bottom, top):
    size = top - bottom
    ax = axes(fig, LEFT - 0.3, bottom, size, size)
    slices, total = spec["slices"], sum(item["amount"] for item in spec["slices"])
    wedges, _ = ax.pie([item["amount"] for item in slices], colors=[style.HUES[item["hue"]] for item in slices], startangle=90,
                       counterclock=False, wedgeprops={"linewidth": style.GAP, "edgecolor": style.SURFACE})
    for wedge, item in zip(wedges, slices):
        if item["amount"] / total >= 0.07:  # a share is printed only where it fits inside the slice
            angle = math.radians((wedge.theta1 + wedge.theta2) / 2)
            ink = style.DARK_LABEL if item["hue"] in style.DARK_LABEL_ON else style.LABEL_ON_FILL
            ax.text(0.68 * math.cos(angle), 0.68 * math.sin(angle), f"{item['amount'] / total:.0%}", ha="center", va="center",
                    fontsize=8.5, color=ink)
    entries = [{"label": item["label"], "hue": item["hue"], "figures": [f"{item['amount']:,.0f}", f"{item['amount'] / total:.1%}"]}
               for item in slices]
    x = LEFT + size
    width = style.WIDTH_IN - RIGHT - x
    y = key(fig, x, top - 0.25, entries, width, columns=("Amount", "Share"))
    fig.add_artist(plt.Line2D([x / style.WIDTH_IN, (x + width) / style.WIDTH_IN], [(y + 0.14) / style.HEIGHT_IN] * 2,
                              color=style.GRID, linewidth=style.HAIRLINE))
    key(fig, x, y - 0.02, [{"label": "Total", "figures": [f"{total:,.0f}", "100.0%"]}], width)


def draw_bars(spec, fig, bottom, top):
    """Horizontal bars that can be below zero: the parts, a divider, then the totals."""
    rows = spec["bars"] + spec["totals"]
    places = list(range(len(spec["bars"]))) + [len(spec["bars"]) + 0.5 + index for index in range(len(spec["totals"]))]
    label_width = 1.75
    ax = axes(fig, LEFT + label_width, bottom + 0.1, style.WIDTH_IN - LEFT - label_width - RIGHT - 0.5, top - bottom - 0.2)
    values = [row["value"] for row in rows]
    low, high = min(0, min(values)), max(0, max(values))
    room = (high - low) * 0.14
    ax.set_xlim(low - (room if low < 0 else 0), high + room)
    ax.set_ylim(places[-1] + 0.6, -0.6)
    for side in ("top", "right", "left", "bottom"):
        ax.spines[side].set_visible(False)
    ax.grid(axis="x", color=style.GRID, linewidth=style.HAIRLINE)
    ax.set_axisbelow(True)
    ax.tick_params(length=0, labelsize=8.5, labelcolor=style.SECONDARY)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda value, _: tick_label(value, max(abs(low), high))))
    ax.axvline(0, color=style.BASELINE, linewidth=style.HAIRLINE, zorder=1.5)
    ax.barh(places, values, height=0.62, color=[style.HUES[row["hue"]] for row in rows], linewidth=0, zorder=2)
    for place, row in zip(places, rows):  # the forecast end of a bar, in the lighter color
        if row.get("forecast"):
            ax.barh(place, row["forecast"], left=row["value"] - row["forecast"], height=0.62, color=style.light(row["hue"]), linewidth=0, zorder=2.1)
    ax.axhline(len(spec["bars"]) - 0.25, color=style.GRID, linewidth=style.HAIRLINE)
    pad = (high - low) * 0.012
    for place, row in zip(places, rows):
        text = ("+" if row["value"] > 0 else "") + compact(row["value"])
        ax.text(row["value"] + (pad if row["value"] >= 0 else -pad), place, text, va="center", fontsize=8,
                ha="left" if row["value"] >= 0 else "right", color=style.INK)
    ax.set_yticks(places, [row["label"] for row in rows])
    for label, row in zip(ax.get_yticklabels(), rows):
        label.set_color(style.INK)
        label.set_fontweight("bold" if row in spec["totals"] else "normal")


DRAWERS = {"bars": (draw_bars, 0), "line": (draw_line, line_key_rows), "stacked_bar": (draw_stacked, 0), "pie": (draw_pie, 0)}


def draw(spec, path):
    """Write one chart to path; the file ending chooses PNG or SVG."""
    drawer, key_rows = DRAWERS[spec["kind"]]
    fig, bottom, top = frame(spec, key_rows(spec) if callable(key_rows) else key_rows)
    drawer(spec, fig, bottom, top)
    fig.savefig(path, dpi=style.DPI, facecolor=style.SURFACE)
    plt.close(fig)
