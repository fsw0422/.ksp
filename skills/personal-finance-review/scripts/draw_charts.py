#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["matplotlib>=3.8"]
# ///
"""Draw the standard charts of a result as image files, so that they look the same in every app.

    uv run scripts/draw_charts.py result.json --output-dir charts

It needs matplotlib, which uv installs for the run. The result decides the charts:
- a comparison (portfolio_model.py): gain-by-month, a line for you and one for the benchmark, gain-by-group,
  bars of your gain by kind of investment with both totals, and held-<account>, a pie of what each account holds
  at the valuation date, cash included, and the page comparison.html: the lines, the bars and the pies,
  where a click on a kind lists what is inside it and a period selector shows one year at a time. With
  --taxes tax-breakdown.json, that page gets a Taxes tab: the tax page, with overall totals and the split by year.
  With --policy references/policy-notes-germany.json, it shows the tax and money policy changes of the chosen year;
- a tax breakdown (tax_breakdown.py): taxes-and-insurance-by-kind (pie), taxes-and-insurance-by-year (stacked bars)
  and social-insurance-by-part (pie), and the page taxes-and-insurance.html: the bars by year, where a click on
  a year shows that year's pie and amounts beside them;
- a money-use result (money_use.py): where-pay-went and social-insurance-by-part (pies);
- an outlook (macro_outlook.py): the page insight.html and no pictures: kinds of assets ranked across scenarios, with
  the odds, the lines the check watches and the facts. With --insight outlook.json, a comparison's page
  gets two tabs at the very top instead, Portfolio and Insight. With --long-run long-run.json, a comparison's page
  shows world stocks, the S&P 500, gold and an 80/20 mix over the long run, on the Insight tab when it has one.
Charts are drawn from the result only, so they can be drawn again at any time. See references/charts.md.
"""

import argparse
import json
from pathlib import Path
import sys

import finance_checks as checks
from finance_checks import InputError
from charts.pages import pages_for
from charts.specs import charts_for


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("result", help="Result file of portfolio_model.py, tax_breakdown.py, money_use.py or macro_outlook.py")
    parser.add_argument("--output-dir", required=True, help="Folder for the image files; it is created when missing")
    parser.add_argument("--format", choices=["png", "svg"], default="png")
    parser.add_argument("--taxes", help="A tax breakdown result (tax_breakdown.py): adds a Taxes tab to a comparison's page")
    parser.add_argument("--policy", help="A file of policy notes, such as references/policy-notes-germany.json: shows them "
                                         "above the tabs of a comparison's page")
    parser.add_argument("--insight", help="An outlook result (macro_outlook.py): adds the Portfolio and Insight tabs at the "
                                          "very top of a comparison's page")
    parser.add_argument("--long-run", help="A result of long_run.py build: adds stocks and gold over the long run to a "
                                           "comparison's page, on its Insight tab when it has one")
    args = parser.parse_args(argv)
    try:
        result = json.loads(Path(args.result).expanduser().read_text(encoding="utf-8"))
        extras = {}
        for name, does in (("taxes", "adds a tab to"), ("policy", "adds notes to"), ("insight", "adds a tab to"), ("long_run", "adds a chart to")):
            path = getattr(args, name)
            extras[name] = json.loads(Path(path).expanduser().read_text(encoding="utf-8")) if path else None
            if path and "views" not in result:
                raise InputError(f"--{name.replace('_', '-')} {does} a comparison's page; the first file must be a comparison")
        specs, pages = charts_for(result), pages_for(result, **extras)
        folder = Path(args.output_dir).expanduser()
        folder.mkdir(parents=True, exist_ok=True)
        written = []
        for page in pages:  # pages need only the standard library
            target = folder / f"{page['name']}.html"
            target.write_text(page["html"], encoding="utf-8")
            written.append({"file": str(target), "kind": "page", "title": page["title"], "notes": []})
        if specs:
            from charts.draw import draw  # matplotlib is needed only from here on
        for spec in specs:
            target = folder / f"{spec['name']}.{args.format}"
            draw(spec, target)
            written.append({"file": str(target), "kind": spec["kind"], "title": spec["title"], "notes": spec["notes"]})
        checks.emit({"charts": written})
        return 0
    except (InputError, OSError, json.JSONDecodeError) as exc:
        sys.stderr.write(json.dumps({"status": "invalid_input", "error": str(exc)}, ensure_ascii=False) + "\n")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
