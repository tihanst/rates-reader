import pandas as pd
import datetime
from pathlib import Path
from sklearn.decomposition import PCA
import numpy as np


def produce_PCA_df(original_data: pd.DataFrame, PC_number: int = 3) -> pd.DataFrame:
    X = original_data.to_numpy()
    pca = PCA()
    pca.fit(X)

    # Orient eigenvectors consistently such that:
    # 1. Positive level = higher yields
    # 2. Positive slope = steepening (30Y relative to 2Y)
    # 3. Positive curvature = belly underperformance in 2s5s10s
    L = pca.components_.T[:, :PC_number]
    # 1
    L[:, 0] *= np.sign(L[:, 0].mean())
    # 2
    L[:, 1] *= np.sign(L[-1, 1] - L[0, 1])
    # 3
    L[:, 2] *= np.sign(2 * L[2, 2] - L[0, 2] - L[4, 2])

    L_df = pd.DataFrame(data=L, columns=["level", "slope", "curv"])
    return L_df


def select_event_data(
    event_date: datetime.datetime, df: pd.DataFrame, lookback_window: int = 10
) -> pd.DataFrame:
    pass
    if event_date < df.index[0] or event_date > df.index[-1]:
        raise ValueError(f"Event date {event_date} is outside of dataset range.")

    if event_date - datetime.timedelta(lookback_window) < df.index[0]:
        raise ValueError(
            f"Lookback window of {lookback_window} is outside of dataset range - choose a shorter window."
        )

    end = df.index.searchsorted(event_date, side="left")
    start = end - lookback_window

    if start < 0:
        raise ValueError(
            f"Lookback window of {lookback_window} trading days is outside of "
            f"dataset range - choose a shorter window."
        )

    return df.iloc[start:end].copy()


def chart_cumulative_factors(data: pd.DataFrame):
    plot_dir = Path(__file__).parent.parent.parent / "graphs"

    # Convert to bps
    data = 100 * data
    ax = data.plot(y=list(data.columns), kind="line")
    fig = ax.get_figure()
    fig.savefig(plot_dir / "example.png")
