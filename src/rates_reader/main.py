from datetime import datetime
from pathlib import Path

import pandas as pd

from .analysis import AnalysisRequest, generate_curve_analysis
from .data_download import main as download_main
from .reporting import save_dashboard


LOOKBACK_WINDOW = 10
DATA_RELEASE_DATE = "2026-03-11"  # SET THIS TO DATE OF DATA RELEASE


def main() -> None:
    project_root = Path(__file__).resolve().parents[2]
    data_file = project_root / "data" / "treasury.parquet"

    if not data_file.exists():
        download_main()

    df = pd.read_parquet(data_file)
    request = AnalysisRequest(
        event_date=datetime.strptime(DATA_RELEASE_DATE, "%Y-%m-%d").date(),
        lookback_window=LOOKBACK_WINDOW,
    )
    result = generate_curve_analysis(df, request)

    path = save_dashboard(result=result, output_dir=project_root / "graphs")
    # print(result)
    print(path.resolve())


if __name__ == "__main__":
    main()
