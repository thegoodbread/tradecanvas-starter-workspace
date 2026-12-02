# Options Strategy Lab

A local, paper-only research workspace derived from the [TradeCanvas Workspace Starter](https://github.com/bonguynvan/tradecanvas-starter-workspace/tree/0bd745dfeb23691c3c56b174badab3aec765aac1). The starter’s TradeCanvas ChartWidgetGrid displays the four replay intervals beside a React decision panel. No broker connection or order submission exists.

## Launch

With Docker running and Node 22.12+, npm, Python 3.10+ and curl installed, run:

```sh
./launch
```

Open the local Vite URL printed in the terminal. First launch installs locked frontend dependencies and DuckDB, then caches a pinned official QuantConnect LEAN image. The image download is several GB. Subsequent fixture runs need no network or credentials. DuckDB writes and reads Parquet, then LEAN receives the tape as timestamped local custom data in a network-isolated backtest. The Python API checks that every LEAN slice matches the tape before serving its decisions to the UI. A missing or incomplete LEAN run stops launch. The app shows its active engine and storage. For a machine without Docker, explicitly select the shared Python simulator with `REPLAY_ENGINE=python ./launch`.

### Offline desktop playback

The successful Offline replay workflow also produces an options-lab-offline artifact containing the compiled UI and the recorded LEAN decisions. Extract it under `.replay/verified/`. On a desktop without Docker, the same `./launch` command plays that completed fixture run with Python alone. Changing the underlying, expiry, hold or tape selects a fresh simulation and requires its dependencies.

## Replay the fixture

The session opens at the first scanner decision, **16:35 UTC on February 3, 2025**. Step back to see the scanner before the reclaim. Step forward or press Play to reveal new observations. Select a decision path and open Ledger to inspect timestamped fills. Reset returns to the first signal. The 1m, 5m, 20m and 1h charts share the replay clock and crosshair. Each higher-timeframe candle aggregates only observed minutes, including the developing bucket. All times are UTC and buckets begin at session open.

The long-only scanner checks the prior 20 completed lows and requires a lower low, a close back above that level, and a green signal bar. On this tape the reclaimed level is 595.38, the close-based stop is 594.80, and the last eligible entry is 16:40. Confirmation can fill on the next snapshot. Retest requires a later touch and reclaim, then a subsequent quote. Pass has zero P&L and no missed fill.

Quotes must match the current timestamp and exact call expiry. Long selection filters positive, uncrossed prices, relative spread up to 12%, displayed size at least three, volume at least 50, positive IV, delta 0.35–0.65 and directional gamma/theta/vega checks. It ranks survivors by distance from 0.50 delta, then spread. The synthetic quotes and Greeks are scripted observations. Their returns measure replay behavior, not historical strategy performance.

## Execution and metrics

Three calls enter at ask plus $0.01. Sales use bid less $0.01. Each contract side costs $0.65 with a 100-share multiplier. **1R is the entire original three-contract debit including entry fees** ($316.95 on the fixture). An underlying stop triggers liquidation on a qualifying observed quote. The hold timeout runs from fill. Missing executable quotes can delay liquidation. This minute-snapshot model omits intraminute ordering, queue position, market impact, early exercise and assignment.

At +5R on an individual contract after estimated sale costs, sell one call, or compare selling one higher-strike call against one previously bought long when its IV exceeds or equals 1.25 times long IV. If no qualifying short exists, that branch takes the partial. At +10R sell one long. At least one uncovered-by-short long remains uncapped until stop or timeout. The short comparison pays the ask plus slippage to close. A literal 10× event compares observed long bid against ten times the original per-share entry price. A winner is retained if at least one uncapped long is still held at that event.

| Decision | Management | Net R per original setup | Missed | 10× reached / retained |
|---|---|---:|---:|---:|
| Confirmation | Partial profit | +8.891 | 0 | 1 / 1 |
| Confirmation | Rich short | +9.827 | 0 | 1 / 1 |
| Retest | Either branch | 0 | 1 each | 0 / 0 |
| Pass | — | 0 | 0 | 0 / 0 |

Each row compares the same original setup. Missed and passed paths remain in that path's denominator. Open paths show Pending. The fixture fills at 16:36, takes the 5R action at 16:50 and 10R at 17:03, and exits the runner at 17:06.

## Data and integration status

- **Configuration.** Set UNDERLYING, OPTION_EXPIRY (ISO date), HOLD_MINUTES and TAPE_DIR before launch. The directory must contain bars.csv and quotes.csv matching the fixture headers. Bar time is the UTC epoch second at minute end. Supply a single session with one row per completed minute and one synchronized option observation per contract per timestamp. Fixture volume is scripted; the Theta importer uses completed-minute contract volume. Exact expiry, chart aggregation and hold duration are independent. Longer-dated contracts can be selected for an intraday hold. Overnight and multi-session position management remain future work.
- **DuckDB/Parquet.** The implemented storage path imports the selected symbol, writes bars.parquet and quotes.parquet under .replay, and reads them into the replay engine.
- **ThetaData.** replay/theta.py imports underlying OHLC, chain NBBO, displayed size, minute volume, IV and Greeks from a running entitled Theta Terminal v3. Example invocation: `python3 replay/theta.py SPY 20250203 20250204 ./spy-session`. Destination must be new. It treats Eastern stock/volume interval timestamps as interval starts, shifts completed bars one minute, and requires matching quote and Greeks snapshot times and prices. Terminal responses and licensed historical results remain unverified. [ThetaData API](https://docs.thetadata.us/operations/option_history_greeks_first_order.html)
- **LEAN.** The full launcher prepares and runs lean/main.py with a local custom minute subscription. Python strategy code runs inside LEAN on each slice. The minute-level fill and fee model belongs to the lab. Each LEAN result is checked against the corresponding tape timestamp before playback.

## Verification

`PYTHONPATH=replay python3 -m unittest discover -s replay` compares every replay minute with a physically truncated tape, checks quote/bar alignment, and checks entry, partial, timeout and short-cover events. The Offline replay workflow builds the app and runs replay/browser-check.mjs against the full stack. It checks all fixture timestamps, both exit policies, the real TradeCanvas canvases and the ledger.

## Free historical SPY replay

Run `./historical` to import and replay the **August 19, 2025** regular session, using calls expiring August 20. The first run reads selected members of [ThetaData’s public sample](https://thetadata.net/docs/Articles/Getting-Started/Sample-Data.html) over HTTPS with byte ranges and retries. It checks ZIP member CRCs and all 390 stock minute closes, then atomically publishes the local tape under .replay. Subsequent runs read the local copy. No account or paid feed is needed for this date.

The historical inputs are stock OHLC, completed-minute contract volume, minute NBBO and displayed size. The lab derives European call IV and Greeks from the contemporaneous midpoint and observed SPY close using zero rates and dividends. IV and Greeks are model estimates. The importer keeps calls within $25 of the contemporaneous stock close. Fill simulation operates on minute snapshots; tick-by-tick order queues and exact intraminute execution are outside this model.

With Docker, the launcher uses DuckDB, Parquet and LEAN. On this Mac it can also serve the compiled TradeCanvas UI and run the strategy directly against the imported tape at port 5174. The UI identifies its active engine, storage and data provenance.
