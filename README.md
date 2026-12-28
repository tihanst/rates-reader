## Project Description

This project is made to measure how the US Treasury curve has moved in a window going into a key data release day, so as to
help market participants understand what the risk and direction are for the so-called 'pain trade' (or what's priced-in to the market).

The data processing pipeline that produces PCA analytics ultimately produces a dashboard (as well as data) to summarize Treasury market
dynamics in a window going into the data release day. The PCA is estimated over the most recent 3 years of trading data. The dashboard image is saved in the `graphs/total_dashboard.svg` file.

This will be expanded to other government bond markets, and with increased analytic functionality, however the purpose is to provide
analytics that can be given to an LLM to synthesize risk and positioning recommendations before data releases, along with expected reactions
to various actual data results (relative to expectations) based on the analytics.

## Key Files (non-exhaustive list)

- `/src/rates_reader/main.py` - drives the analytics processing and graph production logic
- `/src/rates_reader/utilities.py` - helper functions to produce PCA and to select data ranges
- `/src/rates_reader/analysis.py` - main analytics functionality
- `/src/rates_reader/reporting.py` - functionality for composing artifacts for reporting (like a dashboard image)
- `/src/rates_reader/data_download.py` - functions to download data if not already present, along with various curve data selection options.
- `/src/rates_reader/charting.py` - functions that produce the image files for the dashboard

- `/data/` - holds the `treasury.parquet` data file with daily par yield curve rates downloaded directly from the U.S. Treasury (can also come from FRED, but Treasury is faster and released on the day of trading).
