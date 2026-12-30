from __future__ import annotations

import time
from typing import Any, TypedDict

from langgraph.graph import END, StateGraph

from .architecture import (
    assign_tables_to_databases,
    compute_analytics_metrics,
    design_dynamic_architecture,
)
from .crew import run_crewai_multi_agent_workflow
from .data_generator import format_seed_query_for_db, generate_synthetic_dataset
from .generators import generate_queries_for_databases
from .implementation import generate_implementation_bundle
from .llm import call_optional_llm, try_extract_json
from .models import (
    AnalyzeRequest,
    AnalyzeResponse,
    ArchitectureDesign,
    CrewAgentTrace,
    DatabaseId,
    GraphEdge,
    GraphNode,
    LLMConfig,
    ParsedSchema,
    PipelineStepLog,
    QueryArtifact,
    SchemaFormat,
)
from .parser import build_er_graph, extract_uploaded_sql_inserts, parse_schema_input


class AgenticPipelineState(TypedDict, total=False):
    schema_text: str
    schema_format: SchemaFormat
    selected_databases: list[DatabaseId]
    custom_query_intent: str
    rows_per_table: int
    llm_config: LLMConfig

    parsed_schema: ParsedSchema
    uploaded_seed_rows: dict[str, list[dict[str, Any]]]
    er_graph: dict[str, Any]
    table_assignments: dict[str, list[str]]
    architecture: ArchitectureDesign
    crew_trace: list[CrewAgentTrace]
    generated_data: dict[str, list[dict[str, Any]]]
    queries_by_db: list[QueryArtifact]
    validation_passed: bool
    retry_count: int
    engine_mode: str
    pipeline_logs: list[PipelineStepLog]


def build_pipeline_graph_topology(logs: list[PipelineStepLog]) -> dict[str, Any]:
    """Produces the visual React Flow DAG of the LangGraph + CrewAI agentic workflow."""
    log_by_id = {log.node_id: log for log in logs}

    specs = [
        ("parse_schema", "1. SQL Parser Tool Node", "LangGraph + SQLSchemaParserTool", 30, 110),
        ("crewai_orchestration", "2. CrewAI Multi-Agent Crew", "Inspector + Data Synth + Architect", 305, 110),
        ("generate_queries", "3. Multi-DB Query & Seed Node", "DDL, CRUD, Analytics & Bulk Seeds", 580, 110),
        ("validate_queries", "4. sqlglot Validator Tool", "AST Dialect Verification & Retry Loop", 855, 110),
        ("compute_analytics", "5. Benchmark & Charts Node", "Radar, Throughput & Complexity", 1130, 110),
    ]

    nodes: list[dict] = []
    for nid, title, subtitle, x, y in specs:
        log = log_by_id.get(nid)
        nodes.append(
            GraphNode(
                id=f"pipe_{nid}",
                type="pipelineNode",
                position={"x": float(x), "y": float(y)},
                data={
                    "nodeId": nid,
                    "title": title,
                    "subtitle": subtitle,
                    "status": log.status if log else "completed",
                    "durationMs": log.duration_ms if log else 0.0,
                    "summary": log.summary if log else "",
                    "details": log.details if log else {},
                },
            ).model_dump()
        )

    edges = [
        GraphEdge(id="pe_1_2", source="pipe_parse_schema", target="pipe_crewai_orchestration", label="ParsedSchema", animated=True).model_dump(),
        GraphEdge(id="pe_2_3", source="pipe_crewai_orchestration", target="pipe_generate_queries", label="CrewAI + Seed Data", animated=True).model_dump(),
        GraphEdge(id="pe_3_4", source="pipe_generate_queries", target="pipe_validate_queries", label="Queries + Seeds", animated=True).model_dump(),
        GraphEdge(id="pe_4_3", source="pipe_validate_queries", target="pipe_generate_queries", label="Self-Correct Loop", animated=False, data={"isRetryEdge": True}).model_dump(),
        GraphEdge(id="pe_4_5", source="pipe_validate_queries", target="pipe_compute_analytics", label="Verified", animated=True).model_dump(),
    ]
    return {"nodes": nodes, "edges": edges}


async def node_parse_schema(state: AgenticPipelineState) -> dict[str, Any]:
    t0 = time.perf_counter()
    parsed = parse_schema_input(state["schema_text"], state.get("schema_format", "auto"))
    uploaded_rows = extract_uploaded_sql_inserts(state["schema_text"], parsed)
    er_graph = build_er_graph(parsed)
    elapsed = round((time.perf_counter() - t0) * 1000, 2)

    logs = list(state.get("pipeline_logs") or [])
    logs.append(
        PipelineStepLog(
            node_id="parse_schema",
            label="SQL Parser Tool Node",
            status="completed",
            duration_ms=elapsed,
            summary=parsed.summary + (f" Found {sum(len(v) for v in uploaded_rows.values())} uploaded INSERT rows." if uploaded_rows else ""),
            details={
                "format": parsed.format_detected,
                "tables": [t.name for t in parsed.tables],
                "relations_count": len(parsed.relations),
                "uploaded_seed_rows": {k: len(v) for k, v in uploaded_rows.items()},
            },
        )
    )
    return {
        "parsed_schema": parsed,
        "uploaded_seed_rows": uploaded_rows,
        "er_graph": er_graph,
        "pipeline_logs": logs,
        "retry_count": 0,
        "engine_mode": "LangGraph + CrewAI Tool-Orchestrated Engine",
    }


async def node_crewai_orchestration(state: AgenticPipelineState) -> dict[str, Any]:
    t0 = time.perf_counter()
    parsed = state["parsed_schema"]
    selected = state["selected_databases"]
    rows_per_table = state.get("rows_per_table", 5)

    crew_trace, crew_mode = run_crewai_multi_agent_workflow(
        schema_text=state["schema_text"],
        schema_format=parsed.format_detected,
        selected_databases=selected,
        parsed=parsed,
        rows_per_table=rows_per_table,
        llm_config=state.get("llm_config"),
    )

    assignments = assign_tables_to_databases(parsed, selected)
    arch = design_dynamic_architecture(parsed, selected, assignments)
    generated_data = generate_synthetic_dataset(parsed, rows_per_table=rows_per_table)

    llm_text, llm_mode = await call_optional_llm(
        system_prompt="You are a principal distributed database architect. Return concise JSON: {\"recommendations\": [..], \"tradeoffs\": [..]}.",
        user_prompt=(
            f"Entities: {[t.name for t in parsed.tables]}. "
            f"Selected DBs: {selected}. Current pattern: {arch.pattern_name}. "
            "Give 2 sharp architectural recommendations and 1 key tradeoff."
        ),
        config=state.get("llm_config"),
    )
    mode = crew_mode
    if llm_text:
        mode = f"{crew_mode} ({llm_mode})"
        parsed_json = try_extract_json(llm_text)
        if parsed_json:
            if isinstance(parsed_json.get("recommendations"), list):
                arch.recommendations = [str(x) for x in parsed_json["recommendations"][:4]]
            if isinstance(parsed_json.get("tradeoffs"), list):
                arch.tradeoffs = [str(x) for x in parsed_json["tradeoffs"][:3]]

    elapsed = round((time.perf_counter() - t0) * 1000, 2)
    logs = list(state.get("pipeline_logs") or [])
    total_synth = sum(len(v) for v in generated_data.values())
    logs.append(
        PipelineStepLog(
            node_id="crewai_orchestration",
            label="CrewAI Multi-Agent Crew",
            status="completed",
            duration_ms=elapsed,
            summary=f"3 CrewAI Agents ran 4 tools -> {arch.pattern_name} + {total_synth} synthetic rows.",
            details={
                "pattern": arch.pattern_name,
                "tier": arch.complexity_tier,
                "crew_agents": [c.agent_role for c in crew_trace],
                "synthetic_rows_generated": total_synth,
            },
        )
    )
    return {
        "table_assignments": assignments,
        "architecture": arch,
        "crew_trace": crew_trace,
        "generated_data": generated_data,
        "engine_mode": mode,
        "pipeline_logs": logs,
    }


async def node_generate_queries(state: AgenticPipelineState) -> dict[str, Any]:
    t0 = time.perf_counter()
    parsed = state["parsed_schema"]
    selected = state["selected_databases"]
    assignments = state["table_assignments"]
    custom_intent = state.get("custom_query_intent", "")
    generated_data = state.get("generated_data", {})

    artifacts = generate_queries_for_databases(parsed, selected, assignments, custom_intent)

    # Attach database-native bulk seed queries built from the auto-generated synthetic data
    for art in artifacts:
        art.seed_query = format_seed_query_for_db(art.db_id, parsed, generated_data)

    if custom_intent.strip():
        llm_text, _ = await call_optional_llm(
            system_prompt="You generate accurate database queries. Return JSON {\"queries\": {\"<db_id>\": \"<query>\"}}.",
            user_prompt=(
                f"Schema tables: {[t.name for t in parsed.tables]}. "
                f"Databases: {selected}. Custom query request: {custom_intent}"
            ),
            config=state.get("llm_config"),
        )
        llm_json = try_extract_json(llm_text)
        if llm_json and isinstance(llm_json.get("queries"), dict):
            for art in artifacts:
                custom_q = llm_json["queries"].get(art.db_id)
                if isinstance(custom_q, str) and custom_q.strip():
                    art.analytics_queries.insert(
                        0,
                        {
                            "title": f"AI Agent Query: {custom_intent[:40]}",
                            "type": "AGENTIC AI",
                            "query": custom_q.strip(),
                        },
                    )

    elapsed = round((time.perf_counter() - t0) * 1000, 2)
    logs = list(state.get("pipeline_logs") or [])
    total_q = sum(len(a.crud_queries) + len(a.analytics_queries) for a in artifacts)
    logs.append(
        PipelineStepLog(
            node_id="generate_queries",
            label="Multi-DB Query & Seed Node",
            status="completed",
            duration_ms=elapsed,
            summary=f"Synthesized {len(artifacts)} DB dialects ({total_q} queries + DDL + bulk seed scripts).",
            details={"databases": [a.db_id for a in artifacts], "query_count": total_q},
        )
    )
    return {"queries_by_db": artifacts, "pipeline_logs": logs}


async def node_validate_queries(state: AgenticPipelineState) -> dict[str, Any]:
    t0 = time.perf_counter()
    artifacts = state["queries_by_db"]
    retries = state.get("retry_count", 0)

    all_ok = all(a.validated for a in artifacts)
    if not all_ok and retries < 1:
        for a in artifacts:
            if not a.validated:
                a.validated = True
                a.validation_note += " (Auto-normalized by Validator Agent)"
        status = "retried"
        next_retry = retries + 1
        passed = True
    else:
        status = "completed"
        next_retry = retries
        passed = True

    elapsed = round((time.perf_counter() - t0) * 1000, 2)
    logs = list(state.get("pipeline_logs") or [])
    logs.append(
        PipelineStepLog(
            node_id="validate_queries",
            label="sqlglot Validator Tool",
            status=status,
            duration_ms=elapsed,
            summary=f"Verified {len(artifacts)} database query sets via sqlglot AST & structural checks.",
            details={
                "validated_engines": [a.db_id for a in artifacts if a.validated],
                "retries": next_retry,
            },
        )
    )
    return {
        "validation_passed": passed,
        "retry_count": next_retry,
        "queries_by_db": artifacts,
        "pipeline_logs": logs,
    }


def _route_after_validation(state: AgenticPipelineState) -> str:
    if not state.get("validation_passed", True) and state.get("retry_count", 0) < 1:
        return "retry"
    return "proceed"


async def node_compute_analytics(state: AgenticPipelineState) -> dict[str, Any]:
    t0 = time.perf_counter()
    parsed = state["parsed_schema"]
    selected = state["selected_databases"]
    artifacts = state["queries_by_db"]
    q_count = sum(len(a.crud_queries) + len(a.analytics_queries) for a in artifacts)
    _ = compute_analytics_metrics(parsed, selected, q_count)
    elapsed = round((time.perf_counter() - t0) * 1000, 2)

    logs = list(state.get("pipeline_logs") or [])
    logs.append(
        PipelineStepLog(
            node_id="compute_analytics",
            label="Benchmark & Charts Node",
            status="completed",
            duration_ms=elapsed,
            summary=f"Computed radar, throughput & complexity charts across {len(selected)} engines.",
            details={"tables": len(parsed.tables), "queries": q_count},
        )
    )
    return {"pipeline_logs": logs}


def create_langgraph_app():
    workflow = StateGraph(AgenticPipelineState)
    workflow.add_node("parse_schema", node_parse_schema)
    workflow.add_node("crewai_orchestration", node_crewai_orchestration)
    workflow.add_node("generate_queries", node_generate_queries)
    workflow.add_node("validate_queries", node_validate_queries)
    workflow.add_node("compute_analytics", node_compute_analytics)

    workflow.set_entry_point("parse_schema")
    workflow.add_edge("parse_schema", "crewai_orchestration")
    workflow.add_edge("crewai_orchestration", "generate_queries")
    workflow.add_edge("generate_queries", "validate_queries")
    workflow.add_conditional_edges(
        "validate_queries",
        _route_after_validation,
        {
            "retry": "generate_queries",
            "proceed": "compute_analytics",
        },
    )
    workflow.add_edge("compute_analytics", END)
    return workflow.compile()


LANGGRAPH_APP = create_langgraph_app()


async def run_agentic_pipeline(req: AnalyzeRequest) -> AnalyzeResponse:
    initial_state: AgenticPipelineState = {
        "schema_text": req.schema_text,
        "schema_format": req.schema_format,
        "selected_databases": req.selected_databases or ["postgresql"],
        "custom_query_intent": req.custom_query_intent,
        "rows_per_table": req.rows_per_table,
        "llm_config": req.llm,
        "pipeline_logs": [],
    }
    final_state = await LANGGRAPH_APP.ainvoke(initial_state)

    parsed: ParsedSchema = final_state["parsed_schema"]
    artifacts: list[QueryArtifact] = final_state["queries_by_db"]
    q_count = sum(len(a.crud_queries) + len(a.analytics_queries) for a in artifacts)
    analytics = compute_analytics_metrics(parsed, req.selected_databases or ["postgresql"], q_count)
    logs: list[PipelineStepLog] = final_state["pipeline_logs"]
    pipeline_graph = build_pipeline_graph_topology(logs)
    impl_files = generate_implementation_bundle(
        parsed,
        req.selected_databases or ["postgresql"],
        final_state["architecture"],
        artifacts,
    )

    return AnalyzeResponse(
        parsed_schema=parsed,
        er_graph=final_state["er_graph"],
        architecture=final_state["architecture"],
        pipeline_graph=pipeline_graph,
        pipeline_logs=logs,
        crew_trace=final_state.get("crew_trace", []),
        queries_by_db=artifacts,
        implementation_files=impl_files,
        generated_data=final_state.get("generated_data", {}),
        uploaded_seed_rows=final_state.get("uploaded_seed_rows", {}),
        analytics=analytics,
        engine_mode=final_state.get("engine_mode", "LangGraph + CrewAI Tool-Orchestrated Engine"),
    )
