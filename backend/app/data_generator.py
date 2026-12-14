from __future__ import annotations

import json
import random
from datetime import datetime, timedelta, timezone
from typing import Any

from .models import ColumnDef, DatabaseId, ParsedSchema, TableDef

FIRST_NAMES = ["Aarav", "Priya", "Zain", "Ananya", "Rohan", "Fatima", "Kabir", "Meera", "Vikram", "Sara"]
LAST_NAMES = ["Sharma", "Patel", "Khan", "Verma", "Nair", "Mehta", "Raza", "Kapoor", "Iyer", "Malhotra"]
PRODUCT_NAMES = [
    "Mechanical Pro Keyboard",
    "4K UltraWide Monitor",
    "Noise-Canceling Studio Headset",
    "Ergonomic Mesh Chair",
    "USB-C Thunderbolt Dock",
    "NVMe 2TB SSD Drive",
    "Smart Sensor Hub",
    "Developer Laptop Stand",
]
TIERS = ["free", "starter", "pro", "enterprise"]
STATUSES = ["active", "completed", "processing", "pending", "verified"]
EVENT_TYPES = ["created", "updated", "payment_captured", "dispatched", "audited", "synced"]
CURRENCIES = ["USD", "INR", "EUR", "GBP"]
SPECIALTIES = ["Cardiology", "Neurology", "Orthopedics", "Internal Medicine", "Pediatrics"]


def _topological_table_order(parsed: ParsedSchema) -> list[TableDef]:
    """Orders parent tables before child tables so FKs reference valid parent PKs."""
    by_name = {t.name: t for t in parsed.tables}
    deps: dict[str, set[str]] = {t.name: set() for t in parsed.tables}
    for rel in parsed.relations:
        if rel.source_table in deps and rel.target_table in by_name and rel.source_table != rel.target_table:
            deps[rel.source_table].add(rel.target_table)

    ordered: list[TableDef] = []
    visited: set[str] = set()

    def visit(name: str, stack: set[str]):
        if name in visited or name in stack:
            return
        stack.add(name)
        for dep in deps.get(name, set()):
            visit(dep, stack)
        stack.remove(name)
        visited.add(name)
        ordered.append(by_name[name])

    for t in parsed.tables:
        visit(t.name, set())
    return ordered


def _generate_cell_value(
    col: ColumnDef,
    table_name: str,
    row_idx: int,
    rng: random.Random,
    pk_registry: dict[str, list[Any]],
) -> Any:
    cname = col.name.lower()
    ctype = col.canonical_type

    # Foreign key lookup from parent table's generated PKs
    if col.is_fk and col.references_table:
        parent_pks = pk_registry.get(col.references_table)
        if parent_pks:
            return parent_pks[row_idx % len(parent_pks)]

    if col.is_pk:
        if ctype in ("int", "bigint"):
            return 1000 + row_idx + 1
        table_hex = abs(hash(table_name)) % 0xFFFF
        return f"550e8400-e29b-41d4-{table_hex:04x}-{row_idx + 1:012d}"

    if "email" in cname:
        fn = FIRST_NAMES[row_idx % len(FIRST_NAMES)].lower()
        ln = LAST_NAMES[(row_idx * 3) % len(LAST_NAMES)].lower()
        return f"{fn}.{ln}{row_idx + 1}@example.com"

    if any(k in cname for k in ("full_name", "owner_name", "patient_name", "name")):
        return f"{FIRST_NAMES[row_idx % len(FIRST_NAMES)]} {LAST_NAMES[(row_idx * 3) % len(LAST_NAMES)]}"

    if "phone" in cname:
        return f"+91-98{10000000 + row_idx * 13579:08d}"

    if "sku" in cname:
        return f"SKU-{2026 + row_idx:04d}"

    if "slug" in cname:
        return f"workspace-{row_idx + 1}"

    if "license" in cname:
        return f"MED-LIC-{5000 + row_idx}"

    if "mrn" in cname:
        return f"MRN-{90001 + row_idx}"

    if "specialty" in cname:
        return SPECIALTIES[row_idx % len(SPECIALTIES)]

    if "currency" in cname:
        return CURRENCIES[row_idx % len(CURRENCIES)]

    if "tier" in cname or "plan" in cname:
        return TIERS[row_idx % len(TIERS)]

    if "status" in cname:
        return STATUSES[row_idx % len(STATUSES)]

    if "event_type" in cname:
        return EVENT_TYPES[row_idx % len(EVENT_TYPES)]

    if "title" in cname:
        return PRODUCT_NAMES[row_idx % len(PRODUCT_NAMES)]

    if "chunk" in cname or "notes" in cname:
        return f"Synthetic clinical/domain knowledge segment #{row_idx + 1} for {table_name}."

    if ctype == "uuid":
        return f"770e8400-e29b-41d4-a716-{row_idx + 1:012d}"
    if ctype in ("int", "bigint"):
        if "heart_rate" in cname:
            return rng.randint(64, 108)
        if "quantity" in cname:
            return rng.randint(1, 5)
        return rng.randint(10, 500)
    if ctype == "decimal":
        if "lat" in cname:
            return round(19.0 + rng.uniform(0.01, 9.5), 5)
        if "lng" in cname:
            return round(72.8 + rng.uniform(0.01, 8.5), 5)
        if "risk" in cname:
            return round(rng.uniform(0.05, 0.94), 2)
        return round(rng.uniform(25.0, 799.0), 2)
    if ctype == "boolean":
        return row_idx % 2 == 0
    if ctype == "timestamp":
        base = datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc) + timedelta(hours=row_idx * 4)
        return base.isoformat().replace("+00:00", "Z")
    if ctype == "json":
        return {"source": "api", "batch": row_idx + 1, "verified": True}
    if ctype == "vector":
        return [round(rng.uniform(-0.15, 0.15), 4) for _ in range(6)]
    if ctype == "array":
        return [f"tag_{row_idx + 1}", "ai-generated"]
    return f"{cname}_{row_idx + 1}"


def generate_synthetic_dataset(
    parsed: ParsedSchema,
    rows_per_table: int = 5,
    seed: int = 42,
) -> dict[str, list[dict[str, Any]]]:
    """
    Generates referentially consistent synthetic data for every table in `parsed`.
    Returns {table_name: [row_dict, ...]}.
    """
    rows_count = max(1, min(rows_per_table, 25))
    rng = random.Random(seed)
    ordered_tables = _topological_table_order(parsed)
    pk_registry: dict[str, list[Any]] = {}
    dataset: dict[str, list[dict[str, Any]]] = {}

    for table in ordered_tables:
        table_rows: list[dict[str, Any]] = []
        pk_col = next((c.name for c in table.columns if c.is_pk), table.columns[0].name)
        pk_vals: list[Any] = []

        for r_idx in range(rows_count):
            row: dict[str, Any] = {}
            for col in table.columns:
                val = _generate_cell_value(col, table.name, r_idx, rng, pk_registry)
                row[col.name] = val
            pk_vals.append(row.get(pk_col))
            table_rows.append(row)

        pk_registry[table.name] = pk_vals
        dataset[table.name] = table_rows

    # Preserve original table ordering in returned dict
    return {t.name: dataset[t.name] for t in parsed.tables if t.name in dataset}


def _sql_literal(val: Any, db_id: DatabaseId) -> str:
    if val is None:
        return "NULL"
    if isinstance(val, bool):
        if db_id in ("sqlite", "clickhouse"):
            return "1" if val else "0"
        return "TRUE" if val else "FALSE"
    if isinstance(val, (int, float)):
        return str(val)
    if isinstance(val, dict):
        s = json.dumps(val).replace("'", "''")
        return f"'{s}'"
    if isinstance(val, list):
        if all(isinstance(x, (int, float)) for x in val):
            if db_id == "clickhouse":
                return "[" + ", ".join(str(x) for x in val) + "]"
            return f"'{json.dumps(val)}'"
        s = json.dumps(val).replace("'", "''")
        return f"'{s}'"
    s = str(val).replace("'", "''")
    return f"'{s}'"


def format_seed_query_for_db(
    db_id: DatabaseId,
    parsed: ParsedSchema,
    dataset: dict[str, list[dict[str, Any]]],
) -> str:
    """Formats the generated synthetic rows into native bulk insert queries for `db_id`."""
    ordered = _topological_table_order(parsed)

    if db_id in ("postgresql", "mysql", "sqlite", "clickhouse", "pgvector"):
        blocks: list[str] = []
        for table in ordered:
            rows = dataset.get(table.name, [])
            if not rows:
                continue
            cols = [c.name for c in table.columns]
            vals_rows = []
            for r in rows:
                literals = ", ".join(_sql_literal(r.get(c), db_id) for c in cols)
                vals_rows.append(f"  ({literals})")
            blocks.append(
                f"INSERT INTO {table.name} ({', '.join(cols)})\nVALUES\n"
                + ",\n".join(vals_rows)
                + ";"
            )
        return "\n\n".join(blocks)

    if db_id == "mongodb":
        blocks = []
        for table in ordered:
            rows = dataset.get(table.name, [])
            if not rows:
                continue
            docs = json.dumps(rows, indent=2)
            blocks.append(f"db.{table.name}.insertMany({docs});")
        return "\n\n".join(blocks)

    if db_id == "redis":
        lines = ["# Auto-generated Redis Seed Pipeline (HSET + XADD)"]
        for table in ordered:
            rows = dataset.get(table.name, [])
            pk_col = next((c.name for c in table.columns if c.is_pk), table.columns[0].name)
            for r in rows[:3]:
                rid = r.get(pk_col, "1")
                kv = " ".join(
                    f'{k} "{json.dumps(v) if isinstance(v, (dict, list)) else v}"'
                    for k, v in list(r.items())[:5]
                )
                lines.append(f"HSET {table.name}:{rid} {kv}")
                lines.append(f"EXPIRE {table.name}:{rid} 3600")
        return "\n".join(lines)

    if db_id == "neo4j":
        blocks = []
        for table in ordered:
            rows = dataset.get(table.name, [])
            if not rows:
                continue
            label = table.name.rstrip("s").capitalize()
            pk_col = next((c.name for c in table.columns if c.is_pk), table.columns[0].name)
            rows_json = json.dumps(rows, indent=2)
            blocks.append(
                f"UNWIND {rows_json} AS row\n"
                f"MERGE (n:{label} {{{pk_col}: row.{pk_col}}})\n"
                f"SET n += row;"
            )
        return "\n\n".join(blocks)

    return ""
