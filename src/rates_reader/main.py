import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime

from data_download import main as download_main
from utilities import produce_PCA_df, select_event_data, chart_cumulative_factors
from charting import (
    plot_curve_breakdown,
    plot_curve_snapshot,
    plot_factor_paths,
    compose_dashboard,
)

LOOKBACK_WINDOW = 10

data_file = Path(__file__).parent.parent.parent / "data" / "treasury.parquet"

if not data_file.exists():
    download_main()

df = pd.read_parquet(data_file.resolve())
df.index = pd.to_datetime(df.index)
df_diff = df.diff().dropna()

X = df_diff.to_numpy()

loadings = produce_PCA_df(df_diff)

scores = np.matmul(X, loadings)
scores_df = pd.DataFrame(
    data=scores.values, index=df_diff.index.copy(), columns=scores.columns
)


event_date = datetime.strptime("2026-11-10", "%Y-%m-%d")
event_df_scores = select_event_data(
    event_date, scores_df, lookback_window=LOOKBACK_WINDOW
)
orig = select_event_data(event_date, df_diff, lookback_window=LOOKBACK_WINDOW)

# Add 1 to lookback window to get the previous day close to ensure curve level changes appearing in curve_snap image
orig_levels = select_event_data(event_date, df, lookback_window=LOOKBACK_WINDOW + 1)


# Daily level attribution - project level back on to original maturity space
event_scores_array = event_df_scores.to_numpy()
loadings_array = loadings.to_numpy()

level = np.outer(event_scores_array[:, 0], loadings_array[:, 0])
slope = np.outer(event_scores_array[:, 1], loadings_array[:, 1])
curv = np.outer(event_scores_array[:, 2], loadings_array[:, 2])

# Cumulative changes over days per maturity
cumsum_level = np.cumsum(level, axis=0)[-1]
cumsum_slope = np.cumsum(slope, axis=0)[-1]
cumsum_curv = np.cumsum(curv, axis=0)[-1]

cumsum_factors = event_df_scores.cumsum(axis=0)
print(f"Cumsum factors:\n{cumsum_factors}")
print(f"factor levels:\n{event_df_scores}")

chart_cumulative_factors(cumsum_factors)


# Graphic df

graphic_df = pd.DataFrame(index=orig.columns)
graphic_df["total"] = orig.cumsum(axis=0).iloc[-1]
# graphic_df[["level", "slope", "curv"]] = [cumsum_level, cumsum_slope, cumsum_curv]
graphic_df["level"] = cumsum_level
graphic_df["slope"] = cumsum_slope
graphic_df["curv"] = cumsum_curv
graphic_df = graphic_df * 100

graphic_df["err"] = (
    graphic_df["total"] - graphic_df["slope"] - graphic_df["level"] - graphic_df["curv"]
)

curve_breakdown = plot_curve_breakdown(
    graphic_df,
    savepath=str(
        (Path(__file__).parent.parent.parent / "graphs" / "combo.svg").resolve(),
    ),
)

first_date = orig_levels.index[0].to_pydatetime().strftime("%Y-%m-%d")
last_date = orig_levels.index[-1].to_pydatetime().strftime("%Y-%m-%d")


print(list(orig_levels.columns.values))
print(orig_levels.iloc[0].values)

print(orig_levels.loc[first_date])
print(orig_levels.loc[last_date])

snapshot = plot_curve_snapshot(
    pd.DataFrame(
        data={
            first_date: orig_levels.iloc[0].values,
            last_date: orig_levels.iloc[-1].values,
        },
        index=orig_levels.columns.values,
        columns=[
            first_date,
            last_date,
        ],
    ),
    save_path=str(
        (Path(__file__).parent.parent.parent / "graphs" / "curve_snap.svg").resolve()
    ),
)

factor_paths = plot_factor_paths(
    cumsum_factors * 100,
    cumulative=True,
    save_path=str(
        (Path(__file__).parent.parent.parent / "graphs" / "factor_paths.svg").resolve()
    ),
)

compose_dashboard(
    curve_breakdown,
    snapshot,
    factor_paths,
    savepath=str(
        (
            Path(__file__).parent.parent.parent / "graphs" / "total_dashboard.svg"
        ).resolve(),
    ),
)
