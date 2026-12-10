import os
from pathlib import Path

import psycopg
from psycopg.rows import dict_row


def connect():
    return psycopg.connect(
        os.environ.get(
            "DATABASE_URL", "postgresql://croptally:croptally@localhost:55432/croptally"
        ),
        connect_timeout=5,
        row_factory=dict_row,
        prepare_threshold=None,
    )


def migrate():
    directory = Path(__file__).resolve().parent.parent / "sql"
    with connect() as connection:
        connection.execute("SELECT pg_advisory_xact_lock(77461301)")
        connection.execute("CREATE TABLE IF NOT EXISTS schema_migrations (name text PRIMARY KEY)")
        connection.execute("ALTER TABLE schema_migrations ENABLE ROW LEVEL SECURITY")
        applied = {row["name"] for row in connection.execute("SELECT name FROM schema_migrations")}
        for migration in sorted(directory.glob("[0-9][0-9][0-9]_*.sql")):
            if migration.name not in applied:
                connection.execute(migration.read_text(encoding="utf-8"))
                connection.execute("INSERT INTO schema_migrations VALUES (%s)", (migration.name,))
