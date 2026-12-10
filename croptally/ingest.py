import hashlib
import json
import os
import re
import tempfile
from collections import Counter
from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

import duckdb
import httpx
from psycopg.types.json import Jsonb

from croptally.db import connect

REVISION = "62ad5b49bc00c60b6303ddf3d74ea0718addb59b"
ARCHIVE = (
    "https://huggingface.co/datasets/DHIVAKARNAIDUSUNKARI/mandi-india-daily-prices-2001-2026"
)
OFFICIAL = "https://api.data.gov.in/resource/9ef84268-d588-465a-a308-a864a43d0070"
CROPS = ("Tomato", "Onion", "Potato")
DATA = Path(os.environ.get("CROPTALLY_DATA_DIR", "data"))
KEY_COLUMNS = ("district", "market", "commodity", "variety", "grade", "observed_on")


def utc_now():
    return datetime.now(UTC)


def save_bytes(destination, chunks):
    destination.parent.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256()
    with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False) as target:
        try:
            for chunk in chunks:
                digest.update(chunk)
                target.write(chunk)
            target.close()
            os.replace(target.name, destination)
        finally:
            Path(target.name).unlink(missing_ok=True)
    return digest.hexdigest()


def archive_rows(start_year, end_year):
    sources = []
    with httpx.Client(follow_redirects=True, timeout=90) as client, duckdb.connect() as engine:
        for year in range(start_year, end_year + 1):
            filename = f"mandi_daily_{year}.parquet"
            path = DATA / "raw" / REVISION / filename
            manifest_path = path.with_suffix(".json")
            url = f"{ARCHIVE}/resolve/{REVISION}/data/mandi_daily_by_year/{filename}"
            if not path.is_file() or not manifest_path.is_file():
                with client.stream("GET", url) as response:
                    response.raise_for_status()
                    digest = save_bytes(path, response.iter_bytes())
                manifest = {"url": url, "revision": REVISION, "sha256": digest,
                            "retrieved_at": utc_now().isoformat()}
                save_bytes(manifest_path, [json.dumps(manifest, indent=2).encode()])
            if not manifest_path.is_file():
                raise ValueError(f"Source manifest missing for {filename}")
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            with path.open("rb") as raw:
                if hashlib.file_digest(raw, "sha256").hexdigest() != manifest["sha256"]:
                    raise ValueError(f"Checksum mismatch for {filename}")
            sources.append(manifest)
            result = engine.execute(
                """SELECT District, Market, Commodity, Variety, Grade, Arrival_Date,
                          Min_Price, Modal_Price, Max_Price
                   FROM read_parquet(?)
                   WHERE lower(trim(State)) = 'rajasthan'
                     AND lower(trim(Commodity)) IN ('tomato', 'onion', 'potato')""",
                [str(path)],
            )
            for row in result.fetchall():
                yield dict(zip((*KEY_COLUMNS, "minimum", "modal", "maximum"), row, strict=True))
    print(f"Verified {len(sources)} archive shard(s).", flush=True)


def official_rows():
    key = os.environ.get("OGD_API_KEY")
    if not key:
        raise ValueError("OGD_API_KEY is required to request official prices")
    stamp = utc_now().strftime("%Y%m%dT%H%M%S%fZ")
    directory = DATA / "raw" / "official" / stamp
    raw_fields = ("district", "market", "commodity", "variety", "grade", "arrival_date",
                  "min_price", "modal_price", "max_price")
    pages = []
    rows = []
    with httpx.Client(timeout=25, transport=httpx.HTTPTransport(retries=2)) as client:
        for crop in CROPS:
            offset = 0
            while True:
                params = {"api-key": key, "format": "json", "limit": 500, "offset": offset,
                          "filters[state.keyword]": "Rajasthan", "filters[commodity]": crop}
                try:
                    response = client.get(OFFICIAL, params=params)
                    response.raise_for_status()
                except httpx.HTTPStatusError as error:
                    raise ValueError(f"OGD refused the request (HTTP {error.response.status_code})") from None
                except httpx.RequestError:
                    raise ValueError("Could not reach the OGD resource") from None
                payload = response.json()
                records = payload.get("records")
                if not isinstance(records, list) or "total" not in payload:
                    raise ValueError("OGD response lacks a valid page of records")
                total = int(payload["total"])
                if total < 0 or offset + len(records) > total:
                    raise ValueError("OGD page does not match its reported total")
                filename = f"{crop.lower()}-{offset}.json"
                # Save the data records only. Responses can include echoed request parameters.
                digest = save_bytes(directory / filename, [json.dumps(records).encode()])
                pages.append({"file": filename, "sha256": digest, "count": len(records)})
                for record in records:
                    if normalize(record.get("state")).lower() != "rajasthan" or (
                        normalize(record.get("commodity")).lower() != crop.lower()
                    ):
                        raise ValueError("OGD returned a row outside the requested filters")
                    rows.append(dict(zip((*KEY_COLUMNS, "minimum", "modal", "maximum"),
                                         (record.get(field) for field in raw_fields), strict=True)))
                offset += len(records)
                if offset >= total:
                    break
                if not records:
                    raise ValueError("OGD stopped pagination before the reported total")
    manifest = {"url": OFFICIAL, "retrieved_at": utc_now().isoformat(), "pages": pages}
    save_bytes(directory / "manifest.json", [json.dumps(manifest, indent=2).encode()])
    yield from rows


def normalize(value):
    return " ".join(str(value or "").strip().split())


def parse_row(row):
    identity = tuple(normalize(row[name]).title() for name in KEY_COLUMNS[:5])
    if not all(identity[:3]) or identity[2] not in CROPS:
        raise ValueError("missing_or_unknown_market_identity")
    district, market, crop, variety, grade = identity
    day = str(row["observed_on"] or "")
    try:
        if re.fullmatch(r"\d{2}/\d{2}/\d{4}", day):
            observed = datetime.strptime(day, "%d/%m/%Y").date()
        else:
            observed = date.fromisoformat(day)
        if not 2001 <= observed.year or observed > utc_now().date():
            raise ValueError
    except ValueError:
        raise ValueError("invalid_date") from None
    prices = []
    for field in ("minimum", "modal", "maximum"):
        try:
            price = Decimal(str(row[field]).replace(",", "")).quantize(Decimal("0.01"))
            if not price.is_finite() or not 0 < price <= Decimal("99999999999.99"):
                raise InvalidOperation
        except (InvalidOperation, ValueError):
            raise ValueError("invalid_price") from None
        prices.append(price)
    if not prices[0] <= prices[1] <= prices[2]:
        raise ValueError("inconsistent_price_range")
    return (district, market, crop, variety or "Unspecified", grade.upper() or "UNSPECIFIED",
            observed, *prices)


def clean(rows):
    entries = {}
    collisions = set()
    rejections = []
    counts = Counter()
    for row in rows:
        counts["input"] += 1
        raw = json.loads(json.dumps(row, default=str))
        try:
            good = parse_row(row)
        except ValueError as error:
            rejections.append((str(error), raw))
            continue
        key = good[:6]
        if key in collisions:
            rejections.append(("conflicting_observation", raw))
        elif key not in entries:
            entries[key] = (good, raw)
        elif good == entries[key][0]:
            counts["duplicates"] += 1
        else:
            collisions.add(key)
            rejections.append(("conflicting_observation", entries.pop(key)[1]))
            rejections.append(("conflicting_observation", raw))
    counts["accepted"] = len(entries)
    counts["rejected"] = len(rejections)
    return [item[0] for item in entries.values()], rejections, dict(counts)


def ingest(source, rows):
    with connect() as conn:
        run_id = conn.execute(
            "INSERT INTO ingestion_runs (source) VALUES (%s) RETURNING id", (source,)
        ).fetchone()["id"]
    counts = {}
    try:
        accepted, rejections, counts = clean(rows)
        if not accepted:
            raise ValueError("No valid Rajasthan observations to publish")
        with connect() as conn, conn.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(77461302)")
            newer = cursor.execute(
                "SELECT 1 FROM ingestion_runs WHERE source=%s AND id>%s AND status='succeeded' LIMIT 1",
                (source, run_id),
            ).fetchone()
            if newer:
                raise ValueError("A newer run already published this source")
            cursor.execute("CREATE TEMP TABLE staged (LIKE observations INCLUDING DEFAULTS) ON COMMIT DROP")
            with cursor.copy(
                "COPY staged (district,market,commodity,variety,grade,observed_on,"
                "minimum,modal,maximum,source,run_id) FROM STDIN"
            ) as copy:
                for row in accepted:
                    copy.write_row((*row, source, run_id))
            cursor.execute(
                """INSERT INTO observations SELECT * FROM staged
                   ON CONFLICT (district, market, commodity, variety, grade, observed_on, source)
                   DO UPDATE SET minimum = EXCLUDED.minimum, modal = EXCLUDED.modal,
                       maximum = EXCLUDED.maximum, run_id = EXCLUDED.run_id
                   WHERE observations.run_id < EXCLUDED.run_id
                     AND (observations.minimum, observations.modal, observations.maximum)
                       IS DISTINCT FROM (EXCLUDED.minimum, EXCLUDED.modal, EXCLUDED.maximum)"""
            )
            counts["inserted_or_updated"] = cursor.rowcount
            if rejections:
                with cursor.copy("COPY ingestion_rejections FROM STDIN") as copy:
                    for reason, raw in rejections:
                        copy.write_row((run_id, reason, Jsonb(raw)))
            cursor.execute(
                "UPDATE ingestion_runs SET status='succeeded', finished_at=now(), counts=%s WHERE id=%s",
                (Jsonb(counts), run_id),
            )
    except Exception as error:
        with connect() as conn:
            conn.execute(
                "UPDATE ingestion_runs SET status='failed', finished_at=now(), counts=%s, error=%s WHERE id=%s",
                (Jsonb(counts), str(error)[:500], run_id),
            )
        raise
    return {"run_id": run_id, **counts}
