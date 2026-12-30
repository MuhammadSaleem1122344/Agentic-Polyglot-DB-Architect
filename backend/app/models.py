from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field

DatabaseId = Literal[
    "postgresql",
    "mysql",
    "sqlite",
    "mongodb",
    "redis",
    "neo4j",
    "clickhouse",
    "pgvector",
]

SchemaFormat = Literal["auto", "sql", "prisma", "json", "dsl"]

LLMProvider = Literal["auto", "gemini", "openai", "ollama", "heuristic"]


class DatabaseMeta(BaseModel):
    id: DatabaseId
    name: str
    category: Literal["OLTP Relational", "Document NoSQL", "In-Memory Cache", "Graph DB", "OLAP Columnar", "Vector Store"]
    role: str
    color: str
    icon: str
    strengths: list[str]
    best_for: str
    read_latency_score: int  # 1-100 (higher is faster/better)
    write_throughput_score: int
    scalability_score: int
    consistency_score: int
    analytics_score: int
    flexibility_score: int


DB_CATALOG: dict[DatabaseId, DatabaseMeta] = {
    "postgresql": DatabaseMeta(
        id="postgresql",
        name="PostgreSQL",
        category="OLTP Relational",
        role="Primary System of Record (ACID OLTP)",
        color="#3b82f6",
        icon="database",
        strengths=["ACID transactions", "Complex JOINs", "JSONB hybrid", "Rich indexing"],
        best_for="Core transactional entities, users, orders, financial ledgers",
        read_latency_score=78,
        write_throughput_score=74,
        scalability_score=75,
        consistency_score=98,
        analytics_score=72,
        flexibility_score=70,
    ),
    "mysql": DatabaseMeta(
        id="mysql",
        name="MySQL",
        category="OLTP Relational",
        role="High-Concurrency Web OLTP Store",
        color="#f97316",
        icon="database",
        strengths=["Fast primary-key lookups", "Mature replication", "InnoDB ACID"],
        best_for="Read-heavy web applications, CMS, e-commerce catalogs",
        read_latency_score=80,
        write_throughput_score=76,
        scalability_score=76,
        consistency_score=95,
        analytics_score=64,
        flexibility_score=58,
    ),
    "sqlite": DatabaseMeta(
        id="sqlite",
        name="SQLite",
        category="OLTP Relational",
        role="Zero-Latency Embedded / Edge DB",
        color="#06b6d4",
        icon="hard-drive",
        strengths=["Zero network hop", "Single-file portability", "WAL concurrency"],
        best_for="Local-first apps, edge replicas, prototypes, microservices",
        read_latency_score=92,
        write_throughput_score=55,
        scalability_score=40,
        consistency_score=92,
        analytics_score=52,
        flexibility_score=60,
    ),
    "mongodb": DatabaseMeta(
        id="mongodb",
        name="MongoDB",
        category="Document NoSQL",
        role="Schema-Flexible Document & Catalog Store",
        color="#22c55e",
        icon="braces",
        strengths=["Nested documents", "Horizontal sharding", "Polymorphic schemas"],
        best_for="Product catalogs, CMS, user profiles, activity feeds",
        read_latency_score=84,
        write_throughput_score=86,
        scalability_score=92,
        consistency_score=78,
        analytics_score=68,
        flexibility_score=96,
    ),
    "redis": DatabaseMeta(
        id="redis",
        name="Redis",
        category="In-Memory Cache",
        role="Sub-ms Cache, Sessions & Streams",
        color="#ef4444",
        icon="zap",
        strengths=["Sub-millisecond reads", "TTL & rate limiting", "Pub/Sub & Streams"],
        best_for="Hot query caching, sessions, leaderboards, real-time queues",
        read_latency_score=99,
        write_throughput_score=97,
        scalability_score=88,
        consistency_score=62,
        analytics_score=45,
        flexibility_score=82,
    ),
    "neo4j": DatabaseMeta(
        id="neo4j",
        name="Neo4j",
        category="Graph DB",
        role="Deep Relationship & Traversal Engine",
        color="#a855f7",
        icon="share-2",
        strengths=["Index-free adjacency", "Multi-hop traversals", "Cypher query language"],
        best_for="Social networks, fraud rings, recommendation graphs, knowledge graphs",
        read_latency_score=76,
        write_throughput_score=68,
        scalability_score=72,
        consistency_score=88,
        analytics_score=78,
        flexibility_score=88,
    ),
    "clickhouse": DatabaseMeta(
        id="clickhouse",
        name="ClickHouse",
        category="OLAP Columnar",
        role="Real-Time Columnar OLAP & Event Analytics",
        color="#eab308",
        icon="bar-chart-3",
        strengths=["Vectorized columnar scans", "100M+ rows/sec inserts", "High compression"],
        best_for="Dashboards, event telemetry, time-series aggregations, funnel metrics",
        read_latency_score=82,
        write_throughput_score=95,
        scalability_score=94,
        consistency_score=65,
        analytics_score=99,
        flexibility_score=62,
    ),
    "pgvector": DatabaseMeta(
        id="pgvector",
        name="pgvector",
        category="Vector Store",
        role="Semantic Embeddings & AI RAG Retrieval",
        color="#ec4899",
        icon="sparkles",
        strengths=["HNSW / IVFFlat ANN index", "Hybrid SQL + vector filter", "RAG ready"],
        best_for="Semantic search, AI agent memory, document chunks, recommendations",
        read_latency_score=81,
        write_throughput_score=72,
        scalability_score=78,
        consistency_score=94,
        analytics_score=74,
        flexibility_score=80,
    ),
}


class ColumnDef(BaseModel):
    name: str
    data_type: str
    canonical_type: str
    is_pk: bool = False
    is_fk: bool = False
    is_unique: bool = False
    is_indexed: bool = False
    nullable: bool = True
    references_table: str | None = None
    references_column: str | None = None
    default: str | None = None


class TableDef(BaseModel):
    name: str
    columns: list[ColumnDef]
    description: str = ""
    recommended_store: DatabaseId = "postgresql"
    workload_pattern: Literal["transactional", "document", "event_log", "graph_edge", "vector_embedding"] = "transactional"


class RelationDef(BaseModel):
    id: str
    source_table: str
    source_column: str
    target_table: str
    target_column: str
    cardinality: Literal["1:1", "1:N", "N:M"] = "1:N"


class ParsedSchema(BaseModel):
    format_detected: str
    tables: list[TableDef]
    relations: list[RelationDef]
    summary: str


class QueryArtifact(BaseModel):
    db_id: DatabaseId
    db_name: str
    category: str
    ddl_script: str
    seed_query: str = ""
    crud_queries: list[dict[str, str]]  # {"title": ..., "type": ..., "query": ...}
    analytics_queries: list[dict[str, str]]
    index_recommendations: list[str]
    validated: bool = True
    validation_note: str = "Validated"
    assigned_tables: list[str] = Field(default_factory=list)


class CrewAgentTrace(BaseModel):
    agent_role: str
    task_name: str
    tools_used: list[str]
    framework: str = "CrewAI"
    status: str = "completed"
    output_summary: str
    duration_ms: float = 0.0


class ImplementationFile(BaseModel):
    filename: str
    language: str
    description: str
    content: str


class SandboxExecuteRequest(BaseModel):
    schema_text: str = Field(..., min_length=5)
    schema_format: SchemaFormat = "auto"
    query_sql: str = Field(..., min_length=3)
    rows_per_table: int = Field(default=5, ge=1, le=25)
    run_id: str | None = None


class SandboxExecuteResponse(BaseModel):
    status: str
    columns: list[str]
    rows: list[dict[str, Any]]
    rows_returned: int
    duration_ms: float
    explain_plan: list[str] = Field(default_factory=list)
    tables_seeded: list[str] = Field(default_factory=list)


class GraphNode(BaseModel):
    id: str
    type: str
    position: dict[str, float]
    data: dict[str, Any]


class GraphEdge(BaseModel):
    id: str
    source: str
    target: str
    label: str = ""
    animated: bool = False
    type: str = "smoothstep"
    data: dict[str, Any] = Field(default_factory=dict)


class PipelineStepLog(BaseModel):
    node_id: str
    label: str
    status: Literal["pending", "running", "completed", "retried"]
    duration_ms: float
    summary: str
    details: dict[str, Any] = Field(default_factory=dict)


class ArchitectureDesign(BaseModel):
    pattern_name: str
    complexity_tier: Literal["Single-Node / Simple", "Cached OLTP", "Polyglot Hybrid", "Event-Driven Enterprise"]
    summary: str
    data_flow_narrative: list[str]
    tradeoffs: list[str]
    recommendations: list[str]
    nodes: list[GraphNode]
    edges: list[GraphEdge]


class AnalyticsMetrics(BaseModel):
    radar_metrics: list[dict[str, Any]]
    db_comparison_bars: list[dict[str, Any]]
    table_complexity_bars: list[dict[str, Any]]
    workload_distribution: list[dict[str, Any]]
    estimated_query_count: int
    total_tables: int
    total_columns: int
    total_relations: int


class LLMConfig(BaseModel):
    provider: LLMProvider = "auto"
    api_key: str | None = None
    model: str | None = None
    base_url: str | None = None


class AnalyzeRequest(BaseModel):
    schema_text: str = Field(..., min_length=5)
    schema_format: SchemaFormat = "auto"
    selected_databases: list[DatabaseId] = Field(default_factory=lambda: ["postgresql", "mongodb", "redis"])
    custom_query_intent: str = ""
    rows_per_table: int = Field(default=5, ge=1, le=25)
    source_name: str = "editor_schema"
    llm: LLMConfig = Field(default_factory=LLMConfig)


class AnalyzeResponse(BaseModel):
    parsed_schema: ParsedSchema
    er_graph: dict[str, Any]
    architecture: ArchitectureDesign
    pipeline_graph: dict[str, Any]
    pipeline_logs: list[PipelineStepLog]
    crew_trace: list[CrewAgentTrace] = Field(default_factory=list)
    queries_by_db: list[QueryArtifact]
    implementation_files: list[ImplementationFile] = Field(default_factory=list)
    generated_data: dict[str, list[dict[str, Any]]] = Field(default_factory=dict)
    uploaded_seed_rows: dict[str, list[dict[str, Any]]] = Field(default_factory=dict)
    analytics: AnalyticsMetrics
    engine_mode: str
    saved_run_id: str | None = None
    storage_path: str | None = None
