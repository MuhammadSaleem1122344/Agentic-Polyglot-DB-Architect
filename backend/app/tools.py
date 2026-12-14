from __future__ import annotations

import json
from typing import Type

import sqlglot
from crewai.tools import BaseTool
from pydantic import BaseModel, Field

from .architecture import assign_tables_to_databases, design_dynamic_architecture
from .data_generator import format_seed_query_for_db, generate_synthetic_dataset
from .models import DatabaseId, ParsedSchema
from .parser import extract_uploaded_sql_inserts, parse_schema_input


class ParseSQLInput(BaseModel):
    schema_text: str = Field(..., description="Raw SQL DDL, Prisma, JSON, or DSL text")
    schema_format: str = Field(default="auto", description="Format hint: auto, sql, prisma, json, dsl")


class SQLSchemaParserTool(BaseTool):
    name: str = "sql_schema_parser_tool"
    description: str = (
        "Parses uploaded SQL files or schema definitions into entities, columns, PK/FK relations, "
        "and extracts any pre-existing INSERT seed rows."
    )
    args_schema: Type[BaseModel] = ParseSQLInput

    def _run(self, schema_text: str, schema_format: str = "auto") -> str:
        parsed = parse_schema_input(schema_text, schema_format)  # type: ignore[arg-type]
        inserts = extract_uploaded_sql_inserts(schema_text, parsed)
        return json.dumps(
            {
                "summary": parsed.summary,
                "format_detected": parsed.format_detected,
                "tables": [t.name for t in parsed.tables],
                "relations_count": len(parsed.relations),
                "uploaded_seed_tables": {k: len(v) for k, v in inserts.items()},
            }
        )


class GenerateSeedDataInput(BaseModel):
    schema_text: str = Field(..., description="Schema text")
    rows_per_table: int = Field(default=5, description="Number of synthetic rows per table")


class SyntheticDataGeneratorTool(BaseTool):
    name: str = "synthetic_data_generator_tool"
    description: str = (
        "Generates referentially valid synthetic rows (respecting PK/FK links, emails, dates, JSON, "
        "and vectors) for every table in an uploaded SQL schema."
    )
    args_schema: Type[BaseModel] = GenerateSeedDataInput

    def _run(self, schema_text: str, rows_per_table: int = 5) -> str:
        parsed = parse_schema_input(schema_text, "auto")
        dataset = generate_synthetic_dataset(parsed, rows_per_table=rows_per_table)
        return json.dumps(
            {
                "tables_seeded": list(dataset.keys()),
                "total_rows": sum(len(v) for v in dataset.values()),
                "sample_preview": {k: v[:2] for k, v in dataset.items()},
            }
        )


class ValidateDialectInput(BaseModel):
    sql_text: str = Field(..., description="SQL query or DDL to validate")
    dialect: str = Field(default="postgres", description="Target sqlglot dialect")


class SQLGlotDialectTranspilerTool(BaseTool):
    name: str = "sqlglot_dialect_transpiler_tool"
    description: str = (
        "Validates and transpiles SQL queries and DDL statements across PostgreSQL, MySQL, SQLite, "
        "and ClickHouse dialects using sqlglot AST parsing."
    )
    args_schema: Type[BaseModel] = ValidateDialectInput

    def _run(self, sql_text: str, dialect: str = "postgres") -> str:
        try:
            stmts = sqlglot.parse(sql_text, read=dialect)
            return json.dumps({"valid": True, "dialect": dialect, "statement_count": len(stmts)})
        except Exception as exc:
            return json.dumps({"valid": False, "dialect": dialect, "error": str(exc)[:180]})


class ArchitectureAdvisorInput(BaseModel):
    schema_text: str = Field(..., description="Schema text")
    selected_databases: list[str] = Field(..., description="List of database IDs")


class PolyglotArchitectureAdvisorTool(BaseTool):
    name: str = "polyglot_architecture_advisor_tool"
    description: str = (
        "Evaluates entity workloads and selected databases to design a polyglot persistence "
        "architecture with CDC, caching, and tradeoff recommendations."
    )
    args_schema: Type[BaseModel] = ArchitectureAdvisorInput

    def _run(self, schema_text: str, selected_databases: list[str]) -> str:
        parsed: ParsedSchema = parse_schema_input(schema_text, "auto")
        dbs: list[DatabaseId] = selected_databases  # type: ignore[assignment]
        assignments = assign_tables_to_databases(parsed, dbs)
        arch = design_dynamic_architecture(parsed, dbs, assignments)
        return json.dumps(
            {
                "pattern": arch.pattern_name,
                "tier": arch.complexity_tier,
                "assignments": assignments,
                "recommendations": arch.recommendations,
            }
        )


def build_all_tools() -> list[BaseTool]:
    return [
        SQLSchemaParserTool(),
        SyntheticDataGeneratorTool(),
        SQLGlotDialectTranspilerTool(),
        PolyglotArchitectureAdvisorTool(),
    ]
