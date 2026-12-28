import pandas as pd
import httpx
import datetime
import os
import asyncio
from io import StringIO
from pathlib import Path


DATA_DIRECTORY = Path(__file__).resolve().parents[2] / "data"

API_KEY = os.environ.get("FRED_API_KEY")
BASE_URL = "https://api.stlouisfed.org/fred/series/observations"

UST_RATES_URL = (
    "https://home.treasury.gov/resource-center/data-chart-center/interest-rates"
)
UST_COLUMNS = {
    **{f"DGS{months}MO": f"{months} Mo" for months in (1, 2, 3, 4, 6)},
    **{f"DGS{years}": f"{years} Yr" for years in (1, 2, 3, 5, 7, 10, 20, 30)},
}

# replace in this file's main call
# BASE_TODAY = datetime.datetime.strptime("2026-11-28", "%Y-%m-%d")
# START_DATE = (BASE_TODAY - datetime.timedelta(3 * 365)).strftime("%Y-%m-%d")

FULL_SERIES = {
    "1M": "DGS1MO",
    "3M": "DGS3MO",
    "6M": "DGS6MO",
    "1Y": "DGS1",
    "2Y": "DGS2",
    "3Y": "DGS3",
    "5Y": "DGS5",
    "7Y": "DGS7",
    "10Y": "DGS10",
    "20Y": "DGS20",
    "30Y": "DGS30",
}

CORE_MACRO_SERIES = {
    "2Y": "DGS2",
    "3Y": "DGS3",
    "5Y": "DGS5",
    "7Y": "DGS7",
    "10Y": "DGS10",
    "20Y": "DGS20",
    "30Y": "DGS30",
}

FRONT_END_SERIES = {
    "3M": "DGS3MO",
    "6M": "DGS6MO",
    "1Y": "DGS1",
    "2Y": "DGS2",
    "3Y": "DGS3",
    "5Y": "DGS5",
}

curve_data: dict[str, list[float]] = dict()


async def fetch_tenor(start_date: str, SERIES: dict[str, str]):
    async with httpx.AsyncClient() as client:
        tasks = [
            client.get(
                url=BASE_URL,
                params={
                    "series_id": SERIES[tenor],
                    "api_key": os.getenv("FRED_API_KEY"),
                    "file_type": "json",
                    "observation_start": start_date,
                },
            )
            for tenor in SERIES.keys()
        ]

        resps = await asyncio.gather(*tasks)

        dat = [r.json() for r in resps]

        for key, val in zip(SERIES.keys(), dat):
            dates = []
            values = []
            for item in val["observations"]:
                dates.append(item["date"])
                values.append(item["value"])
            curve_data[key] = (dates, values)

        return curve_data


async def _ust_curve_csv(client: httpx.AsyncClient, path: str) -> pd.DataFrame:
    response = await client.get(f"{UST_RATES_URL}/{path}")
    response.raise_for_status()
    curve = pd.read_csv(StringIO(response.text), dtype=str, index_col="Date")
    curve.index = pd.to_datetime(curve.index, format="%m/%d/%Y")
    return curve


async def ust_fetch_tenor(
    start_date: datetime.date, maturity_series: dict[str, str]
) -> dict[str, tuple[list[str], list[str]]]:
    """Fetch daily Treasury par yields using the labels and series IDs used by FRED."""
    if not maturity_series:
        raise ValueError("Select at least one Treasury maturity.")
    unsupported = set(maturity_series.values()) - UST_COLUMNS.keys()
    if unsupported:
        raise ValueError(
            f"Unsupported Treasury series: {', '.join(sorted(unsupported))}"
        )

    start = max(
        pd.Timestamp(start_date).normalize(),
        pd.Timestamp("1990-01-02"),
    )
    async with httpx.AsyncClient(follow_redirects=True, timeout=30) as client:
        latest = await _ust_curve_csv(
            client, "current-month/par-yield-curve/csv/current-month.csv"
        )
        if latest.empty:
            raise ValueError(
                "Treasury's current-month yield curve CSV has no observations."
            )
        month_start = latest.index.max().replace(day=1)
        frames = []
        if start < month_start:
            last_archive_year = (month_start - pd.Timedelta(days=1)).year
            for year in range(start.year, last_archive_year + 1):
                archive = (
                    f"daily-treasury-rate-archives/par-yield-curve-rates-{year}.csv"
                )
                frames.append(await _ust_curve_csv(client, archive))
        frames.append(latest)

    curve = pd.concat(frames)
    # The current-month file takes precedence where the annual archive overlaps.
    curve = curve.loc[~curve.index.duplicated(keep="last")]
    # FRED includes weekday holidays as missing observations.
    weekdays = pd.bdate_range(start, latest.index.max())
    columns = [UST_COLUMNS[series_id] for series_id in maturity_series.values()]
    curve = curve.reindex(index=weekdays, columns=columns).fillna(".")
    curve.columns = list(maturity_series)
    dates = weekdays.strftime("%Y-%m-%d").tolist()
    return {label: (dates, curve[label].tolist()) for label in maturity_series}


def save_it(df: pd.DataFrame):
    DATA_DIRECTORY.mkdir(exist_ok=True)
    df.to_parquet(DATA_DIRECTORY / "treasury.parquet")


def main(
    start_date: datetime.date | str,
    maturity_series: dict[str, str] = CORE_MACRO_SERIES,
):
    if not isinstance(start_date, datetime.date):
        start_date = datetime.date.fromisoformat(start_date)
    dat = asyncio.run(ust_fetch_tenor(start_date, maturity_series))

    df = pd.DataFrame(
        data={k: v[1] for k, v in dat.items()}, index=list(dat.values())[0][0]
    )
    df = df.apply(pd.to_numeric, errors="coerce")
    print(df.head())
    print(df.tail())
    save_it(df)


if __name__ == "__main__":
    import tomllib

    root = Path(__file__).resolve().parents[2]
    config = root / "config.toml"
    with config.open("rb") as f:
        event_date = tomllib.load(f)["analysis"]["event_date"]
    start_date = (
        pd.Timestamp(event_date) - pd.DateOffset(years=4)
    ).date()  # Only use 3 years but keep 4 as large buffer
    main(start_date=start_date)
