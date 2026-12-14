from __future__ import annotations

import json
import logging
import re
import sqlglot
from sqlglot import exp

logging.getLogger("sqlglot").setLevel(logging.ERROR)

from .models import (
    ColumnDef,
    DatabaseId,
    GraphEdge,
    GraphNode,
    ParsedSchema,
    RelationDef,
    SchemaFormat,
    TableDef,
)


def _normalize_canonical_type(raw_type: str) -> str:
    t = raw_type.lower().strip()
    if any(k in t for k in ("vector", "embedding")):
        return "vector"
    if any(k in t for k in ("uuid",)):
        return "uuid"
    if any(k in t for k in ("bigint", "int64")):
        return "bigint"
    if any(k in t for k in ("int", "serial", "number")):
        return "int"
    if any(k in t for k in ("decimal", "numeric", "float", "double", "real", "money")):
        return "decimal"
    if any(k in t for k in ("bool",)):
        return "boolean"
    if any(k in t for k in ("timestamp", "datetime", "date", "time")):
        return "timestamp"
    if any(k in t for k in ("json", "object", "map", "dict")):
        return "json"
    if any(k in t for k in ("text", "clob")):
        return "text"
    if "[]" in t or "array" in t:
        return "array"
    return "string"


def _classify_table_workload(table: TableDef) -> tuple[str, DatabaseId]:
    name_l = table.name.lower()
    col_names = " ".join(c.name.lower() for c in table.columns)
    col_types = " ".join(c.canonical_type for c in table.columns)

    if "vector" in col_types or any(k in col_names for k in ("embedding", "vector", "chunk")):
        return "vector_embedding", "pgvector"
    if any(k in name_l for k in ("event", "log", "telemetry", "metric", "audit", "click", "analytics")):
        return "event_log", "clickhouse"
    if any(k in name_l for k in ("edge", "follow", "friend", "relation", "connection", "graph")) or (
        sum(1 for c in table.columns if c.is_fk) >= 2 and len(table.columns) <= 6
    ):
        return "graph_edge", "neo4j"
    if "json" in col_types or any(k in name_l for k in ("catalog", "product", "profile", "metadata", "document", "content")):
        return "document", "mongodb"
    return "transactional", "postgresql"


def detect_schema_format(schema_text: str, requested: SchemaFormat = "auto") -> str:
    if requested != "auto":
        return requested
    stripped = schema_text.strip()
    if stripped.startswith("{") or stripped.startswith("["):
        return "json"
    if re.search(r"\bmodel\s+\w+\s*\{", stripped):
        return "prisma"
    if re.search(r"\bCREATE\s+TABLE\b", stripped, re.IGNORECASE):
        return "sql"
    return "dsl"


def _parse_sql_schema(schema_text: str) -> list[TableDef]:
    tables: list[TableDef] = []
    try:
        statements = sqlglot.parse(schema_text, read="postgres")
    except Exception:
        statements = []

    for stmt in statements:
        if not isinstance(stmt, exp.Create):
            continue
        schema_node = stmt.this
        if not isinstance(schema_node, exp.Schema):
            continue
        table_expr = schema_node.this
        table_name = table_expr.name if hasattr(table_expr, "name") else str(table_expr)
        columns: list[ColumnDef] = []
        pk_cols: set[str] = set()
        fk_map: dict[str, tuple[str, str]] = {}

        # First pass: table-level constraints
        for expr in schema_node.expressions:
            if isinstance(expr, exp.PrimaryKey):
                for pk_col in expr.expressions:
                    pk_cols.add(pk_col.name)
            elif isinstance(expr, exp.ForeignKey):
                src_cols = [c.name for c in expr.expressions]
                ref = expr.args.get("reference")
                if ref and src_cols:
                    ref_table = ref.this.this.name if hasattr(ref.this, "this") else str(ref.this)
                    ref_cols = [c.name for c in ref.this.expressions] if hasattr(ref.this, "expressions") else ["id"]
                    fk_map[src_cols[0]] = (ref_table, ref_cols[0] if ref_cols else "id")

        # Second pass: column defs
        for expr in schema_node.expressions:
            if not isinstance(expr, exp.ColumnDef):
                continue
            col_name = expr.name
            kind = expr.args.get("kind")
            raw_type = kind.sql(dialect="postgres") if kind else "TEXT"
            constraints = expr.args.get("constraints") or []
            is_pk = col_name in pk_cols
            is_unique = False
            nullable = True
            ref_table = None
            ref_col = None

            if col_name in fk_map:
                ref_table, ref_col = fk_map[col_name]

            for c in constraints:
                ck = c.kind
                if isinstance(ck, exp.PrimaryKeyColumnConstraint):
                    is_pk = True
                    nullable = False
                elif isinstance(ck, exp.NotNullColumnConstraint):
                    nullable = False
                elif isinstance(ck, exp.UniqueColumnConstraint):
                    is_unique = True
                elif isinstance(ck, exp.Reference):
                    ref_schema = ck.this
                    if hasattr(ref_schema, "this"):
                        ref_table = ref_schema.this.name
                    if hasattr(ref_schema, "expressions") and ref_schema.expressions:
                        ref_col = ref_schema.expressions[0].name
                    else:
                        ref_col = "id"

            # Heuristic FK detection from sqlglot raw text if inline REFERENCES missed
            col_sql = expr.sql(dialect="postgres")
            ref_match = re.search(r"REFERENCES\s+([a-zA-Z_][\w]*)\s*\(\s*([a-zA-Z_][\w]*)\s*\)", col_sql, re.IGNORECASE)
            if ref_match and not ref_table:
                ref_table, ref_col = ref_match.group(1), ref_match.group(2)

            columns.append(
                ColumnDef(
                    name=col_name,
                    data_type=raw_type,
                    canonical_type=_normalize_canonical_type(raw_type),
                    is_pk=is_pk,
                    is_fk=bool(ref_table),
                    is_unique=is_unique or is_pk,
                    is_indexed=is_pk or bool(ref_table) or is_unique,
                    nullable=nullable,
                    references_table=ref_table,
                    references_column=ref_col,
                )
            )

        if columns:
            tables.append(TableDef(name=table_name, columns=columns))

    if tables:
        return tables

    # Regex fallback for dialects sqlglot couldn't fully AST-parse
    for match in re.finditer(r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?[`\"\[]?(\w+)[`\"\]]?\s*\((.*?)\)\s*;", schema_text, re.IGNORECASE | re.DOTALL):
        tname = match.group(1)
        body = match.group(2)
        cols: list[ColumnDef] = []
        for raw_line in body.split(","):
            line = raw_line.strip()
            if not line or re.match(r"^(PRIMARY|FOREIGN|CONSTRAINT|UNIQUE|INDEX|KEY)\b", line, re.IGNORECASE):
                continue
            parts = line.split()
            if len(parts) < 2:
                continue
            cname = parts[0].strip('`"[]')
            ctype = parts[1]
            is_pk = "PRIMARY KEY" in line.upper()
            ref_m = re.search(r"REFERENCES\s+(\w+)\s*\((\w+)\)", line, re.IGNORECASE)
            cols.append(
                ColumnDef(
                    name=cname,
                    data_type=ctype,
                    canonical_type=_normalize_canonical_type(ctype),
                    is_pk=is_pk,
                    is_fk=bool(ref_m),
                    is_unique=is_pk or ("UNIQUE" in line.upper()),
                    is_indexed=is_pk or bool(ref_m),
                    nullable=not is_pk and ("NOT NULL" not in line.upper()),
                    references_table=ref_m.group(1) if ref_m else None,
                    references_column=ref_m.group(2) if ref_m else None,
                )
            )
        if cols:
            tables.append(TableDef(name=tname, columns=cols))
    return tables


def _parse_prisma_schema(schema_text: str) -> list[TableDef]:
    tables: list[TableDef] = []
    model_blocks = re.finditer(r"model\s+(\w+)\s*\{(.*?)\}", schema_text, re.DOTALL)
    model_names = [m.group(1) for m in re.finditer(r"model\s+(\w+)\s*\{", schema_text)]
    model_set = set(model_names)

    for match in model_blocks:
        tname = match.group(1)
        body = match.group(2)
        cols: list[ColumnDef] = []
        for raw_line in body.splitlines():
            line = raw_line.strip()
            if not line or line.startswith("//") or line.startswith("@@"):
                continue
            parts = line.split()
            if len(parts) < 2:
                continue
            cname = parts[0]
            raw_type = parts[1].rstrip("?[]")
            # Skip reverse relation virtual arrays unless scalar
            if raw_type in model_set and "[]" in parts[1]:
                continue
            is_pk = "@id" in line
            is_unique = "@unique" in line or is_pk
            nullable = "?" in parts[1]
            rel_match = re.search(r"@relation\(.*?fields:\s*\[(\w+)\].*?references:\s*\[(\w+)\]", line)
            if rel_match and raw_type in model_set:
                # Attach FK info to the scalar column if already parsed, or skip object field
                fk_col = rel_match.group(1)
                ref_col = rel_match.group(2)
                for existing in cols:
                    if existing.name == fk_col:
                        existing.is_fk = True
                        existing.is_indexed = True
                        existing.references_table = raw_type
                        existing.references_column = ref_col
                continue
            if raw_type in model_set:
                continue

            cols.append(
                ColumnDef(
                    name=cname,
                    data_type=raw_type,
                    canonical_type=_normalize_canonical_type(raw_type),
                    is_pk=is_pk,
                    is_unique=is_unique,
                    is_indexed=is_pk or is_unique,
                    nullable=nullable,
                )
            )
        if cols:
            tables.append(TableDef(name=tname, columns=cols))
    return tables


def _parse_json_schema(schema_text: str) -> list[TableDef]:
    data = json.loads(schema_text)
    tables: list[TableDef] = []
    if isinstance(data, dict) and "tables" in data and isinstance(data["tables"], list):
        for t in data["tables"]:
            cols = []
            for c in t.get("columns", []):
                ctype = str(c.get("type", "string"))
                ref = c.get("references")
                ref_t, ref_c = (ref.split(".") if isinstance(ref, str) and "." in ref else (None, None))
                cols.append(
                    ColumnDef(
                        name=c["name"],
                        data_type=ctype,
                        canonical_type=_normalize_canonical_type(ctype),
                        is_pk=bool(c.get("pk", False)),
                        is_fk=bool(ref_t),
                        is_unique=bool(c.get("unique", False) or c.get("pk", False)),
                        is_indexed=bool(c.get("index", False) or c.get("pk", False) or ref_t),
                        nullable=not bool(c.get("required", False) or c.get("pk", False)),
                        references_table=ref_t,
                        references_column=ref_c,
                    )
                )
            tables.append(TableDef(name=t["name"], columns=cols, description=t.get("description", "")))
    elif isinstance(data, dict):
        for tname, fields in data.items():
            if not isinstance(fields, dict):
                continue
            cols = []
            for cname, spec in fields.items():
                spec_str = str(spec)
                is_pk = "pk" in spec_str.lower() or cname == "id"
                ref_m = re.search(r"->\s*(\w+)\.(\w+)", spec_str)
                ctype = spec_str.split()[0] if spec_str else "string"
                cols.append(
                    ColumnDef(
                        name=cname,
                        data_type=ctype,
                        canonical_type=_normalize_canonical_type(ctype),
                        is_pk=is_pk,
                        is_fk=bool(ref_m),
                        is_unique=is_pk or ("unique" in spec_str.lower()),
                        is_indexed=is_pk or bool(ref_m),
                        nullable=not is_pk,
                        references_table=ref_m.group(1) if ref_m else None,
                        references_column=ref_m.group(2) if ref_m else None,
                    )
                )
            tables.append(TableDef(name=tname, columns=cols))
    return tables


def _parse_dsl_schema(schema_text: str) -> list[TableDef]:
    """
    Parses flexible DBML / DSL / colon-separated schema definitions like:
    Table users {
      id uuid [pk]
      email string [unique]
    }
    OR:
    users: id uuid pk, email string unique, org_id uuid -> organizations.id
    """
    tables: list[TableDef] = []
    block_matches = list(re.finditer(r"(?:Table\s+)?(\w+)\s*\{(.*?)\}", schema_text, re.DOTALL | re.IGNORECASE))
    if block_matches:
        for m in block_matches:
            tname = m.group(1)
            cols: list[ColumnDef] = []
            for raw_line in m.group(2).splitlines():
                line = raw_line.strip().rstrip(",")
                if not line or line.startswith("//") or line.startswith("#"):
                    continue
                ref_m = re.search(r"(?:->|ref:\s*>)\s*(\w+)\.(\w+)", line, re.IGNORECASE)
                clean = re.sub(r"\[.*?\]", "", line)
                clean = re.sub(r"(?:->|ref:\s*>)\s*\w+\.\w+", "", clean, flags=re.IGNORECASE).strip()
                parts = clean.split()
                if not parts:
                    continue
                cname = parts[0]
                ctype = parts[1] if len(parts) > 1 else "string"
                upper_line = line.upper()
                is_pk = "PK" in upper_line or "PRIMARY" in upper_line or (cname == "id" and not cols)
                is_unique = is_pk or "UNIQUE" in upper_line
                cols.append(
                    ColumnDef(
                        name=cname,
                        data_type=ctype,
                        canonical_type=_normalize_canonical_type(ctype),
                        is_pk=is_pk,
                        is_fk=bool(ref_m),
                        is_unique=is_unique,
                        is_indexed=is_pk or bool(ref_m) or is_unique or "INDEX" in upper_line,
                        nullable=not is_pk and "NOT NULL" not in upper_line,
                        references_table=ref_m.group(1) if ref_m else None,
                        references_column=ref_m.group(2) if ref_m else None,
                    )
                )
            if cols:
                tables.append(TableDef(name=tname, columns=cols))
        return tables

    # Single-line DSL: `users: id uuid pk, email string unique`
    for line in schema_text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        tname, rest = line.split(":", 1)
        tname = tname.strip()
        cols = []
        for field in rest.split(","):
            f = field.strip()
            if not f:
                continue
            ref_m = re.search(r"->\s*(\w+)\.(\w+)", f)
            clean = re.sub(r"->\s*\w+\.\w+", "", f).strip()
            parts = clean.split()
            cname = parts[0]
            ctype = parts[1] if len(parts) > 1 else "string"
            upper_f = f.upper()
            is_pk = "PK" in upper_f or cname == "id"
            cols.append(
                ColumnDef(
                    name=cname,
                    data_type=ctype,
                    canonical_type=_normalize_canonical_type(ctype),
                    is_pk=is_pk,
                    is_fk=bool(ref_m),
                    is_unique=is_pk or "UNIQUE" in upper_f,
                    is_indexed=is_pk or bool(ref_m),
                    nullable=not is_pk,
                    references_table=ref_m.group(1) if ref_m else None,
                    references_column=ref_m.group(2) if ref_m else None,
                )
            )
        if cols:
            tables.append(TableDef(name=tname, columns=cols))
    return tables


def _infer_implicit_relations(tables: list[TableDef]) -> list[RelationDef]:
    table_map = {t.name.lower(): t for t in tables}
    relations: list[RelationDef] = []
    seen: set[tuple[str, str, str, str]] = set()

    for t in tables:
        for col in t.columns:
            target_table = col.references_table
            target_col = col.references_column or "id"

            # Infer `<singular>_id` -> `<plural>` or `<singular>` if not explicitly declared
            if not target_table and col.name.lower().endswith("_id") and not col.is_pk:
                stem = col.name.lower()[:-3]
                for candidate in (stem, f"{stem}s", f"{stem}es"):
                    if candidate in table_map and table_map[candidate].name != t.name:
                        target_table = table_map[candidate].name
                        col.is_fk = True
                        col.is_indexed = True
                        col.references_table = target_table
                        col.references_column = "id"
                        break

            if target_table:
                key = (t.name, col.name, target_table, target_col)
                if key not in seen:
                    seen.add(key)
                    cardinality = "1:1" if col.is_unique else "1:N"
                    relations.append(
                        RelationDef(
                            id=f"rel_{t.name}_{col.name}_{target_table}",
                            source_table=t.name,
                            source_column=col.name,
                            target_table=target_table,
                            target_column=target_col,
                            cardinality=cardinality,
                        )
                    )
    return relations


def parse_schema_input(schema_text: str, requested_format: SchemaFormat = "auto") -> ParsedSchema:
    fmt = detect_schema_format(schema_text, requested_format)
    tables: list[TableDef] = []
    if fmt == "sql":
        tables = _parse_sql_schema(schema_text)
    elif fmt == "prisma":
        tables = _parse_prisma_schema(schema_text)
    elif fmt == "json":
        try:
            tables = _parse_json_schema(schema_text)
        except Exception:
            tables = []
    if not tables:
        tables = _parse_dsl_schema(schema_text)
        if not tables and fmt != "sql":
            tables = _parse_sql_schema(schema_text)

    if not tables:
        raise ValueError(
            "Could not parse any tables/entities from the schema. Try SQL CREATE TABLE, Prisma model, JSON, or DSL format."
        )

    relations = _infer_implicit_relations(tables)
    for t in tables:
        workload, store = _classify_table_workload(t)
        t.workload_pattern = workload  # type: ignore[assignment]
        t.recommended_store = store

    summary = (
        f"Parsed {len(tables)} entities, {sum(len(t.columns) for t in tables)} attributes, "
        f"and {len(relations)} relationships from {fmt.upper()} schema."
    )
    return ParsedSchema(
        format_detected=fmt,
        tables=tables,
        relations=relations,
        summary=summary,
    )


def build_er_graph(parsed: ParsedSchema) -> dict:
    nodes: list[dict] = []
    edges: list[dict] = []
    cols_per_row = 3
    x_gap = 340
    y_gap = 320

    for idx, table in enumerate(parsed.tables):
        row = idx // cols_per_row
        col = idx % cols_per_row
        nodes.append(
            GraphNode(
                id=f"er_{table.name}",
                type="erTableNode",
                position={"x": float(col * x_gap + 40), "y": float(row * y_gap + 40)},
                data={
                    "tableName": table.name,
                    "workloadPattern": table.workload_pattern,
                    "recommendedStore": table.recommended_store,
                    "columns": [c.model_dump() for c in table.columns],
                },
            ).model_dump()
        )

    for rel in parsed.relations:
        edges.append(
            GraphEdge(
                id=rel.id,
                source=f"er_{rel.source_table}",
                target=f"er_{rel.target_table}",
                label=f"{rel.cardinality} ({rel.source_column} → {rel.target_column})",
                animated=False,
                type="smoothstep",
                data=rel.model_dump(),
            ).model_dump()
        )

    return {"nodes": nodes, "edges": edges}


def extract_uploaded_sql_inserts(schema_text: str, parsed: ParsedSchema) -> dict[str, list[dict]]:
    """Extracts any INSERT INTO ... VALUES (...) seed rows from an uploaded SQL dump."""
    extracted: dict[str, list[dict]] = {}
    table_cols = {t.name.lower(): [c.name for c in t.columns] for t in parsed.tables}
    canonical_name = {t.name.lower(): t.name for t in parsed.tables}

    try:
        stmts = sqlglot.parse(schema_text, read="postgres")
    except Exception:
        stmts = []

    for stmt in stmts:
        if not isinstance(stmt, exp.Insert):
            continue
        target = stmt.this
        if isinstance(target, exp.Schema):
            tname_raw = target.this.name if hasattr(target.this, "name") else str(target.this)
            cols = [c.name for c in target.expressions]
        else:
            tname_raw = target.name if hasattr(target, "name") else str(target)
            cols = table_cols.get(tname_raw.lower(), [])

        tname = canonical_name.get(tname_raw.lower(), tname_raw)
        expr = stmt.expression
        if isinstance(expr, exp.Values):
            rows_list = extracted.setdefault(tname, [])
            for tup in expr.expressions:
                if not isinstance(tup, exp.Tuple):
                    continue
                vals = []
                for v in tup.expressions:
                    if isinstance(v, exp.Literal):
                        vals.append(v.this if v.is_string else (int(v.this) if v.this.isdigit() else float(v.this) if v.this.replace('.', '', 1).isdigit() else v.this))
                    elif isinstance(v, exp.Boolean):
                        vals.append(bool(v.this))
                    else:
                        vals.append(v.sql())
                if cols and len(cols) == len(vals):
                    rows_list.append(dict(zip(cols, vals)))
                else:
                    rows_list.append({f"col_{i+1}": val for i, val in enumerate(vals)})
    return extracted

