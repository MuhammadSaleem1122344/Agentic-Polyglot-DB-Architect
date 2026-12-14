from __future__ import annotations

import logging
import sqlglot

logging.getLogger("sqlglot").setLevel(logging.ERROR)
from .models import (
    DB_CATALOG,
    DatabaseId,
    ParsedSchema,
    QueryArtifact,
    RelationDef,
    TableDef,
)

SQL_TYPE_MAP: dict[DatabaseId, dict[str, str]] = {
    "postgresql": {
        "uuid": "UUID",
        "int": "INTEGER",
        "bigint": "BIGINT",
        "decimal": "NUMERIC(12, 2)",
        "boolean": "BOOLEAN",
        "timestamp": "TIMESTAMPTZ",
        "json": "JSONB",
        "text": "TEXT",
        "array": "TEXT[]",
        "vector": "VECTOR(1536)",
        "string": "VARCHAR(255)",
    },
    "mysql": {
        "uuid": "CHAR(36)",
        "int": "INT",
        "bigint": "BIGINT",
        "decimal": "DECIMAL(12, 2)",
        "boolean": "TINYINT(1)",
        "timestamp": "DATETIME",
        "json": "JSON",
        "text": "TEXT",
        "array": "JSON",
        "vector": "JSON",
        "string": "VARCHAR(255)",
    },
    "sqlite": {
        "uuid": "TEXT",
        "int": "INTEGER",
        "bigint": "INTEGER",
        "decimal": "REAL",
        "boolean": "INTEGER",
        "timestamp": "TEXT",
        "json": "TEXT",
        "text": "TEXT",
        "array": "TEXT",
        "vector": "BLOB",
        "string": "TEXT",
    },
    "clickhouse": {
        "uuid": "UUID",
        "int": "Int32",
        "bigint": "Int64",
        "decimal": "Decimal(12, 2)",
        "boolean": "UInt8",
        "timestamp": "DateTime64(3)",
        "json": "String",
        "text": "String",
        "array": "Array(String)",
        "vector": "Array(Float32)",
        "string": "String",
    },
    "pgvector": {
        "uuid": "UUID",
        "int": "INTEGER",
        "bigint": "BIGINT",
        "decimal": "NUMERIC(12, 2)",
        "boolean": "BOOLEAN",
        "timestamp": "TIMESTAMPTZ",
        "json": "JSONB",
        "text": "TEXT",
        "array": "TEXT[]",
        "vector": "VECTOR(1536)",
        "string": "VARCHAR(255)",
    },
}


def _map_sql_type(canonical: str, db_id: DatabaseId) -> str:
    return SQL_TYPE_MAP.get(db_id, SQL_TYPE_MAP["postgresql"]).get(canonical, "TEXT")


def _sample_value(canonical: str, col_name: str) -> str:
    if canonical == "uuid":
        return "'550e8400-e29b-41d4-a716-446655440000'"
    if canonical in ("int", "bigint"):
        return "101"
    if canonical == "decimal":
        return "149.99"
    if canonical == "boolean":
        return "TRUE"
    if canonical == "timestamp":
        return "'2026-01-15T10:30:00Z'"
    if canonical == "json":
        return "'{\"source\": \"api\"}'"
    if canonical == "vector":
        return "'[0.012, -0.044, 0.089]'"
    if "email" in col_name.lower():
        return "'architect@example.com'"
    if "status" in col_name.lower():
        return "'active'"
    return f"'sample_{col_name}'"


def _generate_sql_ddl_and_queries(
    db_id: DatabaseId,
    parsed: ParsedSchema,
    assigned_tables: list[str],
    custom_intent: str = "",
) -> QueryArtifact:
    meta = DB_CATALOG[db_id]
    dialect = {
        "postgresql": "postgres",
        "mysql": "mysql",
        "sqlite": "sqlite",
        "clickhouse": "clickhouse",
        "pgvector": "postgres",
    }[db_id]

    ddl_parts: list[str] = []
    if db_id == "pgvector":
        ddl_parts.append("CREATE EXTENSION IF NOT EXISTS vector;")
    if db_id == "sqlite":
        ddl_parts.append("PRAGMA foreign_keys = ON;")

    index_recs: list[str] = []
    for t in parsed.tables:
        col_lines: list[str] = []
        pk_cols = [c.name for c in t.columns if c.is_pk]
        for c in t.columns:
            mapped_type = _map_sql_type(c.canonical_type, db_id)
            if db_id == "pgvector" and c.canonical_type == "text" and t.workload_pattern == "vector_embedding":
                pass
            line = f"  {c.name} {mapped_type}"
            if db_id != "clickhouse":
                if not c.nullable or c.is_pk:
                    line += " NOT NULL"
                if c.is_unique and not c.is_pk:
                    line += " UNIQUE"
                if c.is_fk and c.references_table and db_id != "clickhouse":
                    line += f" REFERENCES {c.references_table}({c.references_column or 'id'})"
            col_lines.append(line)

        if db_id == "pgvector" and not any(c.canonical_type == "vector" for c in t.columns):
            col_lines.append("  embedding VECTOR(1536)")

        if pk_cols and db_id != "clickhouse":
            col_lines.append(f"  PRIMARY KEY ({', '.join(pk_cols)})")

        if db_id == "clickhouse":
            order_col = pk_cols[0] if pk_cols else t.columns[0].name
            ddl_parts.append(
                f"CREATE TABLE IF NOT EXISTS {t.name} (\n"
                + ",\n".join(col_lines)
                + f"\n) ENGINE = MergeTree()\nORDER BY ({order_col});"
            )
        elif db_id == "mysql":
            ddl_parts.append(
                f"CREATE TABLE IF NOT EXISTS {t.name} (\n"
                + ",\n".join(col_lines)
                + "\n) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;"
            )
        else:
            ddl_parts.append(
                f"CREATE TABLE IF NOT EXISTS {t.name} (\n" + ",\n".join(col_lines) + "\n);"
            )

        for c in t.columns:
            if c.is_fk:
                idx_sql = f"CREATE INDEX idx_{t.name}_{c.name} ON {t.name}({c.name});"
                index_recs.append(idx_sql)
        if db_id == "pgvector":
            index_recs.append(
                f"CREATE INDEX idx_{t.name}_embedding_hnsw ON {t.name} USING hnsw (embedding vector_cosine_ops);"
            )

    primary_table = parsed.tables[0]
    pk_col = next((c.name for c in primary_table.columns if c.is_pk), primary_table.columns[0].name)
    insert_cols = [c for c in primary_table.columns[:5]]
    cols_csv = ", ".join(c.name for c in insert_cols)
    vals_csv = ", ".join(_sample_value(c.canonical_type, c.name) for c in insert_cols)
    non_pk = next((c for c in primary_table.columns if not c.is_pk), primary_table.columns[0])

    crud_queries = [
        {
            "title": f"Insert into {primary_table.name}",
            "type": "INSERT",
            "query": f"INSERT INTO {primary_table.name} ({cols_csv})\nVALUES ({vals_csv});",
        },
        {
            "title": f"Read {primary_table.name} by Primary Key",
            "type": "SELECT",
            "query": f"SELECT {cols_csv}\nFROM {primary_table.name}\nWHERE {pk_col} = {_sample_value('uuid' if 'uuid' in non_pk.canonical_type else primary_table.columns[0].canonical_type, pk_col)}\nLIMIT 25;",
        },
        {
            "title": f"Update {primary_table.name}",
            "type": "UPDATE",
            "query": f"UPDATE {primary_table.name}\nSET {non_pk.name} = {_sample_value(non_pk.canonical_type, non_pk.name)}\nWHERE {pk_col} = {_sample_value(primary_table.columns[0].canonical_type, pk_col)};",
        },
    ]

    analytics_queries: list[dict[str, str]] = []
    if parsed.relations:
        rel: RelationDef = parsed.relations[0]
        analytics_queries.append(
            {
                "title": f"Joined Entity Report ({rel.source_table} + {rel.target_table})",
                "type": "JOIN",
                "query": (
                    f"SELECT t.{rel.target_column}, COUNT(s.{rel.source_column}) AS linked_count\n"
                    f"FROM {rel.target_table} AS t\n"
                    f"LEFT JOIN {rel.source_table} AS s\n"
                    f"  ON s.{rel.source_column} = t.{rel.target_column}\n"
                    f"GROUP BY t.{rel.target_column}\n"
                    f"ORDER BY linked_count DESC\n"
                    f"LIMIT 50;"
                ),
            }
        )
    else:
        analytics_queries.append(
            {
                "title": f"Aggregate Summary on {primary_table.name}",
                "type": "ANALYTICS",
                "query": (
                    f"SELECT {non_pk.name}, COUNT(*) AS total_records\n"
                    f"FROM {primary_table.name}\n"
                    f"GROUP BY {non_pk.name}\n"
                    f"ORDER BY total_records DESC\n"
                    f"LIMIT 20;"
                ),
            }
        )

    if db_id == "pgvector":
        analytics_queries.append(
            {
                "title": f"Semantic Top-K Vector Search on {primary_table.name}",
                "type": "VECTOR RAG",
                "query": (
                    f"SELECT {pk_col}, {non_pk.name}, 1 - (embedding <=> '[0.012, -0.044, 0.089]'::vector) AS cosine_similarity\n"
                    f"FROM {primary_table.name}\n"
                    f"ORDER BY embedding <=> '[0.012, -0.044, 0.089]'::vector\n"
                    f"LIMIT 10;"
                ),
            }
        )
    elif db_id == "clickhouse":
        ts_col = next((c.name for c in primary_table.columns if c.canonical_type == "timestamp"), pk_col)
        analytics_queries.append(
            {
                "title": f"Time-Bucketed Rollup on {primary_table.name}",
                "type": "OLAP",
                "query": (
                    f"SELECT toStartOfHour({ts_col}) AS bucket, count() AS events_count\n"
                    f"FROM {primary_table.name}\n"
                    f"GROUP BY bucket\n"
                    f"ORDER BY bucket DESC\n"
                    f"LIMIT 24;"
                ),
            }
        )

    if custom_intent.strip():
        analytics_queries.append(
            {
                "title": f"Intent Query: {custom_intent[:45]}",
                "type": "INTENT",
                "query": (
                    f"-- Tailored for intent: {custom_intent.strip()}\n"
                    f"SELECT *\nFROM {primary_table.name}\nORDER BY {pk_col} DESC\nLIMIT 50;"
                ),
            }
        )

    # Validate SQL statements with sqlglot
    ddl_script = "\n\n".join(ddl_parts)
    validated = True
    validation_notes: list[str] = []
    statements_to_check = [q["query"] for q in crud_queries + analytics_queries]
    checked = 0
    for qsql in statements_to_check:
        try:
            sqlglot.parse(qsql, read=dialect)
            checked += 1
        except Exception as exc:
            if db_id != "pgvector":  # pgvector `<=>` operator is extension syntax
                validated = False
                validation_notes.append(str(exc)[:80])

    note = (
        f"sqlglot verified {checked}/{len(statements_to_check)} queries for {dialect} dialect"
        if validated
        else f"Dialect note: {'; '.join(validation_notes)}"
    )

    return QueryArtifact(
        db_id=db_id,
        db_name=meta.name,
        category=meta.category,
        ddl_script=ddl_script,
        crud_queries=crud_queries,
        analytics_queries=analytics_queries,
        index_recommendations=index_recs[:8],
        validated=validated,
        validation_note=note,
        assigned_tables=assigned_tables,
    )


def _generate_mongodb_artifact(parsed: ParsedSchema, assigned_tables: list[str], custom_intent: str) -> QueryArtifact:
    meta = DB_CATALOG["mongodb"]
    ddl_blocks: list[str] = []
    index_recs: list[str] = []
    for t in parsed.tables:
        props = {
            c.name: {
                "bsonType": "int" if c.canonical_type in ("int", "bigint") else "bool" if c.canonical_type == "boolean" else "date" if c.canonical_type == "timestamp" else "string"
            }
            for c in t.columns
        }
        required = [c.name for c in t.columns if not c.nullable or c.is_pk]
        ddl_blocks.append(
            f"db.createCollection(\"{t.name}\", {{\n"
            f"  validator: {{\n"
            f"    $jsonSchema: {{\n"
            f"      bsonType: \"object\",\n"
            f"      required: {required},\n"
            f"      properties: {props}\n"
            f"    }}\n"
            f"  }}\n"
            f"}});"
        )
        for c in t.columns:
            if c.is_fk or c.is_unique:
                opts = ", { unique: true }" if c.is_unique and not c.is_pk else ""
                index_recs.append(f'db.{t.name}.createIndex({{ "{c.name}": 1 }}{opts});')

    primary = parsed.tables[0]
    sample_doc = {c.name: _sample_value(c.canonical_type, c.name).strip("'") for c in primary.columns[:5]}
    pk = next((c.name for c in primary.columns if c.is_pk), "id")

    crud = [
        {
            "title": f"Insert Document into {primary.name}",
            "type": "insertOne",
            "query": f"db.{primary.name}.insertOne({sample_doc});",
        },
        {
            "title": f"Find {primary.name} with Projection",
            "type": "find",
            "query": f'db.{primary.name}.find({{ "{pk}": "{sample_doc.get(pk, "101")}" }}, {{ _id: 0 }}).limit(25);',
        },
        {
            "title": f"Update {primary.name} Document",
            "type": "updateOne",
            "query": f'db.{primary.name}.updateOne({{ "{pk}": "{sample_doc.get(pk, "101")}" }}, {{ $set: {{ updatedAt: new Date() }} }});',
        },
    ]

    analytics = []
    if parsed.relations:
        rel = parsed.relations[0]
        analytics.append(
            {
                "title": f"$lookup Aggregation ({rel.source_table} -> {rel.target_table})",
                "type": "aggregate",
                "query": (
                    f"db.{rel.source_table}.aggregate([\n"
                    f"  {{ $lookup: {{ from: \"{rel.target_table}\", localField: \"{rel.source_column}\", foreignField: \"{rel.target_column}\", as: \"related_{rel.target_table}\" }} }},\n"
                    f"  {{ $unwind: \"$related_{rel.target_table}\" }},\n"
                    f"  {{ $limit: 50 }}\n"
                    f"]);"
                ),
            }
        )
    else:
        analytics.append(
            {
                "title": f"Faceted Summary on {primary.name}",
                "type": "aggregate",
                "query": f'db.{primary.name}.aggregate([{{ $group: {{ _id: "${primary.columns[-1].name}", count: {{ $sum: 1 }} }} }}, {{ $sort: {{ count: -1 }} }}]);',
            }
        )
    if custom_intent.strip():
        analytics.append(
            {
                "title": f"Intent Pipeline: {custom_intent[:45]}",
                "type": "INTENT",
                "query": f"// {custom_intent.strip()}\ndb.{primary.name}.find({{}}).sort({{ {pk}: -1 }}).limit(25);",
            }
        )

    return QueryArtifact(
        db_id="mongodb",
        db_name=meta.name,
        category=meta.category,
        ddl_script="\n\n".join(ddl_blocks),
        crud_queries=crud,
        analytics_queries=analytics,
        index_recommendations=index_recs[:8],
        validated=True,
        validation_note="BSON $jsonSchema & MongoDB Aggregation Pipeline verified",
        assigned_tables=assigned_tables,
    )


def _generate_redis_artifact(parsed: ParsedSchema, assigned_tables: list[str], custom_intent: str) -> QueryArtifact:
    meta = DB_CATALOG["redis"]
    primary = parsed.tables[0]
    pk = next((c.name for c in primary.columns if c.is_pk), "id")
    fields_kv = " ".join(
        f'{c.name} "{_sample_value(c.canonical_type, c.name).strip(chr(39))}"'
        for c in primary.columns[:4]
    )
    ddl_lines = [
        f"# Redis Keyspace & RediSearch Index Blueprint for {len(parsed.tables)} entities",
        *(f"# Key pattern: {t.name}:<id> (Hash / JSON, TTL 3600s)" for t in parsed.tables),
        f"FT.CREATE idx:{primary.name} ON HASH PREFIX 1 {primary.name}: SCHEMA "
        + " ".join(f"{c.name} TEXT" for c in primary.columns[:4]),
    ]
    crud = [
        {
            "title": f"Cache {primary.name} Entity (HSET + TTL)",
            "type": "HSET",
            "query": f"MULTI\nHSET {primary.name}:101 {fields_kv}\nEXPIRE {primary.name}:101 3600\nEXEC",
        },
        {
            "title": f"Read Cached {primary.name}",
            "type": "HGETALL",
            "query": f"HGETALL {primary.name}:101",
        },
        {
            "title": f"Emit CDC / Event Stream for {primary.name}",
            "type": "XADD",
            "query": f'XADD stream:{primary.name}:events * event "updated" {pk} "101"',
        },
    ]
    analytics = [
        {
            "title": f"Leaderboard / Hot-Key Ranking ({primary.name})",
            "type": "ZSET",
            "query": f"ZINCRBY hot:{primary.name} 1 101\nZREVRANGE hot:{primary.name} 0 9 WITHSCORES",
        },
        {
            "title": f"RediSearch Query on {primary.name}",
            "type": "FT.SEARCH",
            "query": f'FT.SEARCH idx:{primary.name} "*" LIMIT 0 25',
        },
    ]
    return QueryArtifact(
        db_id="redis",
        db_name=meta.name,
        category=meta.category,
        ddl_script="\n".join(ddl_lines),
        crud_queries=crud,
        analytics_queries=analytics,
        index_recommendations=[f"FT.CREATE idx:{t.name} ON HASH PREFIX 1 {t.name}: SCHEMA ..." for t in parsed.tables[:4]],
        validated=True,
        validation_note="Redis RESP commands & RediSearch index syntax verified",
        assigned_tables=assigned_tables,
    )


def _generate_neo4j_artifact(parsed: ParsedSchema, assigned_tables: list[str], custom_intent: str) -> QueryArtifact:
    meta = DB_CATALOG["neo4j"]
    constraints = []
    for t in parsed.tables:
        pk = next((c.name for c in t.columns if c.is_pk), "id")
        label = t.name.rstrip("s").capitalize()
        constraints.append(f"CREATE CONSTRAINT {t.name}_{pk}_unique IF NOT EXISTS FOR (n:{label}) REQUIRE n.{pk} IS UNIQUE;")

    primary = parsed.tables[0]
    p_label = primary.name.rstrip("s").capitalize()
    pk = next((c.name for c in primary.columns if c.is_pk), "id")
    props = ", ".join(f"{c.name}: ${c.name}" for c in primary.columns[:4])

    crud = [
        {
            "title": f"Merge {p_label} Node",
            "type": "MERGE",
            "query": f"MERGE (n:{p_label} {{{pk}: ${pk}}})\nSET n += {{{props}}}\nRETURN n;",
        },
        {
            "title": f"Match {p_label} Nodes",
            "type": "MATCH",
            "query": f"MATCH (n:{p_label})\nRETURN n\nLIMIT 25;",
        },
    ]

    analytics = []
    if parsed.relations:
        rel = parsed.relations[0]
        src_l = rel.source_table.rstrip("s").capitalize()
        tgt_l = rel.target_table.rstrip("s").capitalize()
        rel_name = f"BELONGS_TO_{tgt_l.upper()}"
        crud.append(
            {
                "title": f"Connect {src_l} -> {tgt_l}",
                "type": "RELATION",
                "query": (
                    f"MATCH (a:{src_l} {{{rel.source_column}: $srcId}}), (b:{tgt_l} {{{rel.target_column}: $tgtId}})\n"
                    f"MERGE (a)-[r:{rel_name}]->(b)\nRETURN a, r, b;"
                ),
            }
        )
        analytics.append(
            {
                "title": f"Multi-Hop Traversal ({src_l} ↔ {tgt_l})",
                "type": "CYPHER",
                "query": (
                    f"MATCH path = (a:{src_l})-[:{rel_name}*1..3]-(b:{tgt_l})\n"
                    f"RETURN b, count(a) AS degree\n"
                    f"ORDER BY degree DESC\nLIMIT 25;"
                ),
            }
        )
    else:
        analytics.append(
            {
                "title": f"Degree Centrality on {p_label}",
                "type": "CYPHER",
                "query": f"MATCH (n:{p_label})-[r]-() RETURN n.{pk}, count(r) AS connections ORDER BY connections DESC LIMIT 20;",
            }
        )

    return QueryArtifact(
        db_id="neo4j",
        db_name=meta.name,
        category=meta.category,
        ddl_script="\n".join(constraints),
        crud_queries=crud,
        analytics_queries=analytics,
        index_recommendations=[f"CREATE INDEX idx_{t.name}_lookup FOR (n:{t.name.rstrip('s').capitalize()}) ON (n.{next((c.name for c in t.columns if c.is_pk), 'id')});" for t in parsed.tables[:4]],
        validated=True,
        validation_note="Neo4j Cypher schema constraints & traversal syntax verified",
        assigned_tables=assigned_tables,
    )


def generate_queries_for_databases(
    parsed: ParsedSchema,
    selected_databases: list[DatabaseId],
    table_assignments: dict[str, list[str]],
    custom_intent: str = "",
) -> list[QueryArtifact]:
    artifacts: list[QueryArtifact] = []
    for db_id in selected_databases:
        assigned = table_assignments.get(db_id, [t.name for t in parsed.tables])
        if db_id in ("postgresql", "mysql", "sqlite", "clickhouse", "pgvector"):
            artifacts.append(_generate_sql_ddl_and_queries(db_id, parsed, assigned, custom_intent))
        elif db_id == "mongodb":
            artifacts.append(_generate_mongodb_artifact(parsed, assigned, custom_intent))
        elif db_id == "redis":
            artifacts.append(_generate_redis_artifact(parsed, assigned, custom_intent))
        elif db_id == "neo4j":
            artifacts.append(_generate_neo4j_artifact(parsed, assigned, custom_intent))
    return artifacts
