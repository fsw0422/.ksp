"""Colors and sizes shared by every chart.

The hues are a documented, validated palette. CLASHES lists the pairs that its validator fails as neighbours:
too alike for colour-blind readers or for everyone. Parts that can touch must never get such a pair.
"""

HUES = {"blue": "#257de0", "orange": "#f47230", "aqua": "#00b894", "yellow": "#f2a600", "magenta": "#ee7fac",
        "green": "#008a17", "violet": "#6a4ce2", "red": "#ec4647", "other": "#9c9c9c",
        "black": "#191919", "brown": "#6b3a12"}  # these two only for the ninth and tenth line of one graph
CLASHES = {frozenset(pair) for pair in (
    ("blue", "violet"), ("orange", "yellow"), ("orange", "magenta"), ("orange", "green"), ("orange", "red"),
    ("aqua", "magenta"), ("magenta", "red"))}
ANY_NEIGHBOURS = ("blue", "aqua", "yellow", "green", "red")  # every pair of these passes, so any two may touch
DARK_LABEL_ON = {"yellow"}  # a label inside this fill is near-black; inside the others it is white

SURFACE, INK, SECONDARY, GRID, BASELINE = "#ffffff", "#191919", "#666666", "#e7e7e7", "#c2c2c2"
LABEL_ON_FILL, DARK_LABEL = "#ffffff", "#0b0b0b"
FORECAST_TINT = 0.55  # the share of white in the color of a forecast part, which is not final yet


def light(hue):
    """The lighter color of a hue's forecast part: the hue mixed with white."""
    channels = [int(HUES[hue][at:at + 2], 16) for at in (1, 3, 5)]
    return "#" + "".join(f"{round(channel + (255 - channel) * FORECAST_TINT):02x}" for channel in channels)


# Sizes in points; 0.75 pt is one screen pixel when the image is shown at its natural size.
WIDTH_IN, HEIGHT_IN, DPI = 8.0, 4.5, 200
HAIRLINE, LINE, GAP, CORNER, BAR, MARKER = 0.75, 1.5, 1.5, 3.0, 18.0, 6.0
