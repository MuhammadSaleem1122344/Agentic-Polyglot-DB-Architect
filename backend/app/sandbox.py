from __future__ import annotations

import sqlite3
import time
from typing import Any

from .data_generator import format_seed_query_for_db, generate_synthetic_dataset
from .generators import generate_queries_for_databases
from .models import ParsedSchema
from .parser import parse_schema_input


def execute_sql_in_sandbox(
    schema_text: str,
    schema_format: str,
    query_sql: str,
    rows_per_table: int = 5,
) -> dict[str, Any]:
    """
    Creates an isolated in-memory SQLite sandbox, creates the user's schema tables,
    seeds them with FK-consistent synthetic data, executes `query_sql`, and returns
    real rows + columns + EXPLAIN QUERY PLAN + latency.
    """
    t0 = time.perf_counter()
    parsed: ParsedSchema = parse_schema_input(schema_text, schema_format)  # type: ignore[arg-type]
    sqlite_art = generate_queries_for_databases(
        parsed,
        ["sqlite"],
        {"sqlite": [t.name for t in parsed.tables]},
    )[0]
    dataset = generate_synthetic_dataset(parsed, rows_per_table=rows_per_table)
    seed_sql = format_seed_query_for_db("sqlite", parsed, dataset)

    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    try:
        conn.executescript(sqlite_art.ddl_script)
        if seed_sql.strip():
            conn.executescript(seed_sql)

        cleaned = query_sql.strip()
        if not cleaned:
            raise ValueError("Query SQL cannot be empty.")

        cur = conn.cursor()
        # Support multi-statement scripts by running preceding statements and fetching last
        statements = [s.strip() for s in cleaned.split(";") if s.strip()]
        last_stmt = statements[-1]
        for prev in statements[:-1]:
            cur.execute(prev)

        explain_plan: list[str] = []
        try:
            plan_rows = conn.execute(f"EXPLAIN QUERY PLAN {last_stmt}").fetchall()
            explain_plan = [str(r["detail"]) for r in plan_rows]
        except Exception:
            explain_plan = []

        cur.execute(last_stmt)
        if cur.description:
            columns = [d[0] for d in cur.description]
            fetched = cur.fetchmany(200)
            rows = [{col: row[col] for col in columns} for row in fetched]
            row_count = len(rows)
        else:
            conn.commit()
            columns = ["affected_rows"]
            rows = [{"affected_rows": cur.rowcount}]
            row_count = cur.rowcount

        elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
        return {
            "status": "success",
            "columns": columns,
            "rows": rows,
            "rows_returned": row_count,
            "duration_ms": elapsed_ms,
            "explain_plan": explain_plan,
            "tables_seeded": list(dataset.keys()),
        }
    finally:
        conn.close()
