# CropTally

**Crop market intelligence and selling decisions for Rajasthan.** Compare tomato, onion and potato prices across wholesale markets, account for selling costs, and see how the decision changes under forecast uncertainty.

[Open the live demo](https://croptally.vercel.app/) · [API documentation](https://croptally-api.vercel.app/docs) · [Power BI and walkthrough downloads](https://github.com/Bhumit267/croptally/releases/tag/v1.0.0) · [Data sources](docs/DATA_SOURCES.md)

![CropTally market overview showing Rajasthan crop metrics and reported prices](docs/assets/overview.png)

## Try the main workflows

1. **Explore prices.** Select a crop, district, variety and grade to see daily price observations and coverage.
2. **Compare selling costs.** Turn on Historical demo, add a destination, and enter fixed or per-quintal estimates. Compare net proceeds against the origin market.
3. **View a forecast.** Open Price forecasts to see retrospective 1-, 3- and 7-day estimates, observed outcomes where available, and a sell-now-or-wait scenario.

The archive contains **116,580 accepted observations** from January 2021 through April 2026. The historical forecast demo uses a cutoff of **15 October 2025**. In a separate retrospective comparison across **228 matched days**, the net-proceeds rule averaged **₹660.09 more** per 50-quintal load than the headline-price rule under illustrative transport costs. The archive and its reporting limitations are described in the [evaluation notes](docs/EVALUATION.md).

## Run locally

Install Docker, [uv](https://docs.astral.sh/uv/) and Node.js 24. Run the commands below from the repository root.

```sh
docker compose up -d --wait db
uv sync --locked --python 3.13 --group ml
uv run --group ml python -m croptally archive
uv run --group ml python -m croptally forecast --demo
uv run --group ml uvicorn croptally.api:app --port 8000
```

Start the frontend in a second terminal.

```sh
cd frontend
npm ci
npm run dev
```

Open `http://localhost:3000`. PostgreSQL runs on local port `55432`; FastAPI serves OpenAPI metadata at `http://localhost:8000/docs`. If port 3000 is occupied, start Next.js with `npm run dev -- --port 3300`.

## Architecture and operations

AGMARKNET-derived Parquet → DuckDB filtering and Python validation → PostgreSQL observations and SQL views → FastAPI and Next.js. The offline forecasting job evaluates models and publishes versioned forecasts to PostgreSQL. Power BI reads independently published exports from the same curated views. The hosted preview uses two Vercel projects and a dedicated Supabase database and Auth project. The repository also includes a Render blueprint for the API.

The hosted API connects with a read-only database role. GitHub Actions uses a separate writer role and refreshes only when `OGD_API_KEY` is configured. A failed import preserves the previous published observations. The current AGMARKNET API’s data response still needs authenticated verification. Until then, the hosted app uses the dated archive and withholds stale current forecasts.

Visitor tools are open without an account. New signed-in users receive farmer access by default. An operator can assign `analyst` or `admin` access by adding the verified Supabase user ID to `account_roles`; administer the hosted table in the `croptally` schema. Keep the service’s database URL and the refresh credential in your deployment secrets.

## Test and reproduce

```sh
uv run --group ml pytest -q
uv run --group ml ruff check .
uv run python -m croptally backtest
uv run python -m croptally export-bi
```

With both local services and the archive running, execute `npm run test:e2e` in `frontend`. Set `CROPTALLY_TEST_URL` to change the target. The separate Power BI project and report refresh notes are in [powerbi](powerbi/README.md).
