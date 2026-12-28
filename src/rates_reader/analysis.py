from datetime import date
import datetime
from dataclasses import dataclass

import pandas as pd
import numpy as np

from .utilities import produce_PCA_df, select_event_data


@dataclass
class AnalysisRequest:
    event_date: date
    lookback_window: int = 10


@dataclass
class AnalysisResult:
    request: AnalysisRequest
    window_start: pd.Timestamp
    window_end: pd.Timestamp

    # Daily observed yields
    daily_yields_pct: pd.DataFrame

    # Rows: maturities. Columns: start and end dates
    curve_snapshot_pct: pd.DataFrame

    # Rows: maturities. Columns: total, level, slope, curv, err
    factor_contributions_by_maturity: pd.DataFrame

    # Rows: date. Columns: level, slope, curv
    factor_paths: pd.DataFrame

    # PCA Loadings
    loadings: pd.DataFrame

    # Observed spreads and fly
    observed_curve_measures_bp: pd.DataFrame | None = None

    # Largest daily moves from lookback window
    largest_daily_moves: pd.DataFrame | None = None

    # Historical move size percentiles
    historical_move_percentiles: pd.DataFrame | None = None


def generate_curve_analysis(
    yc_levels: pd.DataFrame, request: AnalysisRequest
) -> AnalysisResult:
    """Calculate statistic and inputs for graphs and dashboard."""

    yc_levels.index = pd.to_datetime(yc_levels.index)

    yc_levels = yc_levels.dropna()
    yc_diff = yc_levels.diff().dropna()

    event_date = pd.Timestamp(request.event_date)

    pca_start = event_date - pd.DateOffset(years=3)

    pca_sample = yc_diff.loc[
        (yc_diff.index >= pca_start) & (yc_diff.index < event_date)
    ]  # Restrict sample to past 3 years before event date

    loadings = produce_PCA_df(pca_sample)
    print(f"loadings:\n{loadings}")

    X = yc_diff.to_numpy()
    scores = np.matmul(X, loadings)

    scores_df = pd.DataFrame(
        data=scores.values, index=yc_diff.index.copy(), columns=scores.columns
    )

    event_scores = select_event_data(
        event_date, scores_df, lookback_window=request.lookback_window
    )
    event_yc_diff = select_event_data(
        event_date, yc_diff, lookback_window=request.lookback_window
    )

    # Add 1 to lookback window to get the previous day close to ensure curve level changes appearing in curve_snap image
    event_yc_levels = select_event_data(
        event_date, yc_levels, lookback_window=request.lookback_window + 1
    )

    snapshot = event_yc_levels.iloc[[0, -1]].T

    maturity_contributions = factor_contributions_by_matur(
        event_yc_diff, event_scores, loadings
    )

    factor_cumulative_paths = calculate_factor_paths(event_scores, loadings)

    observed_curve_measures = calculate_observed_curve_measures(
        df=yc_levels, request=request
    )

    largest_moves = largest_one_day(df=yc_levels, request=request)

    historical_moves = historical_context(df=yc_levels, request=request)

    res = AnalysisResult(
        request=request,
        window_start=event_yc_levels.index[0],
        window_end=event_yc_levels.index[-1],
        daily_yields_pct=event_yc_levels,
        curve_snapshot_pct=snapshot,
        factor_contributions_by_maturity=maturity_contributions,
        factor_paths=factor_cumulative_paths,
        loadings=loadings,
        observed_curve_measures_bp=observed_curve_measures,
        largest_daily_moves=largest_moves,
        historical_move_percentiles=historical_moves,
    )

    return res


def factor_contributions_by_matur(
    event_yc_diff: pd.DataFrame, event_scores: pd.DataFrame, loadings: pd.DataFrame
) -> pd.DataFrame:
    """Decomposes cumulative bp change over window by factor and maturity"""

    scores = event_scores.to_numpy()
    loads = loadings.to_numpy()

    level = np.outer(scores[:, 0], loads[:, 0])
    slope = np.outer(scores[:, 1], loads[:, 1])
    curv = np.outer(scores[:, 2], loads[:, 2])

    # Cumulative changes over days per maturity

    # Level factor’s contribution to each maturity’s yield change over the full window
    cumsum_level = np.cumsum(level, axis=0)[-1]

    # Slope factor’s contribution to each maturity’s yield change over the full window
    cumsum_slope = np.cumsum(slope, axis=0)[-1]

    # Curvature factor’s contribution to each maturity’s yield change over the full window
    cumsum_curv = np.cumsum(curv, axis=0)[-1]

    result = pd.DataFrame(
        {
            "Actual change (bps)": event_yc_diff.sum(axis=0),
            "PCA level (bps)": cumsum_level,
            "PCA slope (bps)": cumsum_slope,
            "PCA curvature (bps)": cumsum_curv,
        },
        index=event_yc_diff.columns,
    )

    # Yield data is in percentage points; convert to basis points.
    result *= 100

    result["Residual (bps)"] = result["Actual change (bps)"] - result[
        ["PCA level (bps)", "PCA slope (bps)", "PCA curvature (bps)"]
    ].sum(axis=1)

    return result


def calculate_factor_paths(
    event_scores: pd.DataFrame,
    loadings: pd.DataFrame,
) -> pd.DataFrame:
    """Return cumulative factor paths in basis points.

    Assumes scores were calculated from yield changes in percentage
    points, and loadings are indexed by maturity.
    """
    cumulative = event_scores[["level", "slope", "curv"]].cumsum()

    scales = pd.Series(
        {
            # Average yield movement attributable to the level factor.
            "level": loadings["level"].mean(),
            # Movement in the 30Y minus 2Y spread.
            "slope": loadings.iloc[-1]["slope"] - loadings.iloc[0]["slope"],
            # Movement in the 2 × 5Y − 2Y − 10Y butterfly.
            "curv": (
                2 * loadings.iloc[2]["curv"]
                - loadings.iloc[0]["curv"]
                - loadings.iloc[4]["curv"]
            ),
        }
    )

    return cumulative.mul(scales, axis="columns") * 100


def calculate_observed_curve_measures(
    df: pd.DataFrame,
    request: AnalysisRequest,
) -> pd.DataFrame:
    event_date = pd.Timestamp(request.event_date)

    df = df.dropna()

    # Report the closes in the window. Move calculations use the prior close too.
    snapshot = select_event_data(event_date, df, request.lookback_window)

    calcs_df = pd.DataFrame(columns=["2s10s (bps)", "2s30s (bps)", "2s5s10s (bps)"])

    if "2Y" in snapshot.columns and "10Y" in snapshot.columns:
        calcs_df["2s10s (bps)"] = snapshot["10Y"] - snapshot["2Y"]

    if "2Y" in snapshot.columns and "30Y" in snapshot.columns:
        calcs_df["2s30s (bps)"] = snapshot["30Y"] - snapshot["2Y"]

    if (
        "2Y" in snapshot.columns
        and "5Y" in snapshot.columns
        and "10Y" in snapshot.columns
    ):
        calcs_df["2s5s10s (bps)"] = (
            2 * snapshot["5Y"] - snapshot["2Y"] - snapshot["10Y"]
        )

    # Convert to bps
    calcs_df = 100 * calcs_df

    return calcs_df


def largest_one_day(df: pd.DataFrame, request: AnalysisRequest) -> pd.DataFrame:
    event_date = pd.Timestamp(request.event_date)

    df = df.dropna()

    snapshot = select_event_data(event_date, df, request.lookback_window + 1)

    levels = pd.DataFrame(
        {
            "2Y": snapshot["2Y"],
            "10Y": snapshot["10Y"],
            "2s10s": snapshot["10Y"] - snapshot["2Y"],
            "2s5s10s fly": 2 * snapshot["5Y"] - snapshot["2Y"] - snapshot["10Y"],
        },
        index=snapshot.index,
    )
    daily_changes_bp = levels.diff().iloc[1:] * 100
    largest_move_dates = daily_changes_bp.abs().idxmax()

    ans = pd.DataFrame(
        [
            {
                "series": series,
                "close_date": close_date,
                "move_bp": daily_changes_bp.at[close_date, series],
            }
            for series, close_date in largest_move_dates.items()
        ]
    )

    return ans


def historical_context(df: pd.DataFrame, request: AnalysisRequest) -> pd.DataFrame:
    event_date = pd.Timestamp(request.event_date)
    lookback = request.lookback_window

    yields = df.loc[:, ["2Y", "5Y", "10Y", "30Y"]].dropna().sort_index()

    levels_bp = (
        pd.DataFrame(
            {
                "2Y": yields["2Y"],
                "10Y": yields["10Y"],
                "2s10s": yields["10Y"] - yields["2Y"],
                "2s30s": yields["30Y"] - yields["2Y"],
                "2s5s10s fly": 2 * yields["5Y"] - yields["2Y"] - yields["10Y"],
            },
            index=yields.index,
        )
        * 100
    )

    snapshot = select_event_data(event_date, levels_bp, lookback + 1)
    baseline_date = snapshot.index[0]
    current_move_bp = snapshot.iloc[-1] - snapshot.iloc[0]

    historical_start = event_date - pd.DateOffset(years=3)
    reference_moves_bp = (
        levels_bp.loc[historical_start:baseline_date].diff(lookback).dropna()
    )

    # Round for the comparison so floating-point noise does not break ties.
    reference_abs_bp = reference_moves_bp.abs().round(8)
    current_abs_bp = current_move_bp.abs().round(8)
    percentiles = reference_abs_bp.le(current_abs_bp, axis="columns").mean() * 100

    ans = (
        pd.DataFrame(
            {
                "current_move_bp": current_move_bp,
                "absolute_move_percentile": percentiles.round().astype(int),
                "reference_windows": len(reference_moves_bp),
            }
        )
        .rename_axis("series")
        .reset_index()
    )

    return ans
