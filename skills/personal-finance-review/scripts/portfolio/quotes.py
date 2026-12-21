"""Fetch the newest closing prices of a comparison's holdings and benchmark funds, as references/price-sources.md says:
a fund by its ISIN from justETF, a coin from Binance's market data. Nothing personal goes out: a request names a
public fund or coin only, never an amount or an account."""

from datetime import date, datetime, timedelta, timezone
import json
import re
from urllib.request import Request, urlopen

AGENT = "Mozilla/5.0 (compatible; personal-finance-review)"
ISIN = re.compile(r"[A-Z]{2}[A-Z0-9]{9}\d")
FUND = ("https://www.justetf.com/api/etfs/{isin}/performance-chart?locale=en&currency={currency}&valuesType=MARKET_VALUE"
        "&reduceData=false&includeDividends=false&dateFrom={start}&dateTo={end}")
FUND_PAGE = "https://www.justetf.com/en/etf-profile.html?isin={isin}"
COIN = "https://data-api.binance.vision/api/v3/klines?symbol={pair}&interval=1d&startTime={start}&limit=1000"
COIN_PAGE = "https://data-api.binance.vision/api/v3/klines?symbol={pair}&interval=1d"
DAYS_BEFORE = 10  # reach back before the last valuation, so the new prices can be checked against the saved ones


def get(url):
    with urlopen(Request(url, headers={"User-Agent": AGENT, "Accept": "application/json"}), timeout=90) as response:
        return json.loads(response.read())


def fund_rows(answer):
    """A fund's close of each weekday; the site repeats Friday's price over the weekend."""
    return [{"date": point["date"], "price": str(point["value"]["raw"])} for point in answer["series"] if date.fromisoformat(point["date"]).weekday() < 5]


def coin_rows(candles, today):
    """A coin's close of each finished day, by UTC. The running day's candle is a live price, so it is left out."""
    rows = [{"date": datetime.fromtimestamp(candle[0] / 1000, timezone.utc).date().isoformat(), "price": str(candle[4])} for candle in candles]
    return [row for row in rows if row["date"] < today.isoformat()]


def assets_of(model):
    """What needs a price: the holdings that are valued, and every fund of the benchmark and of the other benchmarks."""
    benchmarks = [model.get("benchmark") or {}, *(model.get("other_benchmarks") or [])]
    funds = [item.get("asset_id") for spec in benchmarks for item in (spec.get("mix") or [spec])]
    return sorted({asset for asset in [*((model.get("actual") or {}).get("valuation_prices") or {}), *funds] if asset})


def quote(asset, currency, start, today):
    if ISIN.fullmatch(asset):
        rows = fund_rows(get(FUND.format(isin=asset, currency=currency, start=start, end=today)))
        return {"source": FUND_PAGE.format(isin=asset), "kind": "exchange close", "rows": rows}
    pair = f"{asset}{currency}"
    since = int(datetime(start.year, start.month, start.day, tzinfo=timezone.utc).timestamp() * 1000)
    return {"source": COIN_PAGE.format(pair=pair), "kind": "close of the day, by UTC", "rows": coin_rows(get(COIN.format(pair=pair, start=since)), today)}


def fetch(model, today=None):
    """Closes from shortly before the model's valuation date to today, by asset, and why any could not be fetched."""
    today = today or date.today()
    start = date.fromisoformat(model["valuation_date"]) - timedelta(days=DAYS_BEFORE)
    found = {"fetched_on": today.isoformat(), "currency": model["currency"], "quotes": {}, "failed": {}}
    for asset in assets_of(model):
        try:
            found["quotes"][asset] = quote(asset, model["currency"], start, today)
        except (OSError, KeyError, TypeError, ValueError, IndexError) as exc:
            found["failed"][asset] = repr(exc)
    return found
