import pandas as pd
import httpx
import datetime
import os
import asyncio
from pathlib import Path


DATA_DIRECTORY = Path(__file__).parent.parent.parent / "data"

API_KEY = os.environ.get("FRED_API_KEY")
BASE_URL = "https://api.stlouisfed.org/fred/series/observations"

BASE_TODAY = datetime.datetime.strptime("2026-11-28", "%Y-%m-%d")
START_DATE = (BASE_TODAY - datetime.timedelta(3 * 365)).strftime("%Y-%m-%d")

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


def save_it(df: pd.DataFrame):
    df.to_parquet(DATA_DIRECTORY / "treasury.parquet")


def main(
    start_date: str = START_DATE,
    maturity_series: dict[str, str] = CORE_MACRO_SERIES,
):
    dat = asyncio.run(fetch_tenor(start_date, maturity_series))

    df = pd.DataFrame(
        data={k: v[1] for k, v in dat.items()}, index=list(dat.values())[0][0]
    )
    df = df.apply(pd.to_numeric, errors="coerce")
    print(df.head())
    print(df.tail())
    save_it(df)


if __name__ == "__main__":
    main()
