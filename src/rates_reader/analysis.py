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

    # Rows: maturities. Columns: start and end dates
    curve_snapshot_pct: pd.DataFrame

    # Rows: maturities. Columns: total, level, slope, curv, err
    factor_contributions_by_maturity: pd.DataFrame

    # Rows: date. Columns: level, slope, curv
    factor_paths: pd.DataFrame

    # PCA Loadings
    loadings: pd.DataFrame


def generate_curve_analysis(
    yc_levels: pd.DataFrame, request: AnalysisRequest
) -> AnalysisResult:
    """Calculate statistic and inputs for graphs and dashboard."""

    yc_levels.index = pd.to_datetime(yc_levels.index)

    yc_levels = yc_levels.dropna()
    yc_diff = yc_levels.diff().dropna()

    X = yc_diff.to_numpy()

    loadings = produce_PCA_df(yc_diff)
    print(f"loadings:\n{loadings}")

    scores = np.matmul(X, loadings)

    event_date = pd.Timestamp(request.event_date)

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

    return AnalysisResult(
        request=request,
        window_start=event_yc_levels.index[0],
        window_end=event_yc_levels.index[-1],
        curve_snapshot_pct=snapshot,
        factor_contributions_by_maturity=maturity_contributions,
        factor_paths=factor_cumulative_paths,
        loadings=loadings,
    )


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
            "total": event_yc_diff.sum(axis=0),
            "level": cumsum_level,
            "slope": cumsum_slope,
            "curv": cumsum_curv,
        },
        index=event_yc_diff.columns,
    )

    # Yield data is in percentage points; convert to basis points.
    result *= 100

    result["err"] = result["total"] - result[["level", "slope", "curv"]].sum(axis=1)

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
