# CropTally

CropTally helps growers compare wholesale markets and estimate what they could earn after selling costs. The Rajasthan pilot covers Tomato, Onion and Potato.

## Data foundation

Run these commands with Docker and [uv](https://docs.astral.sh/uv/) installed.

```sh
docker compose up -d --wait db
uv sync --python 3.13
uv run python -m croptally archive
uv run python -m croptally export-bi
```

The importer fetches 2021–2026 from the pinned archive. Use `--start-year 2025` for a shorter preview. Raw inputs and download manifests go under `data/raw/`; report exports go under `artifacts/`. PostgreSQL stores accepted observations, rejected rows and ingestion runs. Imports publish as a transaction, and repeated imports leave existing observations intact when their values match.

See the [source notes](docs/DATA_SOURCES.md) for reporting coverage, provenance and attribution.
