"""Drawing test with made-up numbers. It needs matplotlib and is skipped without it:

    uv run --no-project --with matplotlib python -m unittest discover -s scripts -p 'test_draw_charts.py'
"""

import importlib.util
from pathlib import Path
import struct
import tempfile
import unittest

SPECS = [
    {"name": "line", "kind": "line", "title": "Gain over time", "subtitle": "EUR", "x": ["2024-01-31", "2024-02-29", "2024-03-31"],
     "series": [{"label": "You", "hue": "blue", "values": [None, 120.0, -40.0]}, {"label": "Fund", "hue": "orange", "values": [10.0, 90.0, 300.0]}],
     "notes": ["Your line has gaps."]},
    {"name": "bars", "kind": "stacked_bar", "title": "By year", "subtitle": "EUR", "categories": ["2023", "2024"],
     "series": [{"label": "Income tax on salary", "hue": "blue", "values": [1000.0, 1200.0]}, {"label": "Pension insurance", "hue": "yellow", "values": [0.0, 310.0]}],
     "notes": []},
    {"name": "pie", "kind": "pie", "title": "By kind", "subtitle": "EUR", "notes": [],
     "slices": [{"label": "Income tax on salary", "hue": "blue", "amount": 2200.0}, {"label": "A name long enough to need a second line", "hue": "yellow", "amount": 610.0}]},
    {"name": "group-bars", "kind": "bars", "title": "Gain by kind", "subtitle": "EUR", "notes": ["Benchmark: Fund."],
     "bars": [{"label": "ETFs", "value": 900.0, "hue": "aqua"}, {"label": "Bonds", "value": -150.0, "hue": "red"}],
     "totals": [{"label": "You in total", "value": 750.0, "hue": "blue"}, {"label": "Benchmark in total", "value": 900.0, "hue": "orange"}]},
    # A forecast: the end of your line, or all of it, is dotted, and the end of a bar is drawn lighter.
    {"name": "line-forecast", "kind": "line", "title": "Gain over time", "subtitle": "EUR", "x": ["2024-01-31", "2024-02-29", "2024-03-31"],
     "series": [{"label": "You", "hue": "blue", "values": [80.0, 120.0, None], "forecast_from": "2024-02-01"}, {"label": "Fund", "hue": "orange", "values": [10.0, 90.0, 300.0]}],
     "notes": ["Forecast, shown dotted."]},
    {"name": "line-all-forecast", "kind": "line", "title": "Gain over time", "subtitle": "EUR", "x": ["2024-01-31", "2024-02-29"],
     "series": [{"label": "You", "hue": "blue", "values": [80.0, 120.0], "forecast_from": "2024-01-01"}, {"label": "Fund", "hue": "orange", "values": [10.0, 90.0]}],
     "notes": []},
    {"name": "bars-forecast", "kind": "stacked_bar", "title": "By year", "subtitle": "EUR", "categories": ["2024", "2025"], "forecast": ["2025"],
     "series": [{"label": "Income tax on salary", "hue": "blue", "values": [1200.0, 0.0]}, {"label": "Tax on investment income", "hue": "aqua", "values": [80.0, 90.5]}],
     "notes": ["Forecast, shown lighter."]},
    {"name": "group-bars-forecast", "kind": "bars", "title": "Gain by kind", "subtitle": "EUR", "notes": [],
     "bars": [{"label": "ETFs", "value": 900.0, "hue": "aqua"}, {"label": "Taxes", "value": -200.0, "hue": "red", "forecast": -50.0}],
     "totals": [{"label": "You in total", "value": 700.0, "hue": "blue"}, {"label": "Benchmark in total", "value": 900.0, "hue": "orange"}]},
]


@unittest.skipUnless(importlib.util.find_spec("matplotlib"), "matplotlib is not installed")
class DrawTests(unittest.TestCase):
    def test_every_kind_of_chart_is_a_picture_of_the_same_size(self):
        from charts.draw import draw

        with tempfile.TemporaryDirectory() as folder:
            for spec in SPECS:
                path = Path(folder) / f"{spec['name']}.png"
                draw(spec, path)
                header = path.read_bytes()[:24]
                self.assertEqual(header[:8], b"\x89PNG\r\n\x1a\n", spec["name"])
                self.assertEqual(struct.unpack(">II", header[16:24]), (1600, 900), spec["name"])

    def test_the_line_legend_wraps_long_names_into_two_columns_and_leaves_room_for_them(self):
        from charts.draw import legend_labels, line_key_rows

        days = ["2024-01-31", "2024-02-29"]
        long = "80% MSCI ACWI, 20% gold, monthly, EUR 12,000 cash reserve"
        spec = {"x": days, "series": [{"label": "You", "values": [1.0, 2.0], "forecast_from": "2024-02-01", "return": "+7.2% per year"},
                                      {"label": "Fund", "values": [1.0, 2.0]}, {"label": long, "values": [1.0, 2.0], "return": "+12.4% per year"}]}
        labels = legend_labels(spec)
        self.assertEqual(labels[:3], ["You, +7.2% per year", "Forecast", "Fund"])
        self.assertEqual(labels[3], "80% MSCI ACWI, 20% gold, monthly, EUR 12,000\ncash reserve, +12.4% per year")
        self.assertEqual(line_key_rows(spec), 3, "You and Forecast in the first column, Fund and the two lines of the mix in the second")
        self.assertEqual(line_key_rows({"x": days, "series": [{"label": "You", "values": [1.0, 2.0]}]}), 1)

    def test_a_forecast_starts_at_the_first_month_end_from_its_day(self):
        from charts.draw import forecast_start

        days = ["2024-01-31", "2024-02-29", "2024-03-31"]
        self.assertEqual([forecast_start({"forecast_from": start}, days) for start in ("2024-02-01", "2023-01-01", "2024-04-01")], [1, 0, 3])
        self.assertEqual(forecast_start({}, days), 3)

    def test_bar_outline_is_square_at_the_baseline_and_no_taller_than_the_bar(self):
        from charts.draw import rounded_top

        outline = rounded_top(0, 1, 0, 0.5, 0.2, 2)
        self.assertEqual([tuple(point) for point in outline.vertices[:2]], [(0.0, 0.0), (0.0, 0.0)])
        self.assertEqual(max(y for _, y in outline.vertices), 0.5)


if __name__ == "__main__":
    unittest.main()
