from __future__ import annotations

from .models import (
    AnalyticsMetrics,
    ArchitectureDesign,
    DB_CATALOG,
    DatabaseId,
    GraphEdge,
    GraphNode,
    ParsedSchema,
)


def assign_tables_to_databases(
    parsed: ParsedSchema,
    selected_databases: list[DatabaseId],
) -> dict[str, list[str]]:
    """Maps each selected database to the tables it owns or mirrors."""
    selected_set = set(selected_databases)
    assignments: dict[str, list[str]] = {db: [] for db in selected_databases}

    oltp_fallback = next(
        (db for db in ("postgresql", "mysql", "sqlite", "mongodb") if db in selected_set),
        selected_databases[0] if selected_databases else "postgresql",
    )

    for table in parsed.tables:
        if table.workload_pattern == "vector_embedding" and "pgvector" in selected_set:
            assignments["pgvector"].append(table.name)
        elif table.workload_pattern == "event_log" and "clickhouse" in selected_set:
            assignments["clickhouse"].append(table.name)
        elif table.workload_pattern == "graph_edge" and "neo4j" in selected_set:
            assignments["neo4j"].append(table.name)
        elif table.workload_pattern == "document" and "mongodb" in selected_set:
            assignments["mongodb"].append(table.name)
        else:
            assignments[oltp_fallback].append(table.name)

        # Redis caches hot OLTP/Document entities
        if "redis" in selected_set and table.workload_pattern in ("transactional", "document"):
            assignments["redis"].append(table.name)

        # ClickHouse also subscribes to transactional tables via CDC for BI analytics
        if "clickhouse" in selected_set and table.workload_pattern == "transactional":
            assignments["clickhouse"].append(table.name)

    # Ensure every selected DB shows at least primary entities if nothing matched specifically
    for db in selected_databases:
        if not assignments[db]:
            assignments[db] = [t.name for t in parsed.tables]
        else:
            # deduplicate preserving order
            assignments[db] = list(dict.fromkeys(assignments[db]))

    return assignments


def design_dynamic_architecture(
    parsed: ParsedSchema,
    selected_databases: list[DatabaseId],
    table_assignments: dict[str, list[str]],
) -> ArchitectureDesign:
    selected_set = set(selected_databases)
    has_oltp = any(db in selected_set for db in ("postgresql", "mysql", "sqlite"))
    has_cache = "redis" in selected_set
    has_doc = "mongodb" in selected_set
    has_olap = "clickhouse" in selected_set
    has_graph = "neo4j" in selected_set
    has_vec = "pgvector" in selected_set

    count = len(selected_databases)
    if count <= 1:
        tier = "Single-Node / Simple"
        pattern = f"Single-Engine {DB_CATALOG[selected_databases[0]].name} Architecture" if selected_databases else "Unassigned"
    elif count == 2 and has_oltp and has_cache:
        tier = "Cached OLTP"
        pattern = "Cache-Aside High-Throughput OLTP Architecture"
    elif count >= 4 or (has_olap and (has_doc or has_graph or has_vec)):
        tier = "Event-Driven Enterprise"
        pattern = "Event-Driven Polyglot CQRS + CDC Lakehouse Architecture"
    else:
        tier = "Polyglot Hybrid"
        pattern = "Multi-Model Polyglot Persistence Architecture"

    nodes: list[GraphNode] = [
        GraphNode(
            id="arch_client",
            type="archNode",
            position={"x": 40, "y": 170},
            data={
                "title": "Client Apps & AI Agents",
                "subtitle": "Web / Mobile / MCP / SDK",
                "kind": "gateway",
                "color": "#64748b",
                "badge": "Ingress",
                "tables": [],
            },
        ),
        GraphNode(
            id="arch_api",
            type="archNode",
            position={"x": 310, "y": 170},
            data={
                "title": "API & Query Router",
                "subtitle": "FastAPI / GraphQL / CQRS",
                "kind": "service",
                "color": "#6366f1",
                "badge": "Service Layer",
                "tables": [],
            },
        ),
    ]
    edges: list[GraphEdge] = [
        GraphEdge(
            id="e_client_api",
            source="arch_client",
            target="arch_api",
            label="HTTPS / gRPC",
            animated=True,
        )
    ]

    narrative: list[str] = [
        "All incoming reads & writes enter through the API & CQRS Query Router."
    ]
    tradeoffs: list[str] = []
    recommendations: list[str] = []

    # Layer 2: Cache or Sync Bus if multi-db
    db_x = 640
    if has_cache:
        nodes.append(
            GraphNode(
                id="arch_db_redis",
                type="archNode",
                position={"x": 310, "y": 20},
                data={
                    "title": "Redis",
                    "subtitle": DB_CATALOG["redis"].role,
                    "kind": "cache",
                    "color": DB_CATALOG["redis"].color,
                    "badge": "Sub-ms Cache",
                    "tables": table_assignments.get("redis", []),
                },
            )
        )
        edges.append(
            GraphEdge(
                id="e_api_redis",
                source="arch_api",
                target="arch_db_redis",
                label="Cache-Aside / TTL",
                animated=True,
            )
        )
        narrative.append("Redis sits inline with the API router for sub-millisecond hot-key reads, sessions, and rate limiting.")
        recommendations.append("Use write-invalidate or short TTL (60s-3600s) on Redis keys to prevent stale cache reads.")

    needs_cdc = has_olap or (has_oltp and (has_doc or has_graph or has_vec))
    router_source = "arch_api"
    if needs_cdc and has_oltp:
        nodes.append(
            GraphNode(
                id="arch_cdc",
                type="archNode",
                position={"x": 620, "y": 320},
                data={
                    "title": "CDC Event Bus",
                    "subtitle": "Debezium / Kafka Outbox",
                    "kind": "bus",
                    "color": "#14b8a6",
                    "badge": "Async Sync",
                    "tables": [],
                },
            )
        )
        narrative.append("An async CDC / Outbox Event Bus streams committed mutations from the primary OLTP store to downstream analytical, graph, and vector engines.")
        tradeoffs.append("Cross-store synchronization via CDC introduces eventual consistency (typically 50ms-2s lag).")

    # Place remaining selected databases in an organized vertical stack
    non_cache_dbs = [db for db in selected_databases if db != "redis"]
    y_start = 40
    y_step = 145
    primary_oltp_id = next((db for db in ("postgresql", "mysql", "sqlite") if db in selected_set), None)

    for idx, db_id in enumerate(non_cache_dbs):
        meta = DB_CATALOG[db_id]
        node_id = f"arch_db_{db_id}"
        x_pos = 640 if db_id in ("postgresql", "mysql", "sqlite", "mongodb") else 950
        y_pos = y_start + (idx % 4) * y_step
        if x_pos == 950:
            y_pos = 40 + ((idx - 1) % 3) * 165

        nodes.append(
            GraphNode(
                id=node_id,
                type="archNode",
                position={"x": float(x_pos), "y": float(y_pos)},
                data={
                    "title": meta.name,
                    "subtitle": meta.role,
                    "kind": "database",
                    "color": meta.color,
                    "badge": meta.category,
                    "tables": table_assignments.get(db_id, []),
                },
            )
        )

        if db_id in ("postgresql", "mysql", "sqlite"):
            edges.append(
                GraphEdge(
                    id=f"e_api_{db_id}",
                    source=router_source,
                    target=node_id,
                    label="ACID Read/Write",
                    animated=True,
                )
            )
            if needs_cdc and primary_oltp_id == db_id:
                edges.append(
                    GraphEdge(
                        id=f"e_{db_id}_cdc",
                        source=node_id,
                        target="arch_cdc",
                        label="WAL / Binlog CDC",
                        animated=True,
                    )
                )
        elif db_id == "mongodb":
            edges.append(
                GraphEdge(
                    id="e_api_mongodb",
                    source=router_source,
                    target=node_id,
                    label="Document CRUD",
                    animated=True,
                )
            )
            if needs_cdc and has_oltp:
                edges.append(
                    GraphEdge(
                        id="e_cdc_mongodb",
                        source="arch_cdc",
                        target=node_id,
                        label="Denormalized Projection",
                        animated=True,
                    )
                )
        elif db_id in ("clickhouse", "neo4j", "pgvector"):
            src = "arch_cdc" if (needs_cdc and has_oltp) else "arch_api"
            lbl = {
                "clickhouse": "Batch/Stream OLAP",
                "neo4j": "Graph Sync / Edges",
                "pgvector": "Embedding Upsert",
            }[db_id]
            edges.append(
                GraphEdge(
                    id=f"e_sync_{db_id}",
                    source=src,
                    target=node_id,
                    label=lbl,
                    animated=True,
                )
            )
            if src == "arch_cdc":
                edges.append(
                    GraphEdge(
                        id=f"e_query_{db_id}",
                        source="arch_api",
                        target=node_id,
                        label="Read Queries",
                        animated=False,
                    )
                )

    if not tradeoffs:
        tradeoffs.append("Single-engine deployments minimize operational overhead but can hit scaling bottlenecks under mixed OLTP/OLAP loads.")
    if has_oltp and has_olap:
        recommendations.append("Route heavy GROUP BY / time-series dashboards exclusively to ClickHouse to keep OLTP p99 latency flat.")
    if has_vec:
        recommendations.append("Create HNSW vector indexes on pgvector and combine metadata WHERE filters with cosine similarity.")
    if has_graph:
        recommendations.append("Keep transactional state in OLTP and replicate only entity IDs + relationship edges into Neo4j.")
    if not recommendations:
        recommendations.append("Add foreign-key indexes on high-cardinality join columns and monitor slow queries.")

    summary = (
        f"{pattern} across {len(selected_databases)} engine(s): "
        + ", ".join(DB_CATALOG[d].name for d in selected_databases)
        + f" supporting {len(parsed.tables)} entities and {len(parsed.relations)} relationships."
    )

    return ArchitectureDesign(
        pattern_name=pattern,
        complexity_tier=tier,
        summary=summary,
        data_flow_narrative=narrative,
        tradeoffs=tradeoffs,
        recommendations=recommendations,
        nodes=nodes,
        edges=edges,
    )


def compute_analytics_metrics(
    parsed: ParsedSchema,
    selected_databases: list[DatabaseId],
    query_count: int,
) -> AnalyticsMetrics:
    dimensions = [
        ("Read Speed", "read_latency_score"),
        ("Write Speed", "write_throughput_score"),
        ("Scalability", "scalability_score"),
        ("Consistency", "consistency_score"),
        ("Analytics", "analytics_score"),
        ("Flexibility", "flexibility_score"),
    ]
    radar_metrics: list[dict] = []
    for label, attr in dimensions:
        row: dict = {"metric": label}
        for db_id in selected_databases:
            meta = DB_CATALOG[db_id]
            row[meta.name] = getattr(meta, attr)
        radar_metrics.append(row)

    db_comparison_bars = [
        {
            "database": DB_CATALOG[db_id].name,
            "ReadLatency": DB_CATALOG[db_id].read_latency_score,
            "WriteThroughput": DB_CATALOG[db_id].write_throughput_score,
            "Analytics": DB_CATALOG[db_id].analytics_score,
            "Consistency": DB_CATALOG[db_id].consistency_score,
        }
        for db_id in selected_databases
    ]

    table_complexity_bars = [
        {
            "table": t.name,
            "columns": len(t.columns),
            "relations": sum(1 for r in parsed.relations if r.source_table == t.name or r.target_table == t.name),
            "indexes": sum(1 for c in t.columns if c.is_indexed),
        }
        for t in parsed.tables
    ]

    workload_counts: dict[str, int] = {}
    for t in parsed.tables:
        workload_counts[t.workload_pattern] = workload_counts.get(t.workload_pattern, 0) + 1
    workload_distribution = [{"workload": k, "count": v} for k, v in workload_counts.items()]

    return AnalyticsMetrics(
        radar_metrics=radar_metrics,
        db_comparison_bars=db_comparison_bars,
        table_complexity_bars=table_complexity_bars,
        workload_distribution=workload_distribution,
        estimated_query_count=query_count,
        total_tables=len(parsed.tables),
        total_columns=sum(len(t.columns) for t in parsed.tables),
        total_relations=len(parsed.relations),
    )
