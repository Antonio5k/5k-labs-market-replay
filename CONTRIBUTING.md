# Contributing

Use Python 3.10 or 3.11. Create a virtual environment, install requirements-dev.txt, then run `python -m pytest -q` and `python build_demo.py`.

Keep examples and fixtures synthetic. Do not submit market datasets, local session logs, credentials, account details, coursework or private research. This public prototype has no market-data importer or broker interface.

For engine changes, test future-suffix invariance, cursor timing, deterministic scenarios and quote-side accounting. Document changes to illustrative rules rather than claiming improved performance. Rebuild the static demo after changing the engine or frontend. Include desktop/mobile verification for UI changes. Keep dependencies small; no external scripts, trackers or CDN assets in the demo.

Open an issue explaining the problem and a reproducible synthetic case before a large change. Small fixes can go directly to a pull request. Media must be captured from the terminal, with seed and chronological range disclosed.
