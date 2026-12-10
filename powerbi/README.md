# CropTally Power BI report

The release includes a refreshed `.pbix` verified in Power BI Desktop. To edit the source, open `CropTally.pbip` in a current version of Power BI Desktop and choose **Refresh**. If prompted for the release download's authentication method, choose **Anonymous**. The project uses Power BI Enhanced Report Format and an import model defined with TMDL. [Download CropTally.pbix](https://github.com/Bhumit267/croptally/releases/download/v1.0.0/CropTally.pbix)

- **Price trends and seasonality** shows weighted monthly modal prices with crop, district and market filters.
- **Market reporting and volatility** shows reporting-day coverage for reported series-months, counts and market-level volatility.

Weighted modal price uses the observed day count of each market–variety–grade series. Reporting completeness compares observed dates with calendar days in the series-months included by the filters. Months with no observations for the series are absent. The final month in the snapshot is partial. `uv run python -m croptally export-bi` regenerates the source CSVs from the curated PostgreSQL views.

[Download the verified SQL exports](https://github.com/Bhumit267/croptally/releases/tag/data-2026-04-20) · [Source attribution](../docs/DATA_SOURCES.md)
