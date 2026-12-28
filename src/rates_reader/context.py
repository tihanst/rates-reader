import pandas as pd

from .analysis import AnalysisResult


def construct_tenor_summary(ar: AnalysisResult) -> str:
    snapshot = ar.curve_snapshot_pct.copy()
    snapshot.columns = ["Start yield (%)", "End yield (%)"]
    snapshot.round(2)

    factor_contribs = ar.factor_contributions_by_maturity.round(1)

    joined = snapshot.join(factor_contribs)

    joined.index.name = "Series"

    joined.rename(
        columns={
            "Start yield (%)": "Start yield (%)",
            "End yield (%)": "End yield (%)",
            "Actual change (bps)": "Actual yield change (bps)",
            "PCA level (bps)": "PCA level change contribution (bps)",
            "PCA slope (bps)": "PCA slope change contribution (bps)",
            "PCA curvature (bps)": " PCA curvature change contribution (bps)",
            "Residual (bps)": "Residual (bps)",
        },
        inplace=True,
    )

    return joined.to_markdown(
        floatfmt=("", ".2f", ".2f", ".0f", ".1f", ".1f", ".1f", ".1f")
    )


def construct_daily_yields(ar: AnalysisResult) -> str:
    yields = ar.daily_yields_pct.copy()

    yields.index = pd.to_datetime(yields.index).strftime("%Y-%m-%d")

    T_col = [f"T-{n}" for n in reversed(range(1, yields.shape[0] + 1, 1))]

    yields.insert(0, "Day Before Release", T_col)
    yields.columns = [
        yields.columns[0],
        "2Y (%)",
        "3Y (%)",
        "5Y (%)",
        "7Y (%)",
        "10Y (%)",
        "20Y (%)",
        "30Y (%)",
    ]

    yields.index.name = "Date"

    return yields.to_markdown(
        floatfmt=("", "", ".2f", ".2f", ".2f", ".2f", ".2f", ".2f", ".2f")
    )


def contstruct_observed_curve_measures(ar: AnalysisResult) -> str:
    measures = ar.observed_curve_measures_bp.copy()
    measures.index = pd.to_datetime(measures.index).strftime("%Y-%m-%d")

    T_col = [f"T-{n}" for n in reversed(range(1, measures.shape[0] + 1, 1))]

    measures.insert(0, "Day Befored Release", T_col)

    measures.index.name = "Date"

    return measures.to_markdown()


def construct_largest_one_day(ar: AnalysisResult) -> str:
    largest = ar.largest_daily_moves.copy()
    largest["close_date"] = largest["close_date"].dt.strftime("%Y-%m-%d")
    # largest["close_date"] = largest["close_date"].apply(lambda x: str(x))
    df = pd.DataFrame(
        data={
            "Series": largest["series"],
            "Date": largest["close_date"],
            "Size of Move (bps)": largest["move_bp"],
        }
    )

    df.index = df["Series"]
    return df[["Date", "Size of Move (bps)"]].to_markdown()


def construct_factor_paths(ar: AnalysisResult) -> str:
    paths = ar.factor_paths.copy()
    paths.index = pd.to_datetime(paths.index).strftime("%Y-%m-%d")

    T_col = [f"T-{n}" for n in reversed(range(1, paths.shape[0] + 1, 1))]

    paths.insert(0, "Day Before Release", T_col)
    paths.columns = [
        paths.columns[0],
        "Level contribution (bps)",
        "Slope contribution to 2s30s (bps)",
        "Curvature contribution to 2s5s10s fly (bps)",
    ]

    paths.index.name = "Date"

    return paths.to_markdown(floatfmt=("", "", ".1f", ".1f", ".1f"))


def construct_historical_percentiles(ar: AnalysisResult) -> str:
    percentiles = ar.historical_move_percentiles[
        ["series", "current_move_bp", "absolute_move_percentile"]
    ].copy()

    percentiles.rename(
        columns={
            "series": "Series",
            "current_move_bp": "Change (bps)",
            "absolute_move_percentile": "Absolute move percentile (%)",
        },
        inplace=True,
    )

    percentiles.index = percentiles["Series"]
    percentiles = percentiles[["Change (bps)", "Absolute move percentile (%)"]]

    return percentiles.to_markdown()
