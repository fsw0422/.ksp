"""How far the US stock market is from its own normal, worked out from first-hand series, and how dear the dollar is for
a euro investor who holds it. Needs only the standard library.

Each model compares today's value with its history, in standard deviations, and says how old its newest figure is.
It describes prices in general. It never says what to buy or sell.
"""

from datetime import date
import math
from statistics import fmean, pstdev

from finance_checks import InputError

START = "1950-01"  # the history each normal is taken from
BANDS = ((2.0, "strongly overvalued"), (1.0, "overvalued"), (-1.0, "fairly valued"), (-2.0, "undervalued"))
FULL_MONTH = 15  # trading days of a month a fund needs, for its ratio to the index to count
MAX_AGE = {"daily": 7, "monthly": 45, "quarterly": 190}  # days, after which a model's newest figure counts as stale
PPP_LAG = 2  # years that the newest purchasing-power figure may lag today's, before it counts as stale
DOLLAR = "The dollar against its purchasing-power value"
LEFT_OUT = [
    {"label": "Junk bond spreads", "why": "The index belongs to ICE and is published through FRED, which refuses a shell."},
    {"label": "Price against sales", "why": "S&P's sales figures are not published as a free series."},
    {"label": "Margin debt", "why": "It needs the market's total value for each month, which no free first-hand source gives."},
    {"label": "Leading indicator, state indexes, policy uncertainty, consumer confidence",
     "why": "Each belongs to one publisher, some behind a paywall, and none measures prices."},
]


def rating(deviation):
    return next((label for floor, label in BANDS if deviation > floor), "strongly undervalued")


def month_end(month, today):
    """The last day of a month such as 2026-12. A month still running counts from its first day, since its figure is of some day before today."""
    year, number = (int(part) for part in month.split("-"))
    last = date.fromordinal(date(year + number // 12, number % 12 + 1, 1).toordinal() - 1)
    return last if last <= today else date(year, number, 1)


def quarter_end(quarter, today):
    year, number = quarter.split("-Q")
    return month_end(f"{year}-{int(number) * 3:02d}", today)


def from_mean(values):
    """How many standard deviations the last value is from the mean of them all, and that mean."""
    mean, spread = fmean(values), pstdev(values)
    if not spread:
        raise InputError("A series that never moves has no normal range")
    return (values[-1] - mean) / spread, mean


def from_trend(values):
    """The same against a straight line through evenly spaced values, and the line's last value."""
    count, middle, mean = len(values), (len(values) - 1) / 2, fmean(values)
    slope = sum((index - middle) * (value - mean) for index, value in enumerate(values)) / sum((index - middle) ** 2 for index in range(count))
    gaps = [value - (mean + slope * (index - middle)) for index, value in enumerate(values)]
    spread = pstdev(gaps)
    if not spread:
        raise InputError("A series that sits on its trend has no normal range")
    return gaps[-1] / spread, values[-1] - gaps[-1]


def following(month):
    year, number = (int(part) for part in month.split("-"))
    return f"{year + number // 12}-{number % 12 + 1:02d}"


def with_daily_price(shiller, daily):
    """Shiller's rows, ending with the S&P 500 of the newest day that an S&P 500 fund has a price for.

    Shiller gives one price a month: a full month's is the average of its days, and the running month's is of the day he
    last updated his file. A fund that follows the index has a price every day. So the index of its newest day is that
    price times the index's ratio to the fund over the last full month. Without enough days of that month, nothing changes."""
    rows, newest = shiller["rows"], daily["rows"][-1]
    month, last = newest["day"][:7], shiller["rows"][-1]
    full = [row for row in rows if row["month"] < month][-1]
    closes = [row["close"] for row in daily["rows"] if row["day"][:7] == full["month"]]
    if month not in (last["month"], following(last["month"])) or len(closes) < FULL_MONTH:
        return shiller
    price = newest["close"] * full["price"] / fmean(closes)
    moved = {**last, "month": month, "price": price, "cape": last["cape"] and last["cape"] * price / last["price"], "earnings": None, "day": newest["day"],
             "note": f"The S&P 500 of {newest['day']} is an estimate, {price:,.0f}, from the daily price of {daily['fund']}, "
                     f"since Shiller's newest price is of {last['month']}."}
    return {**shiller, "rows": rows[:len(rows) - (last["month"] == month)] + [moved]}


def dated(row, today):
    """When a Shiller row's price is from: its day once a daily price moved it there, else its month."""
    if "day" in row:
        return {"as_of": date.fromisoformat(row["day"]), "cadence": "daily", "estimate": True}
    return {"as_of": month_end(row["month"], today), "cadence": "monthly"}


def noted(*notes):
    notes = [note for note in notes if note]
    return {"note": " ".join(notes)} if notes else {}


def gauge(ident, label, shown, normal, how, as_of, cadence, source, today, **more):
    age = (today - as_of).days
    return {"id": ident, "label": label, "shown": shown, "normal": normal, "how": how, "as_of": as_of.isoformat(), "age_days": age,
            "stale": age > MAX_AGE[cadence], "updated": cadence, "source": source, **more}


def priced(ident, label, deviation, value, **rest):
    """A price model. value is the plain number behind `shown`, which an outlook's yardstick can take as its own."""
    return gauge(ident, label, deviation=f"{deviation:.2f}", rating=rating(deviation), value=value, **rest)


def cape(shiller, today):
    rows = [row for row in shiller["rows"] if row["cape"] is not None]
    deviation, mean = from_mean([row["cape"] for row in rows])
    return priced("cape", "Price against 10 years of profits (CAPE)", deviation, f"{rows[-1]['cape']:.1f}", shown=f"{rows[-1]['cape']:.1f}", normal=f"{mean:.1f}",
                  how=f"The S&P 500's price divided by its average real profit of the last 10 years, against its average since {START[:4]}.",
                  source=shiller["source"], today=today, **dated(rows[-1], today), **noted(rows[-1].get("note")))


def mean_reversion(shiller, today):
    rows, latest_prices = shiller["rows"], shiller["rows"][-1]["cpi"]
    deviation, trend = from_trend([math.log(row["price"] * latest_prices / row["cpi"]) for row in rows])
    return priced("mean_reversion", "S&P 500 against its long-term trend", deviation, f"{rows[-1]['price']:.0f}", shown=f"{rows[-1]['price']:,.0f}", normal=f"{math.exp(trend):,.0f}",
                  how=f"The S&P 500 in today's money against the steady growth line through its prices since {START[:4]}.",
                  source=shiller["source"], today=today, **dated(rows[-1], today), **noted(rows[-1].get("note")))


def yield_gap(shiller, treasury, today):
    """Profits as a share of the price, minus the 10-year Treasury yield. A low gap means stocks are dear against bonds."""
    rows = shiller["rows"]
    known = [row for row in rows if row["earnings"] is not None]
    gaps = [row["earnings"] / row["price"] * 100 - row["yield"] for row in known]
    latest = rows[-1]
    gaps.append(known[-1]["earnings"] / latest["price"] * 100 - treasury["rows"][-1]["ten_years"])  # the newest price and yield
    deviation, mean = from_mean(gaps)
    return priced("yield_gap", "Stocks' profit yield minus the 10-year Treasury yield", -deviation, f"{gaps[-1]:.2f}", shown=f"{gaps[-1]:+.2f} points", normal=f"{mean:+.2f} points",
                  how="A year of S&P 500 profits as a share of its price, minus what a 10-year US government bond pays. "
                      "Below normal means stocks pay little extra over bonds.",
                  source=shiller["source"], today=today, **dated(latest, today),
                  **noted(f"Profits are those of the year to {known[-1]['month']}, the newest published.", latest.get("note")))


def buffett(equities, shiller, today):
    """The value of all US companies' shares against a year of US output, against its own rising trend."""
    rows = equities["rows"]
    ratios = [row["equities"] / sum(past["gdp"] for past in rows[index - 3:index + 1]) for index, row in enumerate(rows) if index >= 3]
    months = {row["month"]: row["price"] for row in shiller["rows"]}
    year, number = rows[-1]["quarter"].split("-Q")
    then, now = months.get(f"{year}-{int(number) * 3:02d}"), shiller["rows"][-1]
    moved = bool(then) and now["month"] > f"{year}-{int(number) * 3:02d}"
    if moved:  # bring the last quarter's share values to the newest month with the S&P 500's move since
        ratios.append(ratios[-1] * now["price"] / then)
    deviation, trend = from_trend([math.log(ratio) for ratio in ratios])
    quarter = rows[-1]["quarter"].replace("-", " ")
    when = {**dated(now, today), "estimate": True, **noted(f"The Fed's figures end with {quarter}; moved to {now.get('day', now['month'])} "
                                                           "with the S&P 500's change since.", now.get("note"))} if moved else \
           {"as_of": quarter_end(rows[-1]["quarter"], today), "cadence": "quarterly"}
    return priced("buffett", "Value of all US shares against US output (Buffett indicator)", deviation, f"{ratios[-1] * 100:.0f}", shown=f"{ratios[-1]:.0%} of GDP",
                  normal=f"{math.exp(trend):.0%} of GDP", how=buffett.__doc__, source=equities["source"], today=today, **when)


def yield_curve(treasury, today):
    """Inverted, short rates above long ones, has come before almost every US recession."""
    rows = treasury["rows"]
    last = date.fromisoformat(rows[-1]["day"])
    year = [row for row in rows if (last - date.fromisoformat(row["day"])).days <= 365]
    inverted = sum(row["ten_years"] < row["three_months"] for row in year)
    gap = rows[-1]["ten_years"] - rows[-1]["three_months"]
    level = "high" if gap < 0 else "raised" if inverted else "normal"
    notes = {"high": "Inverted now.", "raised": f"Not inverted now, but it was on {inverted} of the last year's trading days. Recessions have often started after the curve turned back.",
             "normal": "Not inverted now, nor on any trading day of the last year."}
    return gauge("yield_curve", "Yield curve: 10-year minus 3-month Treasury", f"{gap:+.2f} points", "above 0", yield_curve.__doc__, last, "daily",
                 treasury["source"], today, rating=f"{level} recession risk", level=level, note=notes[level])


def sahm(unemployment, today):
    """The Sahm rule: a rise of 0.5 points in the three-month average, from its low of the year before, has marked the start of every US recession since 1970."""
    rates = [row["rate"] for row in unemployment["rows"]]
    if len(rates) < 15:
        raise InputError("The Sahm rule needs 15 months of unemployment rates")
    averages = [fmean(rates[index - 2:index + 1]) for index in range(2, len(rates))]
    rise = averages[-1] - min(averages[-13:-1])
    level = "high" if rise >= 0.5 else "raised" if rise >= 0.3 else "normal"
    return gauge("sahm", "Unemployment's rise (Sahm rule)", f"{rise:+.2f} points", "below 0.50", sahm.__doc__, month_end(unemployment["rows"][-1]["month"], today),
                 "monthly", unemployment["source"], today, rating=f"{level} recession risk", level=level,
                 note=f"US unemployment was {rates[-1]:.1f}% in {unemployment['rows'][-1]['month']}.")


def vix(fear, today):
    """The swings that option prices expect over the next 30 days. High means fear, low means calm, which often comes before falls."""
    closes = [row["close"] for row in fear["rows"]] + [fear["latest"]["close"]]
    deviation, mean = from_mean(closes)
    mood = "fearful" if deviation > 1 else "complacent" if deviation < -1 else "neutral"
    return gauge("vix", "Expected swings (VIX)", f"{closes[-1]:.1f}", f"{mean:.1f}", vix.__doc__, date.fromisoformat(fear["latest"]["day"]), "daily", fear["source"], today,
                 deviation=f"{deviation:.2f}", rating=mood, level={"fearful": "raised", "complacent": "raised"}.get(mood, "normal"))


def dollar(currency, today):
    """How much more a dollar costs than the rate at which a basket costs the same in both places (purchasing-power
    parity), against its own average since 1999. Above normal means the dollar is dear: US assets cost a euro investor
    more, and lose in euros if the dollar falls back. Gaps can last a decade or more, so it is a poor timer."""
    years = {}
    for row in currency["months"]:
        years.setdefault(row["month"][:4], []).append(row["rate"])
    parity = {row["year"]: 1 / row["euros_per_dollar"] for row in currency["ppp"]}  # dollars per euro
    full = [year for year in sorted(parity) if len(years.get(year, [])) == 12]
    newest, latest = max(parity), currency["latest"]
    gaps = [100 * (parity[year] / fmean(years[year]) - 1) for year in full] + [100 * (parity[newest] / latest["rate"] - 1)]
    deviation, mean = from_mean(gaps)
    found = priced("dollar", DOLLAR, deviation, f"{gaps[-1]:.1f}", shown=f"{gaps[-1]:+.0f}%", normal=f"{mean:+.0f}%", how=dollar.__doc__,
                   as_of=date.fromisoformat(latest["day"]), cadence="daily", source=currency["source"], today=today,
                   also={"label": "Purchasing-power parity: World Bank", "url": currency["ppp_source"]},
                   note=f"One euro bought {latest['rate']:.4f} dollars on {latest['day']}; at purchasing-power parity it would buy {parity[newest]:.3f}, "
                        f"by the World Bank's figure for Germany of {newest}, its newest, since it gives none for the euro area. "
                        f"The normal is the average of {full[0]} to {full[-1]}, each year at its average rate.")
    if int(newest) < today.year - PPP_LAG:
        found["stale"] = True
    return found


def currency_group(series, today):
    """The dollar's gauge, or why the card leaves it out. It never holds up the US models."""
    currency = series.get("currency")
    if not currency:
        return [], []
    try:
        if currency.get("failed"):
            raise InputError(f"not fetched: {currency['failed']}")
        return [{"id": "currency", "label": "The dollar, for a euro investor", "gauges": [dollar(currency, today)]}], []
    except (InputError, KeyError, IndexError, TypeError, ValueError, ZeroDivisionError) as exc:
        return [], [{"label": DOLLAR, "why": f"Left out this time: {exc}"}]


def trimmed(series):
    """The Shiller rows the normals are taken from."""
    return {**series, "rows": [row for row in series["rows"] if row["month"] >= START]}


def rate(series, as_of):
    """Every model's value, normal, distance and age on one day, and the average distance of the price models."""
    today = date.fromisoformat(as_of)
    try:
        shiller = trimmed(series["shiller"])
        if (series.get("daily") or {}).get("rows"):
            shiller = with_daily_price(shiller, series["daily"])
        prices = [cape(shiller, today), mean_reversion(shiller, today), buffett(series["equities"], shiller, today),
                  yield_gap(shiller, series["treasury"], today)]
        economy = [yield_curve(series["treasury"], today), sahm(series["unemployment"], today)]
        mood = [vix(series["vix"], today)]
    except (KeyError, IndexError, TypeError, ValueError, ZeroDivisionError) as exc:
        if isinstance(exc, InputError):
            raise
        raise InputError(f"The series do not have what the models need: {exc!r}") from exc
    average = fmean(float(model["deviation"]) for model in prices)
    currency, missing = currency_group(series, today)
    return {
        "as_of": as_of, "fetched_on": series.get("fetched_on"), "market": "US stocks",
        "overall": {"deviation": f"{average:.2f}", "rating": rating(average), "models": len(prices), "stale": sum(model["stale"] for model in prices)},
        "bands": [{"above": floor, "label": label} for floor, label in BANDS] + [{"above": None, "label": "strongly undervalued"}],
        "groups": [{"id": "prices", "label": "Prices against their own history", "gauges": prices},
                   {"id": "recession", "label": "Recession signals", "gauges": economy},
                   {"id": "mood", "label": "Mood", "gauges": mood}] + currency,
        "left_out": missing + LEFT_OUT,
        "not_advice": "Describes prices in general. Expensive markets can stay expensive for years, so this is no signal to buy or sell.",
    }
