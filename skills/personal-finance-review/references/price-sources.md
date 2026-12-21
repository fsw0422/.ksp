# Price sources

Record the source, the date and the price kind (exchange close, NAV, live quote) with every price file, and mark estimated values.

| For | Source | Notes |
|---|---|---|
| ETFs in euros, daily | justETF chart data: `/api/etfs/<ISIN>/performance-chart?locale=en&currency=EUR&valuesType=MARKET_VALUE&reduceData=false&includeDividends=false&features=DIVIDENDS&dateFrom=<date>&dateTo=<date>` with `Accept: application/json` | One value per weekday, holidays included. Keep exchange trading days when the model needs to know when it can trade |
| Coins, monthly or daily | Binance market data: `https://data-api.binance.vision/api/v3/klines?symbol=<PAIR>&interval=1M` (or `1d`) | Use USDT pairs and convert with `EURUSDT`. A delisted pair simply ends |
| Coins that Binance lacks | Bitfinex candles: `https://api-pub.bitfinex.com/v2/candles/trade:1M:t<COIN>USD/hist` | |
| Coins, last year only | CoinGecko public API | Its free tier is documented to serve about the last 365 days of history; older dates were not tried in this project |

- **Between exports,** `portfolio_model.py quotes` fetches these by itself: a fund from justETF in the comparison's currency, and a coin from Binance by its direct pair, such as `BTCEUR`, leaving out the running day. A coin without such a pair fails, and nothing is valued anew.
- The close of the running month's candle is a live price. Replace it with the close of the valuation day.
- Compare a few fetched prices with the user's own fills on the same days.
- For the month-end series, save one closing price for each holding at each month end it was held, with its source, as an input file beside the records. A month end on a weekend takes the last trading day's close.
- If no source has a price, interpolate between known points, mark the months as estimates and state the largest possible effect.
- When the shell cannot reach a host but a browser can, fetch in the browser, write the values to a file, and compare a count and a sum for each series with the same count and sum computed in the browser.
