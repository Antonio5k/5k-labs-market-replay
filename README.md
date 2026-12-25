# 5K Labs Market Replay

![Actual desktop synthetic replay](assets/desktop-replay.gif)

**[Launch Interactive Demo →](https://Antonio5k.github.io/5k-labs-market-replay/)** · [Silent walkthrough](assets/desktop-walkthrough.mp4) · [Architecture](assets/architecture.svg)

**Prototype v0.1 — quantitative research and market-intelligence infrastructure.** Watch a synthetic EUR/USD market unfold one candle at a time. Inspect hypothetical paths, follow a deterministic hypothesis through confirmation or invalidation, and compare forecasts with the candles revealed afterward.

The demo link is the intended GitHub Pages address; it becomes available only after repository publication and Pages activation. Until then, open [docs/index.html](docs/index.html) locally.

## The terminal

![Desktop terminal](assets/desktop-hero.png)

<img src="assets/mobile.png" alt="Actual 390-pixel mobile terminal render" width="390">

These are captures of the working terminal, not mockups. The recording uses the default seed **52301**, continuously from the normal 30-candle warm-up through candle 360, including every subsequent candle and all completed outcomes. No seed, trade or winning period was selected for marketing. The 13-second GIF uniformly samples and accelerates that same recording; the silent 4m35s MP4 retains every captured candle. Desktop captures use an isolated headless Chrome viewport; no personal desktop, browser profile or computer details are recorded. See [capture verification](docs/render-verification.json).

## What runs

- **Chronological replay:** play/pause, one-candle step, adjustable speed and reset. Decisions see only the revealed prefix.
- **Scenario fan:** 1,000 reproducible Gaussian log-return paths over 15 minutes, estimated from the last 20–60 observed returns. Twelve representative traces are drawn alongside the median and 5th/95th percentiles.
- **Illustrative state machine:** observe → hypothesis → confirmation → simulated entry → exit/invalidation → review. Flat/abstain, opposing evidence and expiry are explicit.
- **Auditable simulation:** fixed 10,000 EUR exposure, bid/ask fills, 0.8-pip assumed synthetic spread and an additional 0.25-pip allowance per leg. Reversing spread twice is avoided; end-of-replay liquidation is charged.
- **Forecast accountability:** forecasts and explanations are recorded before subsequent candles; errors appear only when their horizons mature. Export includes the observed prefix only.

The scenario probability describes target-before-invalidation price paths under the stated Gaussian assumptions. It is **not calibrated trade confidence** and ignores fees, confirmation, expiry and time exits. The scenario model never triggers or sizes a position. The illustrative engine uses fixed demonstration rules, not an optimized trading model. Synthetic P&L and overlapping forecast samples establish neither profitability nor predictive skill.

## Architecture

![Replay architecture](assets/architecture.svg)

`data.py` creates synthetic candles; `replay.py` controls reveal order; `forecast.py` freezes scenarios; `engine.py` records state transitions and quote-side accounting. `build_demo.py` bundles prefix snapshots into one HTML file. The frontend consumes the same chronological Python outputs rather than implementing another decision engine.

The portable HTML contains future **synthetic** frames in its inspectable source. Its cursor controls what is displayed; it is not an anti-cheating or data-isolation boundary. Local Python mode writes durable journals before allowing the next reveal; the public demo keeps synthetic prefix logs in memory until export.

## Quick start

**Browser-only:** download or clone this repository and open `docs/index.html`. No Python, backend, account, broker, API key, CDN, network resource or real market data is required. Some file-preview applications disable JavaScript; open the HTML in a browser.

**Rebuild / optional local Python terminal** (Python 3.10 or 3.11):

```bash
python -m venv .venv
# Activate .venv using your shell's standard command.
python -m pip install -r requirements-dev.txt
python build_demo.py
python app.py
```

The optional server prints a loopback-only URL. It cannot bind to a public interface and has no import endpoint. Local journals are ignored by Git. The hosted static demo requires none of this server code.

## Tests and reproducibility

```bash
python -m pytest -q
python build_demo.py
python scripts/capture_demo.py
```

The capture command additionally needs installed Chrome/Chromium; set `CHROME_BINARY` if auto-discovery cannot find it. It uses an isolated profile and an ephemeral loopback debugging connection, captures actual rendered pixels, and uses the browser's MP4 encoder without audio. No GPU or paid service is needed.

The verified source build passes **21 tests**, covering future-suffix invariance, reproducible scenarios, cursor controls, immutable forecasts, bid/ask and fee accounting, ambiguous candles, adverse gaps, paid terminal liquidation, missing-minute rejection, durable logging and journal-failure blocking. Public-build tests validate the synthetic fixture and absence of import UI. `docs/demo_manifest.json` records the fixture seed, source hashes and synthetic counts. Browser verification checks desktop/mobile rendering, controls, absence of external requests and the decoded silent MP4. Clean-checkout results are recorded separately in the publication review.

## Development roadmap

- v0.1: synthetic browser replay, deterministic engine, scenario fan and forecast journal.
- Next: accessibility and keyboard navigation; clearer scenario diagnostics; browser regression tests.
- Later: permissioned historical real-data replay with explicit timestamp/provenance controls.
- Later: OANDA Practice streaming adapter with separate credential handling and explicit opt-in.
- Later: execution research using tick-level quotes, latency and fill evidence.

Real-data replay, streaming and execution research are **future work**, not implemented public features. There is no broker connection, live trading or proven profitability claim.

## YouTube walkthrough

A future walkthrough by Antonio will go here. For now, watch the [silent prototype recording](assets/desktop-walkthrough.mp4).

## Contribute / license

See [CONTRIBUTING.md](CONTRIBUTING.md), use the issue templates for reproducible synthetic cases, and keep private data and local journals out of contributions. Released under the [MIT License](LICENSE).
