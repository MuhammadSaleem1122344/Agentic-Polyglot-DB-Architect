from __future__ import annotations

import io
import zipfile
from typing import Any

from .models import ArchitectureDesign, DB_CATALOG, DatabaseId, ImplementationFile, ParsedSchema, QueryArtifact

DOCKER_SERVICES: dict[DatabaseId, str] = {
    "postgresql": """  postgres:
    image: postgres:16-alpine
    restart: unless-stopped
    environment:
      POSTGRES_USER: architect
      POSTGRES_PASSWORD: architect_password
      POSTGRES_DB: polyglot_app
    ports:
      - "5432:5432"
    volumes:
      - pg_data:/var/lib/postgresql/data""",
    "mysql": """  mysql:
    image: mysql:8.4
    restart: unless-stopped
    environment:
      MYSQL_ROOT_PASSWORD: root_password
      MYSQL_DATABASE: polyglot_app
    ports:
      - "3306:3306"
    volumes:
      - mysql_data:/var/lib/mysql""",
    "sqlite": """  # SQLite runs embedded in-process at ./data/app.db (no container required)""",
    "mongodb": """  mongodb:
    image: mongo:7.0
    restart: unless-stopped
    ports:
      - "27017:27017"
    volumes:
      - mongo_data:/data/db""",
    "redis": """  redis:
    image: redis/redis-stack:latest
    restart: unless-stopped
    ports:
      - "6379:6379"
      - "8001:8001"
    volumes:
      - redis_data:/data""",
    "neo4j": """  neo4j:
    image: neo4j:5.23-community
    restart: unless-stopped
    environment:
      NEO4J_AUTH: neo4j/architect_password
    ports:
      - "7474:7474"
      - "7687:7687"
    volumes:
      - neo4j_data:/data""",
    "clickhouse": """  clickhouse:
    image: clickhouse/clickhouse-server:24.8-alpine
    restart: unless-stopped
    ports:
      - "8123:8123"
      - "9000:9000"
    volumes:
      - clickhouse_data:/var/lib/clickhouse""",
    "pgvector": """  pgvector:
    image: pgvector/pgvector:pg16
    restart: unless-stopped
    environment:
      POSTGRES_USER: architect
      POSTGRES_PASSWORD: architect_password
      POSTGRES_DB: vector_rag
    ports:
      - "5433:5432"
    volumes:
      - pgvector_data:/var/lib/postgresql/data""",
}

VOLUME_NAMES: dict[DatabaseId, str] = {
    "postgresql": "pg_data:",
    "mysql": "mysql_data:",
    "mongodb": "mongo_data:",
    "redis": "redis_data:",
    "neo4j": "neo4j_data:",
    "clickhouse": "clickhouse_data:",
    "pgvector": "pgvector_data:",
}


def _sqlalchemy_type(canonical: str) -> str:
    return {
        "uuid": "String(36)",
        "int": "Integer",
        "bigint": "BigInteger",
        "decimal": "Numeric(12, 2)",
        "boolean": "Boolean",
        "timestamp": "DateTime(timezone=True)",
        "json": "JSON",
        "text": "Text",
        "array": "JSON",
        "vector": "JSON",
        "string": "String(255)",
    }.get(canonical, "String(255)")


def _prisma_type(canonical: str) -> str:
    return {
        "uuid": "String",
        "int": "Int",
        "bigint": "BigInt",
        "decimal": "Decimal",
        "boolean": "Boolean",
        "timestamp": "DateTime",
        "json": "Json",
        "text": "String",
        "array": "String[]",
        "vector": "Unsupported(\"vector(1536)\")",
        "string": "String",
    }.get(canonical, "String")


def generate_implementation_bundle(
    parsed: ParsedSchema,
    selected_databases: list[DatabaseId],
    architecture: ArchitectureDesign,
    artifacts: list[QueryArtifact],
) -> list[ImplementationFile]:
    files: list[ImplementationFile] = []

    # 1. docker-compose.yml
    svc_blocks = [DOCKER_SERVICES[db] for db in selected_databases if db in DOCKER_SERVICES]
    vol_blocks = [f"  {VOLUME_NAMES[db]}" for db in selected_databases if db in VOLUME_NAMES]
    if "postgresql" in selected_databases and ("clickhouse" in selected_databases or "neo4j" in selected_databases):
        svc_blocks.append(
            """  cdc-relay:
    image: debezium/connect:2.7
    restart: unless-stopped
    ports:
      - "8083:8083"
    environment:
      GROUP_ID: 1
      CONFIG_STORAGE_TOPIC: cdc_configs
      OFFSET_STORAGE_TOPIC: cdc_offsets"""
        )

    compose_yaml = "services:\n" + "\n\n".join(svc_blocks)
    if vol_blocks:
        compose_yaml += "\n\nvolumes:\n" + "\n".join(vol_blocks)
    compose_yaml += "\n"

    files.append(
        ImplementationFile(
            filename="docker-compose.yml",
            language="yaml",
            description=f"Containerized infrastructure for {', '.join(DB_CATALOG[d].name for d in selected_databases)}",
            content=compose_yaml,
        )
    )

    # 2. FastAPI + SQLAlchemy ORM Models
    orm_lines = [
        "from __future__ import annotations",
        "",
        "from datetime import datetime",
        "from typing import Any",
        "from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, JSON, Numeric, String, Text",
        "from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column",
        "",
        "",
        "class Base(DeclarativeBase):",
        "    pass",
        "",
    ]
    for table in parsed.tables:
        cls_name = "".join(w.capitalize() for w in table.name.split("_"))
        orm_lines.append("")
        orm_lines.append(f"class {cls_name}(Base):")
        orm_lines.append(f'    __tablename__ = "{table.name}"')
        orm_lines.append("")
        for col in table.columns:
            sa_type = _sqlalchemy_type(col.canonical_type)
            args = [sa_type]
            if col.is_fk and col.references_table:
                args.append(f'ForeignKey("{col.references_table}.{col.references_column or "id"}")')
            kwargs = []
            if col.is_pk:
                kwargs.append("primary_key=True")
            if col.is_unique and not col.is_pk:
                kwargs.append("unique=True")
            if col.nullable and not col.is_pk:
                kwargs.append("nullable=True")
            else:
                kwargs.append("nullable=False")
            if col.is_indexed and not col.is_pk:
                kwargs.append("index=True")
            joined = ", ".join(args + kwargs)
            orm_lines.append(f"    {col.name}: Mapped[Any] = mapped_column({joined})")
        orm_lines.append("")

    files.append(
        ImplementationFile(
            filename="models_sqlalchemy.py",
            language="python",
            description="Production SQLAlchemy 2.0 declarative ORM models matching your schema",
            content="\n".join(orm_lines),
        )
    )

    # 3. Prisma schema
    prisma_lines = [
        'datasource db {',
        '  provider = "postgresql"',
        '  url      = env("DATABASE_URL")',
        '}',
        '',
        'generator client {',
        '  provider = "prisma-client-js"',
        '}',
        '',
    ]
    for table in parsed.tables:
        cls_name = "".join(w.capitalize() for w in table.name.split("_"))
        prisma_lines.append(f"model {cls_name} {{")
        for col in table.columns:
            ptype = _prisma_type(col.canonical_type)
            opt = "?" if col.nullable and not col.is_pk else ""
            attrs = []
            if col.is_pk:
                attrs.append("@id")
            if col.is_unique and not col.is_pk:
                attrs.append("@unique")
            attr_str = (" " + " ".join(attrs)) if attrs else ""
            prisma_lines.append(f"  {col.name} {ptype}{opt}{attr_str}")
        prisma_lines.append(f'  @@map("{table.name}")')
        prisma_lines.append("}")
        prisma_lines.append("")

    files.append(
        ImplementationFile(
            filename="schema.prisma",
            language="prisma",
            description="Type-safe Prisma schema generated from parsed entities & constraints",
            content="\n".join(prisma_lines),
        )
    )

    # 4. Data Pipeline & CDC Config
    pipeline_yaml = [
        f"# {architecture.pattern_name}",
        f"# Complexity Tier: {architecture.complexity_tier}",
        "pipeline:",
        "  name: polyglot-sync-pipeline",
        f"  entities_count: {len(parsed.tables)}",
        f"  relations_count: {len(parsed.relations)}",
        "  engines:",
    ]
    for art in artifacts:
        pipeline_yaml.append(f"    - id: {art.db_id}")
        pipeline_yaml.append(f"      role: {DB_CATALOG[art.db_id].role}")
        pipeline_yaml.append(f"      owned_tables: {art.assigned_tables}")
    pipeline_yaml.append("  stages:")
    pipeline_yaml.append("    - stage: ingest_oltp")
    pipeline_yaml.append("      description: Write transactional mutations with ACID guarantees")
    pipeline_yaml.append("    - stage: cache_invalidate")
    pipeline_yaml.append("      description: Refresh/invalidate Redis hot keys via write-aside hooks")
    pipeline_yaml.append("    - stage: cdc_fanout")
    pipeline_yaml.append("      description: Stream WAL/Outbox events to OLAP, Graph, and Vector stores")

    files.append(
        ImplementationFile(
            filename="pipeline_blueprint.yaml",
            language="yaml",
            description="Polyglot data pipeline topology & entity routing manifest",
            content="\n".join(pipeline_yaml) + "\n",
        )
    )

    return files


def build_export_zip_bytes(
    parsed: ParsedSchema,
    selected_databases: list[DatabaseId],
    architecture: ArchitectureDesign,
    artifacts: list[QueryArtifact],
    implementation_files: list[ImplementationFile],
) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in implementation_files:
            zf.writestr(f.filename, f.content)
        for art in artifacts:
            ext = "sql" if art.db_id in ("postgresql", "mysql", "sqlite", "clickhouse", "pgvector") else "txt"
            content = [
                f"-- {art.db_name} ({art.category})",
                f"-- {art.validation_note}",
                "",
                art.ddl_script,
                "",
                "-- Seed Data",
                art.seed_query,
                "",
                "-- CRUD & Analytics Queries",
                *(f"-- {q['title']} ({q['type']})\n{q['query']}\n" for q in art.crud_queries + art.analytics_queries),
            ]
            zf.writestr(f"databases/{art.db_id}.{ext}", "\n".join(content))

        summary_md = [
            f"# {architecture.pattern_name}",
            "",
            architecture.summary,
            "",
            f"- **Tables ({len(parsed.tables)})**: {', '.join(t.name for t in parsed.tables)}",
            f"- **Relationships**: {len(parsed.relations)}",
            f"- **Complexity Tier**: {architecture.complexity_tier}",
            "",
            "## Recommendations",
            *(f"- {r}" for r in architecture.recommendations),
        ]
        zf.writestr("ARCHITECTURE.md", "\n".join(summary_md))
    buf.seek(0)
    return buf.read()
