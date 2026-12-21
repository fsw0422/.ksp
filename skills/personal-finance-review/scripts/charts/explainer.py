"""How the comparison page counts gains: short sections, each with an example, shown in a dialog on request.

The examples use made-up round amounts, never the user's own figures, so the text stays true after every redraw.
"""


def money(amount, currency):
    return f"{amount:,} {currency}"


def tax_section(basis, currency):
    if basis == "before_tax":
        return {"title": "Taxes",
                "text": "Recorded taxes are added back to your side, and the benchmark pays none. This is a rough view before tax, "
                        "not a history without tax.",
                "example": f"Tax of {money(500, currency)} withheld on a sale is added back, so your gain stays as if it was never paid."}
    return {"title": "Taxes",
            "text": "Tax comes off on the day it is paid: when the broker withholds it, or when a tax return settles it. "
                    "A refund adds it back. The benchmark pays its own tax under the same rules.",
            "example": f"Tax of {money(500, currency)} on a sale lowers a gain of +{money(2_000, currency)} to "
                       f"+{money(1_500, currency)} on the day it is paid. Those {money(500, currency)} no longer grow."}


def forecast_section(currency):
    return {"title": "Forecast, the dotted and lighter parts",
            "text": "Tax for a year is final only with its tax assessment. Until then, the tax that banks and brokers took in "
                    "that year can still change, such as when the assessment gives some of it back. So from the first day of "
                    "such a year your line is dotted, and that tax is lighter in the Taxes bar. The amounts are the recorded "
                    "ones: nothing is estimated. The benchmark is a plan worked out by the rules, so it has no forecast.",
            "example": f"A bank takes {money(500, currency)} of tax in a year that has no assessment yet. The Taxes bar shows "
                       f"those {money(500, currency)} lighter. If the assessment later gives {money(100, currency)} back, "
                       f"your gain rises by {money(100, currency)} on the day it is paid."}


def explainer(basis, currency, benchmark, forecast=False):
    """The sections of the "How gains are counted" dialog: a title, a rule in plain words, and an example each.

    forecast adds the section on the dotted and lighter parts, for a result that has years without an assessment.
    """
    c = currency
    return {
        "title": "How gains are counted",
        "sections": [
            {"title": "Gain",
             "text": "Gain is what everything is worth on a day, minus the net money you paid in.",
             "example": f"You pay in {money(10_000, c)}. Later it is worth {money(11_500, c)}. Gain: +{money(1_500, c)}."},
            {"title": "Net money paid in",
             "text": "Money that came in from outside, minus money that left to the outside, such as a transfer to your bank "
                     "or a card payment. Buying and selling inside an account does not change it, and neither do gains, "
                     "interest or dividends.",
             "example": f"You pay in {money(10_000, c)} and pay {money(500, c)} by card from the account. "
                        f"Net money paid in: {money(9_500, c)}."},
            {"title": "Selling and buying again",
             "text": "A sale turns a holding into cash, so the value and the gain stay the same that day. The gain is now "
                     "realized, which means fixed. Buying again with that money brings no new money in: the new holding "
                     "starts at what it cost, and only its later price moves change the gain.",
             "example": f"{money(10_000, c)} in a fund grows to {money(12_000, c)}: +{money(2_000, c)}. You sell it: "
                        f"{money(12_000, c)} in cash, still +{money(2_000, c)}. You buy another fund with it, and it rises "
                        f"to {money(12_600, c)}: +{money(2_600, c)}."},
            tax_section(basis, c),
            *([forecast_section(c)] if forecast else []),
            {"title": "The benchmark line",
             "text": f"{benchmark} gets the same money on the same days as you, and follows its own plan with it. Its gain "
                     "uses the same net money paid in, so the gap between the two lines is what your own choices added or cost.",
             "example": f"Both sides get {money(1_000, c)} on the same day. If the benchmark's part is worth {money(1_080, c)} "
                        f"at the month end and yours {money(1_050, c)}, the gap is {money(30, c)}."},
            {"title": "Percent beside each name",
             "text": "It is money-weighted: each deposit counts only from the day it arrived. A period longer than a year "
                     "shows a rate per year. A year or less shows the return over that period itself.",
             "example": f"{money(1_000, c)} paid in on 2 January is worth {money(1_050, c)} at the year end: +5.0% in this "
                        f"period. Add {money(1_000, c)} paid in on 1 December that is still worth {money(1_000, c)}: the "
                        "return drops only to about +4.6%, not to +2.5%, because that money was in for one month."},
            {"title": "One year",
             "text": "Choosing a year shows how the gain changed in it: the gain at its end minus the gain at the end of "
                     "the year before. A year whose start value is not known is shown together with the year before it.",
             "example": f"+{money(20_000, c)} at the end of 2023 and +{money(58_000, c)} at the end of 2024: "
                        f"2024 shows +{money(38_000, c)}."},
            {"title": "Gain by kind of investment",
             "text": "Each kind holds what its sales made or lost, what is still held minus what it cost, and its dividends. "
                     "Interest on cash, fees and taxes are bars of their own. The bars add up to your total.",
             "example": f"A world ETF up {money(900, c)}, a bond ETF sold at a {money(150, c)} loss and {money(200, c)} tax: "
                        f"ETFs +900, Bonds −150, Taxes −200, total +{money(550, c)}."},
            {"title": "Gaps in your line",
             "text": "A month end where a value is not known is left empty, never shown as zero. The note under the chart "
                     "says which account and why.",
             "example": "An old broker known only by its year-end statements shows a point at each year end and none between."},
        ],
    }
