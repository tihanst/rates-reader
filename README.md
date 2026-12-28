# Rates Reader

A rates trading tool combining PCA-based factor decomposition and descriptive statistical analysis of U.S. Treasury yield-curve dynamics with context engineering for LLM reasoning. Its objective is to infer market positioning and identify asymmetric trading risks (the 'pain trade') ahead of major economic data releases.

The pain trade is the yield-curve adjustment that would be most adverse to the positioning implied by recent market price action, conditional on a material economic data surprise.

## Analytical workflow

1. **Data ingestion** – Download daily U.S. Treasury par yields across seven maturities (2Y, 3Y, 5Y, 7Y, 10Y, 20Y and 30Y). The standalone downloader retrieves data beginning four calendar years before the configured release date and extending through the latest available observation.
2. **Quantitative analysis** – Select a configurable pre-release trading window and attribute observed yield changes to PCA level, slope and curvature factors, plus residuals. PCA is estimated using available daily yield changes within the three calendar years preceding the release date. Additional descriptive statistics include cumulative factor paths, curve spreads and butterflies, largest daily moves, and historical move percentiles benchmarked against available pre-window observations of equivalent length.
3. **Context engineering and LLM reasoning** – Format the quantitative results into structured tables and combine them with rates-specific analytical instructions, factor definitions and release context. A reasoning LLM interprets the evolution of the curve, draws inferences about market positioning, and assesses vulnerabilities to potential data surprises.
4. **Reporting** – Generate a Treasury curve analytics dashboard and a structured pre-release strategy brief, concluding with a pain trade statement.

## Running the project

The project uses Python 3.12+ and `uv` for dependency management. LLM brief generation uses the Together API.

```bash
uv sync
cp config.example.toml config.toml  # If config.toml does not already exist
```

Set the `TOGETHER_API_KEY` environment variable. In `config.toml`, configure the release date (`event_date`), release name (`event_name`), observation window in trading sessions (`lookback_window`), model identifiers and reasoning effort. The main entry point currently uses the configured `MINIMAX` model.

Refresh the data for the configured event before running the analysis:

```bash
uv run python -m rates_reader.data_download
uv run rates-reader
```

The downloader saves its dataset to `data/treasury.parquet`. The analysis automatically downloads approximately four years of history if the cached file is absent. An existing cache is reused, so refresh it when necessary to cover the configured event and its estimation window. The current event selector requires the configured date to fall within the available dataset's date range.

## Outputs

- `graphs/total_dashboard.svg` – Yield curve snapshots, maturity-level factor attribution and cumulative PCA factor paths.
- `reports/<model>/<timestamp>.md` – LLM-generated rates strategy brief, including the model's reasoning trace when returned by the API and its concluding pain trade statement.

## Key files

| File | Purpose |
| --- | --- |
| `src/rates_reader/main.py` | Coordinates configuration, data loading, analysis, LLM requests and dashboard generation. |
| `src/rates_reader/data_download.py` | Downloads Treasury yield-curve data and saves it in Parquet format. |
| `src/rates_reader/analysis.py` | Calculates PCA factor attribution and descriptive statistics for the pre-release window. |
| `src/rates_reader/utilities.py` | Implements PCA estimation and event-window selection. |
| `src/rates_reader/context.py` | Converts calculated analytics into structured Markdown context for the LLM. |
| `src/rates_reader/prompts.py` | Defines the rates-specific reasoning instructions and report format. |
| `src/rates_reader/llm.py` | Streams LLM responses through Together and saves strategy briefs. |
| `src/rates_reader/charting.py` | Produces and composes the analytical charts. |
| `src/rates_reader/reporting.py` | Renders and saves the dashboard. |
| `config.example.toml` | Example event and model configuration. |

The project is intended to support future expansion to other government bond markets and additional analytical functionality.
