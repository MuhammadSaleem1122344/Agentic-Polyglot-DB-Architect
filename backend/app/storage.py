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


def _init_db() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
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
    """Persists the schema, synthetic generated data, and full analysis output in SQLite."""
    _init_db()
    run_id = uuid.uuid4().hex[:12]
    created_at = datetime.now(timezone.utc).isoformat()
    parsed = response_dict.get("parsed_schema", {})
    arch = response_dict.get("architecture", {})
    gen_data = response_dict.get("generated_data", {})
    total_rows = sum(len(v) for v in gen_data.values()) if isinstance(gen_data, dict) else 0

    response_dict["saved_run_id"] = run_id
    response_dict["storage_path"] = str(DB_PATH)

    with sqlite3.connect(DB_PATH) as conn:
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
                len(parsed.get("tables", [])),
                total_rows,
                json.dumps(gen_data),
                json.dumps(response_dict),
            ),
        )
        conn.commit()
    return run_id


def list_saved_runs(limit: int = 25) -> list[dict[str, Any]]:
    _init_db()
    with sqlite3.connect(DB_PATH) as conn:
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
    with sqlite3.connect(DB_PATH) as conn:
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
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute("DELETE FROM saved_runs WHERE id = ?", (run_id,))
        conn.commit()
        return cur.rowcount > 0
