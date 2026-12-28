import numpy as np
import pandas as pd
import re
import matplotlib.pyplot as plt

BACKGROUND = "#FEFEFA"
COLORS = {
    "total": "#696969",
    "level": "#72A0C1",
    "slope": "#B31B1B",
    "curv": "#008080",
}


def plot_curve_breakdown(
    df: pd.DataFrame,
    title: str = None,
    slope_pair=("2Y", "30Y"),
    fly=("2Y", "5Y", "10Y"),
    n_days: int = 10,
    zscores=None,
    ylim=None,
    savepath: str = None,
):
    """Four bar panels on one y-axis: total change = level + slope + curvature.

    df : DataFrame indexed by maturity (short to long, e.g. "2Y" ... "30Y"),
         with columns "total", "level", "slope", "curv", all in basis points.
         "total" is the actual change; the other three are each factor's piece
         (loading x score) at each maturity.
    slope_pair : (short, long) maturities for the slope heading: long minus short.
                 Default ("2Y", "30Y") gives the 2s30s spread.
    fly        : (short wing, belly, long wing) for the curvature heading.
                 Butterfly= 2*belly - short wing - long wing.
                 Default ("2Y", "5Y", "10Y") gives the 2s5s10s butterfly.
    n_days     : length of the pre-data window in trading days (used in the footnote).
    zscores  : optional (level, slope, curvature) z-scores for the footnote.
    ylim     : optional (low, high) for the shared y-axis.
    savepath : optional file path, e.g. "test_decomp.png".
    """
    missing = {
        "Actual change (bps)",
        "PCA level (bps)",
        "PCA slope (bps)",
        "PCA curvature (bps)",
    } - set(df.columns)
    if missing:
        raise ValueError(f"df is missing columns: {sorted(missing)}")

    mats = [str(m) for m in df.index]
    total, level, slope, curv = (
        df[c].to_numpy(dtype=float)
        for c in [
            "Actual change (bps)",
            "PCA level (bps)",
            "PCA slope (bps)",
            "PCA curvature (bps)",
        ]
    )
    for m in (*slope_pair, *fly):
        if m not in mats:
            raise ValueError(f"maturity {m!r} not in df.index {mats}")
    s_short, s_long = (mats.index(m) for m in slope_pair)
    w_short, belly, w_long = (mats.index(m) for m in fly)

    short = lambda m: m[:-1] if m.endswith("Y") else m  # "2Y" -> "2" for "2s30s"
    slope_name = "".join(f"{short(m)}s" for m in slope_pair)  # "2s30s"
    fly_name = "".join(f"{short(m)}s" for m in fly)  # "2s5s10s"

    level_avg = level.mean()
    slope_spread = slope[s_long] - slope[s_short]  # e.g. 30y - 2y
    curv_fly = 2 * curv[belly] - curv[w_short] - curv[w_long]  # e.g. 2 * 5y - 2y - 10y
    leftover = total - (level + slope + curv)

    panels = [
        (
            "Actual change",
            f"{mats[0]} {total[0]:+.0f}bp, {mats[-1]} {total[-1]:+.1f}bp",
            total,
            COLORS["total"],
        ),
        (
            "= Level piece",
            f"about {level_avg:+.1f}bp on average",
            level,
            COLORS["level"],
        ),
        (
            "+ Slope piece",
            f"{slope_name}: {slope_spread:+.1f}bp",
            slope,
            COLORS["slope"],
        ),
        (
            "+ Curvature piece",
            f"{fly_name} fly: {curv_fly:+.1f}bp",
            curv,
            COLORS["curv"],
        ),
    ]

    if ylim is None:
        allv = np.concatenate([total, level, slope, curv])
        lo, hi = min(0.0, allv.min()), max(0.0, allv.max())
        pad = 0.1 * ((hi - lo) or 1.0)
        ylim = (lo - pad, hi + pad)

    fig, axes = plt.subplots(1, 4, figsize=(13, 4.2), sharey=True)
    fig.set_facecolor(BACKGROUND)
    x = np.arange(len(mats))
    for ax, (head, sub, vals, color) in zip(axes, panels):
        ax.set_facecolor(BACKGROUND)
        ax.bar(x, vals, color=color, width=0.7)
        ax.axhline(0, color="#c3c2b7", linewidth=1)
        ax.set_title(f"{head}\n{sub}", fontsize=10, loc="left")
        ax.set_xticks(x)
        ax.set_xticklabels(mats, fontsize=9)
        ax.set_ylim(*ylim)
        ax.grid(axis="y", color="#e1e0d9", linewidth=0.8)
        ax.set_axisbelow(True)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
    axes[0].set_ylabel("Change (bp)")

    fig.suptitle(
        title
        or f"Curve move decomposed into level, slope and curvature components for {n_days}-day pre-data trading window",
        x=0.01,
        ha="left",
        fontsize=12,
    )

    worst = int(np.argmax(np.abs(leftover)))
    foot = (
        f"Colored bars: cumulative contribution of each factor (level, slope, curvature) to the yield change "
        f"over the {n_days}-day pre-data window. Max residual (PCs 4-{len(mats)}): "
        f"{abs(leftover[worst]):.1f}bp ({mats[worst]})."
    )

    # foot = (
    #     "Colored bars: how much each shape (level, slope, curvature) moved each yield over the period. "
    #     f"Part of the actual change the three shapes miss: at most {abs(leftover[worst]):.1f}bp ({mats[worst]})."
    # )
    # foot = (
    #     f"Largest leftover after three factors: {np.abs(leftover).max():.1f}bp. "
    #     "Each piece = window score x that factor's loadings."
    # )
    if zscores is not None:
        foot += f"   z-scores: level {zscores[0]:+.1f}, slope {zscores[1]:+.1f}, curvature {zscores[2]:+.1f}"
    fig.text(0.01, 0.01, foot, fontsize=8.5, color="#5f5e5a")
    fig.tight_layout(rect=(0, 0.04, 1, 0.95))

    if savepath:
        fig.savefig(savepath, dpi=200, facecolor=BACKGROUND)
    return fig


if __name__ == "__main__":
    example = pd.DataFrame(
        {
            "total": [-29.6, -23.2, -18.4, -11.6, -6.4, 0.6, 5.9],
            "level": [-12.5, -12.9, -12.9, -12.6, -12.2, -11.5, -10.9],
            "slope": [-13.2, -10.3, -5.3, -1.6, 2.9, 12.7, 19.4],
            "curv": [-3.0, -1.1, 1.4, 2.7, 2.7, 0.2, -2.5],
        },
        index=["2Y", "3Y", "5Y", "7Y", "10Y", "20Y", "30Y"],
    )
    plot_curve_breakdown(
        example,
        title="Curve move, Jul 03, 2018 to Jul 17, 2018",
        zscores=(-0.8, 2.7, 1.4),
        savepath="test_decomp.png",
    )


# -----

"""
Two charts for a pre-data look-back window. Both accept an optional matplotlib `ax`,
so they can later be placed inside a larger figure next to the factor-breakdown panels.

1. plot_curve_snapshot : the yield curve at the start and at the end of the window.
2. plot_factor_paths   : the cumulative path of the level, slope and curvature factors
                         through the window.
"""

COLORS2 = {
    "start": "#888780",
    "end": "#2a78d6",
    "level": "#2a78d6",
    "slope": "#eb6834",
    "curv": "#1baf7a",
}


def _style(ax):
    ax.grid(axis="y", color="#e1e0d9", linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)


def _years(label) -> float:
    """'3M' -> 0.25, '2Y' -> 2.0 (any letter case), so maturities are spaced by their real length."""
    m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*([my])\s*", str(label).lower())
    if not m:
        raise ValueError(
            f"can't read maturity label {label!r}; use labels like '3M' or '10Y'"
        )
    n, unit = float(m.group(1)), m.group(2)
    return n / 12 if unit == "m" else n


def plot_curve_snapshot(
    df: pd.DataFrame,
    ax=None,
    title: str = None,
    label_changes: bool = True,
    spacing: str = "years",
    save_path: str = None,
):
    """Yield curve at the start and end of the look-back window.

    df : DataFrame indexed by maturity (short to long, e.g. "2Y" ... "30Y"; any letter case),
         with exactly two columns of yield LEVELS in percent:
         first column = first date of the window, second column = last date before the release.
         Column names are used in the legend (dates or strings both work).
    label_changes : write the change in bp above each point of the end curve.
    spacing : "years" spaces maturities by their length (2Y and 3Y close, 20Y and 30Y far);
              "even" spaces them evenly.
    """
    if df.shape[1] != 2:
        raise ValueError(
            "df needs exactly two columns: start-of-window and end-of-window yields"
        )
    if ax is None:
        fig, ax = plt.subplots(figsize=(7, 4.2))
    else:
        fig = ax.figure

    fig.set_facecolor(BACKGROUND)
    ax.set_facecolor(BACKGROUND)

    mats = [str(m).upper() for m in df.index]  # display as 3M, 2Y, 30Y
    x = (
        np.array([_years(m) for m in mats])
        if spacing == "years"
        else np.arange(len(mats))
    )
    start_col, end_col = df.columns
    start, end = df[start_col].to_numpy(float), df[end_col].to_numpy(float)
    fmt = lambda c: c.strftime("%b %d, %Y") if hasattr(c, "strftime") else str(c)

    ax.plot(
        x,
        start,
        color=COLORS2["start"],
        linewidth=2,
        linestyle="--",
        marker="o",
        markersize=5,
        label=f"Window start ({fmt(start_col)})",
    )
    ax.plot(
        x,
        end,
        color=COLORS2["end"],
        linewidth=2,
        marker="o",
        markersize=6,
        label=f"Window end ({fmt(end_col)})",
    )

    if label_changes:
        change_bp = (end - start) * 100
        for xi, yi, si, c in zip(x, end, start, change_bp):
            above = yi >= si
            ax.annotate(
                f"{c:+.0f}",
                (xi, yi),
                textcoords="offset points",
                xytext=(0, 8 if above else -14),
                ha="center",
                fontsize=8.5,
                color="#5f5e5a",
            )

    ax.set_xticks(x)
    ax.set_xticklabels(mats, fontsize=9)
    ax.set_ylabel("Yield (%)")
    ax.set_title(
        title or "Yield curve at the start and end of the pre-data look-back window",
        fontsize=10,
        loc="left",
    )
    lo, hi = min(start.min(), end.min()), max(start.max(), end.max())
    pad = 0.15 * ((hi - lo) or 0.5)
    ax.set_ylim(lo - pad, hi + pad)
    ax.legend(frameon=False, fontsize=9, loc="best")
    _style(ax)

    if save_path:
        fig.savefig(save_path, dpi=200, facecolor=fig.get_facecolor())
    return fig, ax


def plot_factor_paths(
    df: pd.DataFrame,
    ax=None,
    title: str = None,
    cumulative: bool = False,
    day_labels: str = "relative",
    slope_name: str = "2s30s",
    fly_name: str = "2s5s10s",
    save_path: str | None = None,
):
    """Cumulative level, slope and curvature over the look-back window.

    df : DataFrame indexed by date (one row per window day, oldest first),
         with columns "level", "slope", "curv" in basis points:
           level = average move across maturities
           slope = contribution to the long-minus-short spread (e.g. 2s30s)
           curv  = contribution to the butterfly (e.g. 2s5s10s)
         By default these are DAILY values and the function adds them up.
         Pass cumulative=True if they are already running totals.
    day_labels : "relative" labels days -10 ... -1 (days before the release); "dates" uses the index.
    """
    missing = {"level", "slope", "curv"} - set(df.columns)
    if missing:
        raise ValueError(f"df is missing columns: {sorted(missing)}")
    if ax is None:
        fig, ax = plt.subplots(figsize=(7, 4.2))
    else:
        fig = ax.figure

    fig.set_facecolor(BACKGROUND)
    ax.set_facecolor(BACKGROUND)

    vals = df[["level", "slope", "curv"]].astype(float)
    paths = vals if cumulative else vals.cumsum()
    # Start every line at zero at the close before the first window day.
    paths = pd.concat(
        [pd.DataFrame([[0.0, 0.0, 0.0]], columns=paths.columns), paths],
        ignore_index=True,
    )

    n = len(df)
    x = np.arange(n + 1)  # 0 = close before the window; 1..n = window days

    series = [
        ("level", "Level (avg bp)", COLORS["level"], "-", "o"),
        ("slope", f"Slope ({slope_name}, bp)", COLORS["slope"], "--", "s"),
        ("curv", f"Curvature ({fly_name} fly, bp)", COLORS["curv"], ":", "^"),
    ]
    for col, label, color, ls, mk in series:
        y = paths[col].to_numpy()
        ax.plot(
            x,
            y,
            color=color,
            linewidth=2,
            linestyle=ls,
            marker=mk,
            markersize=4.5,
            label=f"{label}: {y[-1]:+.0f}",
        )
        ax.annotate(
            f"{y[-1]:+.0f}",
            (x[-1], y[-1]),
            textcoords="offset points",
            xytext=(6, 0),
            va="center",
            fontsize=9,
            color="#2c2c2a",
        )

    ax.axhline(0, color="#c3c2b7", linewidth=1)
    if day_labels == "dates":
        ticks = ["start"] + [
            d.strftime("%b %d") if hasattr(d, "strftime") else str(d) for d in df.index
        ]
    else:
        ticks = ["start"] + [str(i) for i in range(-n, 0)]
    ax.set_xticks(x)
    ax.set_xticklabels(ticks, fontsize=8.5, rotation=0 if day_labels != "dates" else 45)
    ax.set_xlim(-0.3, n + 0.8)
    ax.set_xlabel("Trading days before release" if day_labels != "dates" else "")
    ax.set_ylabel("Cumulative change (bp)")
    ax.set_title(
        title or "Cumulative factor moves over the look-back window",
        fontsize=10,
        loc="left",
    )
    ax.legend(frameon=False, fontsize=9, loc="best")
    _style(ax)

    if save_path:
        fig.savefig(save_path, dpi=200, facecolor=fig.get_facecolor())

    return fig, ax


def compose_dashboard(
    breakdown,
    snapshot,
    paths,
    title=None,
    footnote=None,
    dpi=200,
    width_in=14,
    gap=0.02,
    savepath=None,
):
    """Breakdown on top (full width); snapshot bottom-left; factor paths bottom-right."""

    def as_figure(obj):
        """Accept either a Figure or a (fig, ax) tuple."""
        return obj[0] if isinstance(obj, tuple) else obj

    def pixels(fig):
        """Render a figure to an RGBA array using matplotlib alone."""
        fig.set_dpi(dpi)  # uses compose_dashboard's dpi directly
        fig.canvas.draw()
        return np.asarray(fig.canvas.buffer_rgba())

    top, left, right = (pixels(as_figure(f)) for f in (breakdown, snapshot, paths))
    aspect = lambda a: a.shape[0] / a.shape[1]  # height / width

    # Everything in units of the figure width (width = 1).
    top_h = aspect(top)
    row_h = (1 - gap) / (
        1 / aspect(left) + 1 / aspect(right)
    )  # shared bottom-row height
    left_w, right_w = row_h / aspect(left), row_h / aspect(right)
    title_h = 0.04 if title else 0.0
    foot_h = 0.025 if footnote else 0.0
    total_h = title_h + top_h + gap + row_h + foot_h

    fig = plt.figure(figsize=(width_in, width_in * total_h), dpi=dpi)

    def place(img, x, y, w, h):  # x, y, w, h in width units
        ax = fig.add_axes([x, y / total_h, w, h / total_h])
        ax.imshow(img, interpolation="antialiased")
        ax.axis("off")

    y = foot_h
    place(left, 0, y, left_w, row_h)
    place(right, 1 - right_w, y, right_w, row_h)
    y += row_h + gap
    place(top, 0, y, 1, top_h)

    if title:
        fig.text(0.01, 1 - (title_h / 2) / total_h, title, fontsize=13, va="center")
    if footnote:
        fig.text(
            0.01,
            (foot_h / 2) / total_h,
            footnote,
            fontsize=8.5,
            va="center",
            color="#5f5e5a",
        )
    if savepath:
        fig.savefig(savepath, dpi=dpi)
    return fig
