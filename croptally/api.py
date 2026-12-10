import os
from datetime import date, timedelta
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

import httpx
import psycopg
from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, model_validator

from croptally.db import connect

app = FastAPI(title="CropTally", version="0.1.0")
origins = os.getenv("CROPTALLY_WEB_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000")
app.add_middleware(
    CORSMiddleware, allow_origins=[origin.strip() for origin in origins.split(",") if origin.strip()],
    allow_methods=["GET", "POST"], allow_headers=["Authorization", "Content-Type"],
)
PREFIX = "/api/v1"
Crop = Literal["Tomato", "Onion", "Potato"]
MarketId = Annotated[str, Field(min_length=3, max_length=250)]
Amount = Annotated[Decimal, Field(ge=0, le=100_000_000, decimal_places=2, allow_inf_nan=False)]
Quantity = Annotated[Decimal, Field(gt=0, le=100_000, decimal_places=2, allow_inf_nan=False)]
Labels = Annotated[str, Field(min_length=1, max_length=120)]
MARKET_ID = "district || '/' || market"
bearer = HTTPBearer(auto_error=False)


@app.exception_handler(psycopg.Error)
async def database_unavailable(_request: Request, _error: psycopg.Error):
    return JSONResponse({"detail": "Market data is temporarily unavailable."}, status_code=503)


@app.get("/healthz")
def health():
    with connect() as conn:
        conn.execute("SELECT 1 FROM curated_prices LIMIT 1")
    return {"status": "ok"}


@app.get(f"{PREFIX}/markets")
def markets(crop: Crop = "Tomato", through: date | None = None):
    with connect() as conn:
        rows = conn.execute(
            f"""WITH coverage AS (
                   SELECT {MARKET_ID} AS id, district, market, variety, grade,
                          min(observed_on) AS first_report, max(observed_on) AS last_report,
                          count(*) AS reporting_days
                   FROM curated_prices WHERE commodity=%s AND observed_on <= %s
                   GROUP BY district, market, variety, grade
                 ) SELECT c.*, EXISTS (
                   SELECT 1 FROM forecasts f WHERE f.commodity=%s AND f.as_of=%s
                     AND (f.district, f.market, f.variety, f.grade)=(c.district,c.market,c.variety,c.grade)
                 ) AS has_forecast FROM coverage c
                 ORDER BY reporting_days DESC, district, market, variety, grade""",
            (crop, through or date.today(), crop, through or date.today()),
        ).fetchall()
        info = conn.execute(
            """SELECT max(observed_on) AS latest_report,
                      max(observed_on) FILTER (WHERE source='official') AS latest_official
               FROM curated_prices WHERE commodity=%s AND observed_on <= %s""",
            (crop, through or date.today()),
        ).fetchone()
    return {"crop": crop, "series": rows, **info}


@app.get(f"{PREFIX}/forecasts")
def forecasts(crop: Crop, market: MarketId, variety: Labels, grade: Labels, as_of: date | None = None):
    cutoff = as_of or date.today()
    with connect() as conn:
        rows = conn.execute(
            f"""SELECT as_of, horizon, as_of + horizon AS target_date, model, model_version,
                        latest_input, generated_at, price, lower_bound, upper_bound, holdout_actual, metrics
                 FROM forecasts WHERE commodity=%s AND {MARKET_ID}=%s AND variety=%s AND grade=%s
                   AND as_of=%s ORDER BY horizon""",
            (crop, market, variety, grade, cutoff),
        ).fetchall()
        latest = conn.execute(
            f"""SELECT max(observed_on) AS day FROM curated_prices
                 WHERE commodity=%s AND {MARKET_ID}=%s AND variety=%s AND grade=%s AND observed_on<=%s""",
            (crop, market, variety, grade, cutoff),
        ).fetchone()["day"]
    reason = None
    if not rows:
        reason = "no_reports" if latest is None else (
            "stale_reports" if (cutoff - latest).days > 7 else "insufficient_evaluation"
        )
    return {"rows": rows, "reason": reason, "as_of": cutoff, "latest_report": latest}


@app.get(f"{PREFIX}/prices")
def prices(crop: Crop, market: MarketId, variety: Labels, grade: Labels,
           days: Annotated[int, Query(ge=7, le=730)] = 90, through: date | None = None):
    with connect() as conn:
        rows = conn.execute(
            f"""WITH series AS (
                   SELECT observed_on, minimum, modal, maximum, source FROM curated_prices
                   WHERE commodity=%s AND {MARKET_ID}=%s AND variety=%s AND grade=%s
                     AND observed_on<=%s
               ) SELECT * FROM series WHERE observed_on >
                   COALESCE(%s::date, (SELECT max(observed_on) FROM series)) - %s::int
                 ORDER BY observed_on""",
            (crop, market, variety, grade, through or date.today(), through, days),
        ).fetchall()
    return {"rows": rows, "unit": "INR per quintal"}


class Cost(BaseModel):
    category: Literal["transport", "handling", "fees", "packaging", "other"]
    basis: Literal["fixed", "per_quintal"]
    amount: Amount


class Destination(BaseModel):
    market: MarketId
    costs: list[Cost] = Field(max_length=10)


class Comparison(BaseModel):
    crop: Crop
    variety: Labels
    grade: Labels
    observed_on: date
    quantity: Quantity
    origin: MarketId
    destinations: list[Destination] = Field(min_length=1, max_length=8)

    @model_validator(mode="after")
    def unique_markets(self):
        ids = [destination.market for destination in self.destinations]
        if len(ids) != len(set(ids)) or self.origin not in ids:
            raise ValueError("Include the origin and use each market once")
        if self.observed_on > date.today():
            raise ValueError("Choose a historical reporting date")
        return self


def money(value):
    return (value if isinstance(value, Decimal) else Decimal(value)).quantize(Decimal("0.01"))


def calculate_comparison(request, observations):
    ranked, unavailable = [], []
    for candidate in request.destinations:
        row = observations.get(candidate.market)
        if row is None:
            unavailable.append({"market": candidate.market, "reason": "No matching report on this date"})
            continue
        costs = [dict(cost.model_dump(), total=money(cost.amount * (
            request.quantity if cost.basis == "per_quintal" else 1
        ))) for cost in candidate.costs]
        gross = money(row["modal"] * request.quantity)
        total_cost = money(sum(cost["total"] for cost in costs))
        ranked.append({"market": candidate.market, "price": row["modal"], "source": row["source"],
                       "gross": gross, "cost": total_cost, "net": gross - total_cost,
                       "costs": costs, "origin": candidate.market == request.origin})
    ranked.sort(key=lambda row: (-row["net"], row["market"]))
    origin = next((row["net"] for row in ranked if row["origin"]), None)
    place = 0
    previous = None
    for index, row in enumerate(ranked, 1):
        if previous != row["net"]:
            place = index
            previous = row["net"]
        row["rank"] = place
        row["difference_vs_origin"] = row["net"] - origin if origin is not None else None
    return {"observed_on": request.observed_on, "quantity": request.quantity,
            "ranked": ranked, "unavailable": unavailable}


@app.get(f"{PREFIX}/compare/options")
def comparison_options(crop: Crop, variety: Labels, grade: Labels, observed_on: date):
    with connect() as conn:
        rows = conn.execute(
            f"""SELECT {MARKET_ID} AS id, district, market, modal, source FROM curated_prices
                 WHERE commodity=%s AND variety=%s AND grade=%s AND observed_on=%s
                 ORDER BY district, market""",
            (crop, variety, grade, observed_on),
        ).fetchall()
    return {"rows": rows}


@app.post(f"{PREFIX}/compare")
def compare(request: Comparison):
    with connect() as conn:
        rows = conn.execute(
            f"""SELECT {MARKET_ID} AS id, modal, source FROM curated_prices
                 WHERE commodity=%s AND variety=%s AND grade=%s AND observed_on=%s
                   AND ({MARKET_ID})=ANY(%s)""",
            (request.crop, request.variety, request.grade, request.observed_on,
             [item.market for item in request.destinations]),
        ).fetchall()
    return calculate_comparison(request, {row["id"]: row for row in rows})


@app.get(f"{PREFIX}/analytics")
def analytics(crop: Crop = "Tomato", through: date | None = None):
    end = through or date.today()
    with connect() as conn:
        summary = conn.execute(
            """SELECT count(DISTINCT (district, market)) as markets, count(*) as observations,
                      max(observed_on) as latest_report
               FROM curated_prices WHERE commodity=%s AND observed_on<=%s""", (crop, end)
        ).fetchone()
        monthly = conn.execute(
            """SELECT date_trunc('month', observed_on)::date as month,
                      round(percentile_cont(0.5) WITHIN GROUP (ORDER BY modal)::numeric, 2) as median,
                      round(stddev_samp(modal), 2) as volatility,
                      count(*) as observations, count(DISTINCT observed_on) as reporting_days
               FROM curated_prices WHERE commodity=%s AND observed_on BETWEEN %s AND %s
               GROUP BY 1 ORDER BY 1""", (crop, end - timedelta(days=730), end)
        ).fetchall()
    return {"summary": summary, "monthly": monthly}


def account(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]):
    if credentials is None:
        raise HTTPException(401, "Sign in first")
    endpoint, key = os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_ANON_KEY")
    if not endpoint or not key:
        raise HTTPException(503, "Sign-in is unavailable on this instance")
    try:
        response = httpx.get(f"{endpoint.rstrip('/')}/auth/v1/user", timeout=5, headers={
            "apikey": key, "Authorization": f"Bearer {credentials.credentials}",
        })
        if response.status_code in (401, 403):
            raise HTTPException(401, "Session expired")
        response.raise_for_status()
        user_id = UUID(response.json()["id"])
    except (httpx.HTTPError, ValueError, KeyError):
        raise HTTPException(503, "Could not verify the session") from None
    with connect() as conn:
        row = conn.execute("SELECT role FROM account_roles WHERE user_id=%s", (user_id,)).fetchone()
    return {"id": str(user_id), "role": row["role"] if row else "farmer"}


@app.get(f"{PREFIX}/account")
def get_account(user: Annotated[dict, Depends(account)]):
    return user


@app.get(f"{PREFIX}/admin/health")
def admin_health(user: Annotated[dict, Depends(account)]):
    if user["role"] != "admin":
        raise HTTPException(403, "Administrator access required")
    with connect() as conn:
        runs = conn.execute("SELECT * FROM ingestion_runs ORDER BY id DESC LIMIT 20").fetchall()
        last_success = conn.execute(
            "SELECT max(finished_at) AS at FROM ingestion_runs WHERE status='succeeded'"
        ).fetchone()["at"]
        models = conn.execute(
            """SELECT as_of, model, count(*) AS predictions,
                      round(avg((metrics->'selected'->>'mae')::numeric), 2) AS mean_mae
               FROM forecasts GROUP BY as_of, model ORDER BY as_of DESC, model LIMIT 24"""
        ).fetchall()
    return {"runs": runs, "last_success": last_success, "models": models}
