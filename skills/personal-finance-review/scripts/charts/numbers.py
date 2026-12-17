"""Short number labels for charts."""

MINUS = "\u2212"


def compact(value):
    """A value label: 922, 9,500, 60.3K, 1.25M."""
    size = abs(value)
    text = f"{value / 1e6:.2f}M" if size >= 1e6 else f"{value / 1e3:.1f}K" if size >= 1e4 else f"{value:,.0f}"
    return text.replace("-", MINUS)


def tick_label(value, reach):
    """An axis tick in the axis's one style: in full when the axis stays below 10,000, else in thousands or millions."""
    if value == 0:
        return "0"
    text = f"{value / 1e6:g}M" if reach >= 1e6 else f"{value / 1e3:g}K" if reach >= 1e4 else f"{value:,.0f}"
    return text.replace("-", MINUS)
