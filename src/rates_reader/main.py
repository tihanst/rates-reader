from datetime import date, timedelta
from pathlib import Path
import tomllib
from dataclasses import fields
from enum import StrEnum

import pandas as pd

from .analysis import (
    AnalysisRequest,
    calculate_observed_curve_measures,
    generate_curve_analysis,
)

from .context import (
    construct_tenor_summary,
    construct_factor_paths,
    construct_daily_yields,
    contstruct_observed_curve_measures,
    construct_largest_one_day,
    construct_historical_percentiles,
)

from .data_download import main as download_main
from .llm import get_answer, test_answer
from .prompts import ANALYSIS_PROMPT_3, SYSTEM_PROMPT_3, TESTING
from .reporting import save_dashboard

system_prompt = SYSTEM_PROMPT_3
user_prompt = ANALYSIS_PROMPT_3

LOOKBACK_WINDOW: int = -1000000
DATA_RELEASE_DATE: str | date = (
    "9999-99-99"  # "2026-03-11"  # SET THIS TO DATE OF DATA RELEASE
)


def main() -> None:
    project_root = Path(__file__).resolve().parents[2]
    data_file = project_root / "data" / "treasury.parquet"

    settings_path = project_root / "config.toml"

    if not settings_path.exists():
        settings_path = project_root / "config.example.toml"

    with settings_path.open("rb") as f:
        config = tomllib.load(f)

    ust_data_settings = config["analysis"]
    LOOKBACK_WINDOW = ust_data_settings["lookback_window"]
    DATA_RELEASE_DATE = ust_data_settings["event_date"]
    if isinstance(DATA_RELEASE_DATE, str):  # tolerate a quoted "YYYY-MM-DD" as well
        DATA_RELEASE_DATE = date.fromisoformat(DATA_RELEASE_DATE)
    Models = StrEnum("Models", config["models"])

    if not data_file.exists():
        download_main(
            start_date=DATA_RELEASE_DATE - timedelta(4 * 365)
        )  # 4 years of data

    df = pd.read_parquet(data_file)
    request = AnalysisRequest(
        event_date=DATA_RELEASE_DATE,
        lookback_window=LOOKBACK_WINDOW,
    )
    result = generate_curve_analysis(df, request)

    release_name = ust_data_settings["event_name"]
    release_date = result.request.event_date

    start_close_date = result.window_start.strftime("%Y-%m-%d")
    latest_close_date = result.window_end.strftime("%Y-%m-%d")

    print(release_date)
    print(start_close_date)
    print(latest_close_date)

    final_prompt = user_prompt.format(
        release_name=release_name,
        release_date=release_date,
        start_close_date=start_close_date,
        latest_close_date=latest_close_date,
        n_trading_days=result.request.lookback_window,
        construct_tenor_summary_call=construct_tenor_summary(result),
        construct_daily_yields_call=construct_daily_yields(result),
        construct_observed_curve_measures_call=contstruct_observed_curve_measures(
            result
        ),
        construct_largest_one_day_call=construct_largest_one_day(result),
        construct_factor_paths_call=construct_factor_paths(result),
        construct_historical_percentiles_call=construct_historical_percentiles(result),
    )

    print(f"\n\nPROMPT\n\n\n{final_prompt}\n\n\n")

    save_path = get_answer(
        system=system_prompt, user_p=final_prompt, model=Models.MINIMAX
    )

    path = save_dashboard(result=result, output_dir=project_root / "graphs")
    # print(result)
    # print(path.resolve())

    # test_answer(
    #     prompt=TESTING,
    #     report_name="2026-12-17___20_24_20.md"
    #     save_path=save_path,
    #     model=Models.THINKINGMACHINES,
    # )


if __name__ == "__main__":
    main()
