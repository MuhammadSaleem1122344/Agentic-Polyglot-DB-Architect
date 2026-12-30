from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
UPLOADS_DIR = DATA_DIR / "uploads"
DB_PATH = DATA_DIR / "architect_store.db"


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def _init_db() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    with _connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS saved_runs (
                id TEXT PRIMARY KEY,
                created_at TEXT NOT NULL,
                source_name TEXT NOT NULL,
                schema_format TEXT NOT NULL,
                schema_text TEXT NOT NULL,
                selected_databases TEXT NOT NULL,
                rows_per_table INTEGER NOT NULL,
                architecture_pattern TEXT NOT NULL,
                tables_count INTEGER NOT NULL,
                generated_rows_count INTEGER NOT NULL,
                generated_data_json TEXT NOT NULL,
                response_json TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_entities (
                id TEXT PRIMARY KEY,
                run_id TEXT NOT NULL REFERENCES saved_runs(id) ON DELETE CASCADE,
                table_name TEXT NOT NULL,
                columns_count INTEGER NOT NULL,
                pk_count INTEGER NOT NULL,
                fk_count INTEGER NOT NULL,
                workload_pattern TEXT NOT NULL,
                recommended_store TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS query_executions (
                id TEXT PRIMARY KEY,
                run_id TEXT REFERENCES saved_runs(id) ON DELETE SET NULL,
                executed_at TEXT NOT NULL,
                dialect TEXT NOT NULL,
                query_sql TEXT NOT NULL,
                status TEXT NOT NULL,
                rows_returned INTEGER NOT NULL,
                duration_ms REAL NOT NULL
            )
            """
        )
        conn.commit()


_init_db()


def save_uploaded_sql_file(filename: str, content: str) -> str:
    """Persists raw uploaded SQL/schema files under backend/data/uploads/."""
    _init_db()
    safe_name = Path(filename or "uploaded.sql").name
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    dest = UPLOADS_DIR / f"{stamp}_{safe_name}"
    dest.write_text(content, encoding="utf-8")
    return str(dest)


def save_analysis_run(
    source_name: str,
    schema_text: str,
    selected_databases: list[str],
    rows_per_table: int,
    response_dict: dict[str, Any],
) -> str:
    """Persists the run, its normalized schema_entities rows, and full analysis output in SQLite."""
    _init_db()
    run_id = uuid.uuid4().hex[:12]
    created_at = datetime.now(timezone.utc).isoformat()
    parsed = response_dict.get("parsed_schema", {})
    arch = response_dict.get("architecture", {})
    gen_data = response_dict.get("generated_data", {})
    tables = parsed.get("tables", [])
    total_rows = sum(len(v) for v in gen_data.values()) if isinstance(gen_data, dict) else 0

    response_dict["saved_run_id"] = run_id
    response_dict["storage_path"] = str(DB_PATH)

    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO saved_runs (
                id, created_at, source_name, schema_format, schema_text,
                selected_databases, rows_per_table, architecture_pattern,
                tables_count, generated_rows_count, generated_data_json, response_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run_id,
                created_at,
                source_name,
                parsed.get("format_detected", "sql"),
                schema_text,
                json.dumps(selected_databases),
                rows_per_table,
                arch.get("pattern_name", ""),
                len(tables),
                total_rows,
                json.dumps(gen_data),
                json.dumps(response_dict),
            ),
        )
        for tbl in tables:
            cols = tbl.get("columns", [])
            conn.execute(
                """
                INSERT INTO schema_entities (
                    id, run_id, table_name, columns_count, pk_count, fk_count,
                    workload_pattern, recommended_store
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    uuid.uuid4().hex[:12],
                    run_id,
                    tbl.get("name", "unknown"),
                    len(cols),
                    sum(1 for c in cols if c.get("is_pk")),
                    sum(1 for c in cols if c.get("is_fk")),
                    tbl.get("workload_pattern", "transactional"),
                    tbl.get("recommended_store", "postgresql"),
                ),
            )
        conn.commit()
    return run_id


def log_query_execution(
    run_id: str | None,
    dialect: str,
    query_sql: str,
    status: str,
    rows_returned: int,
    duration_ms: float,
) -> str:
    _init_db()
    exec_id = uuid.uuid4().hex[:12]
    executed_at = datetime.now(timezone.utc).isoformat()
    valid_run_id = None
    with _connect() as conn:
        if run_id:
            exists = conn.execute("SELECT 1 FROM saved_runs WHERE id = ?", (run_id,)).fetchone()
            if exists:
                valid_run_id = run_id
        conn.execute(
            """
            INSERT INTO query_executions (
                id, run_id, executed_at, dialect, query_sql, status, rows_returned, duration_ms
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (exec_id, valid_run_id, executed_at, dialect, query_sql, status, rows_returned, duration_ms),
        )
        conn.commit()
    return exec_id


def get_db_stats() -> dict[str, Any]:
    _init_db()
    with _connect() as conn:
        conn.row_factory = sqlite3.Row
        tbl_rows = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        ).fetchall()
        table_names = [r["name"] for r in tbl_rows]
        counts = {}
        for tname in table_names:
            counts[tname] = conn.execute(f"SELECT COUNT(*) AS cnt FROM {tname}").fetchone()["cnt"]
        recent_execs = conn.execute(
            "SELECT id, executed_at, dialect, query_sql, status, rows_returned, duration_ms FROM query_executions ORDER BY executed_at DESC LIMIT 10"
        ).fetchall()
    return {
        "db_path": str(DB_PATH),
        "backend_tables_count": len(table_names),
        "backend_tables": table_names,
        "row_counts": counts,
        "recent_executions": [dict(r) for r in recent_execs],
    }


def list_saved_runs(limit: int = 25) -> list[dict[str, Any]]:
    _init_db()
    with _connect() as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """
            SELECT id, created_at, source_name, schema_format, selected_databases,
                   rows_per_table, architecture_pattern, tables_count, generated_rows_count
            FROM saved_runs
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [
        {
            "id": r["id"],
            "created_at": r["created_at"],
            "source_name": r["source_name"],
            "schema_format": r["schema_format"],
            "selected_databases": json.loads(r["selected_databases"]),
            "rows_per_table": r["rows_per_table"],
            "architecture_pattern": r["architecture_pattern"],
            "tables_count": r["tables_count"],
            "generated_rows_count": r["generated_rows_count"],
        }
        for r in rows
    ]


def get_saved_run(run_id: str) -> dict[str, Any] | None:
    _init_db()
    with _connect() as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT id, created_at, source_name, schema_text, response_json FROM saved_runs WHERE id = ?",
            (run_id,),
        ).fetchone()
    if not row:
        return None
    return {
        "id": row["id"],
        "created_at": row["created_at"],
        "source_name": row["source_name"],
        "schema_text": row["schema_text"],
        "response": json.loads(row["response_json"]),
    }


def delete_saved_run(run_id: str) -> bool:
    _init_db()
    with _connect() as conn:
        cur = conn.execute("DELETE FROM saved_runs WHERE id = ?", (run_id,))
        conn.commit()
        return cur.rowcount > 0
