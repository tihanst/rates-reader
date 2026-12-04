from pathlib import Path

import matplotlib.pyplot as plt

from .analysis import AnalysisResult
from .charting import (
    compose_dashboard,
    plot_curve_breakdown,
    plot_curve_snapshot,
    plot_factor_paths,
)


def save_dashboard(
    result: AnalysisResult,
    output_dir: str | Path,
    filename: str = "total_dashboard.svg",
) -> Path:
    """Render and save a dashboard from completed analytical results."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / filename

    figures = []

    try:
        breakdown = plot_curve_breakdown(
            result.factor_contributions_by_maturity,
            n_days=result.request.lookback_window,
        )
        figures.append(breakdown)

        snapshot_fig, snapshot_ax = plot_curve_snapshot(
            result.curve_snapshot_pct,
        )
        figures.append(snapshot_fig)

        paths_fig, paths_ax = plot_factor_paths(
            result.factor_paths,
            cumulative=True,
        )
        figures.append(paths_fig)

        dashboard = compose_dashboard(
            breakdown,
            (snapshot_fig, snapshot_ax),
            (paths_fig, paths_ax),
            title=(
                f"Treasury curve analysis ahead of {result.request.event_date:%Y-%m-%d}"
            ),
            footnote=(
                f"Observation window: "
                f"{result.window_start:%Y-%m-%d} to "
                f"{result.window_end:%Y-%m-%d}"
            ),
            savepath=str(output_path),
        )
        figures.append(dashboard)

    finally:
        for figure in figures:
            plt.close(figure)

    return output_path
