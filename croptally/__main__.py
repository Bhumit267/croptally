import argparse
import json
from datetime import date
from pathlib import Path

from croptally.db import connect, migrate
from croptally.ingest import archive_rows, ingest, official_rows


def export_bi(directory):
    directory.mkdir(parents=True, exist_ok=True)
    queries = {
        "monthly_prices": "SELECT * FROM monthly_prices ORDER BY commodity, district, market, month",
        "coverage": """SELECT commodity, district, market, variety, grade, count(*) AS reporting_days,
                              min(observed_on) AS first_report, max(observed_on) AS last_report
                       FROM curated_prices GROUP BY commodity, district, market, variety, grade
                       ORDER BY commodity, district, market, variety, grade""",
    }
    with connect() as conn:
        for name, query in queries.items():
            with (
                (directory / f"{name}.csv").open("wb") as output,
                conn.cursor().copy(f"COPY ({query}) TO STDOUT WITH CSV HEADER") as stream,
            ):
                for chunk in stream:
                    output.write(chunk)


def main():
    parser = argparse.ArgumentParser(prog="python -m croptally")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("migrate")
    archive = commands.add_parser("archive")
    archive.add_argument("--start-year", type=int, default=2021)
    archive.add_argument("--end-year", type=int, default=2026)
    commands.add_parser("refresh")
    commands.add_parser("backtest")
    report = commands.add_parser("export-bi")
    report.add_argument("--directory", type=Path, default=Path("artifacts/bi"))
    forecast = commands.add_parser("forecast")
    forecast.add_argument("--as-of", type=date.fromisoformat)
    forecast.add_argument("--demo", action="store_true")
    args = parser.parse_args()
    if args.command == "migrate":
        migrate()
    elif args.command == "archive":
        if not 2001 <= args.start_year <= args.end_year <= 2026:
            parser.error("Choose a year range between 2001 and 2026 for the pinned archive")
        migrate()
        print(json.dumps(ingest("archive", archive_rows(args.start_year, args.end_year))))
    elif args.command == "refresh":
        migrate()
        print(json.dumps(ingest("official", official_rows())))
    elif args.command == "export-bi":
        export_bi(args.directory)
    elif args.command == "backtest":
        from croptally.backtest import compare_strategies

        print(json.dumps(compare_strategies(), default=str, indent=2))
    elif args.command == "forecast":
        from croptally.forecast import DEMO_DATE, publish

        migrate()
        publish(args.as_of or (DEMO_DATE if args.demo else date.today()), retrospective=args.demo)


if __name__ == "__main__":
    main()
