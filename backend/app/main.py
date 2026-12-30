from __future__ import annotations

import json
from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, StreamingResponse

from .architecture import compute_analytics_metrics
from .graph import LANGGRAPH_APP, build_pipeline_graph_topology, run_agentic_pipeline
from .implementation import build_export_zip_bytes, generate_implementation_bundle
from .models import (
    AnalyzeRequest,
    AnalyzeResponse,
    DB_CATALOG,
    DatabaseId,
    SandboxExecuteRequest,
    SandboxExecuteResponse,
    SchemaFormat,
)
from .parser import detect_schema_format, extract_uploaded_sql_inserts, parse_schema_input
from .sandbox import execute_sql_in_sandbox
from .storage import (
    delete_saved_run,
    get_db_stats,
    get_saved_run,
    list_saved_runs,
    log_query_execution,
    save_analysis_run,
    save_uploaded_sql_file,
)

load_dotenv()

app = FastAPI(
    title="Agentic Polyglot DB Architect API",
    description="LangGraph + CrewAI + Tools powered SQL uploader, synthetic data generator, multi-DB query synthesizer, and architecture designer.",
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
async def health():
    return {"status": "ok", "service": "agentic-polyglot-db-architect", "frameworks": ["langgraph", "crewai", "sqlglot"]}


@app.get("/api/databases")
async def list_databases():
    return {"databases": [meta.model_dump() for meta in DB_CATALOG.values()]}


@app.post("/api/upload-sql")
async def upload_sql_file(file: UploadFile = File(...)):
    """Accepts an uploaded .sql / .prisma / .json / .dbml file and extracts schema + any existing INSERT seed rows."""
    raw = await file.read()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        text = raw.decode("latin-1", errors="ignore")

    if not text.strip():
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    fmt = detect_schema_format(text, "auto")
    try:
        parsed = parse_schema_input(text, fmt)  # type: ignore[arg-type]
        inserts = extract_uploaded_sql_inserts(text, parsed)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    saved_file_path = save_uploaded_sql_file(file.filename or "uploaded.sql", text)

    return {
        "filename": file.filename,
        "size_bytes": len(raw),
        "saved_file_path": saved_file_path,
        "schema_text": text,
        "format_detected": parsed.format_detected,
        "summary": parsed.summary,
        "tables": [t.name for t in parsed.tables],
        "uploaded_insert_counts": {k: len(v) for k, v in inserts.items()},
    }


@app.post("/api/upload-and-analyze", response_model=AnalyzeResponse)
async def upload_and_analyze(
    file: UploadFile = File(...),
    selected_databases: str = Form(default="postgresql,mongodb,redis,clickhouse"),
    rows_per_table: int = Form(default=5),
    custom_query_intent: str = Form(default=""),
):
    raw = await file.read()
    text = raw.decode("utf-8", errors="ignore")
    if not text.strip():
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    save_uploaded_sql_file(file.filename or "uploaded.sql", text)
    dbs: list[DatabaseId] = [d.strip() for d in selected_databases.split(",") if d.strip()]  # type: ignore[assignment]
    req = AnalyzeRequest(
        schema_text=text,
        schema_format="auto",
        selected_databases=dbs or ["postgresql"],
        rows_per_table=rows_per_table,
        source_name=file.filename or "uploaded.sql",
        custom_query_intent=custom_query_intent,
    )
    res = await run_agentic_pipeline(req)
    res_dict = res.model_dump()
    run_id = save_analysis_run(req.source_name, req.schema_text, list(req.selected_databases), req.rows_per_table, res_dict)
    res.saved_run_id = run_id
    res.storage_path = res_dict.get("storage_path")
    return res


@app.post("/api/analyze", response_model=AnalyzeResponse)
async def analyze_schema(req: AnalyzeRequest):
    try:
        res = await run_agentic_pipeline(req)
        res_dict = res.model_dump()
        run_id = save_analysis_run(req.source_name, req.schema_text, list(req.selected_databases), req.rows_per_table, res_dict)
        res.saved_run_id = run_id
        res.storage_path = res_dict.get("storage_path")
        return res
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Pipeline failed: {exc}") from exc


@app.get("/api/history")
async def get_history():
    return {"runs": list_saved_runs()}


@app.get("/api/history/{run_id}")
async def get_history_item(run_id: str):
    item = get_saved_run(run_id)
    if not item:
        raise HTTPException(status_code=404, detail="Saved run not found")
    return item


@app.delete("/api/history/{run_id}")
async def delete_history_item(run_id: str):
    ok = delete_saved_run(run_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Saved run not found")
    return {"deleted": True, "id": run_id}


@app.get("/api/db-stats")
async def database_stats():
    """Returns backend SQLite table inventory, row counts, and recent sandbox executions."""
    return get_db_stats()


@app.post("/api/sandbox/execute", response_model=SandboxExecuteResponse)
async def sandbox_execute(req: SandboxExecuteRequest):
    """Executes real SQL against an isolated SQLite sandbox seeded with the user's schema & synthetic data."""
    try:
        res = execute_sql_in_sandbox(
            schema_text=req.schema_text,
            schema_format=req.schema_format,
            query_sql=req.query_sql,
            rows_per_table=req.rows_per_table,
        )
        log_query_execution(
            run_id=req.run_id,
            dialect="sqlite",
            query_sql=req.query_sql,
            status="success",
            rows_returned=res["rows_returned"],
            duration_ms=res["duration_ms"],
        )
        return SandboxExecuteResponse(**res)
    except Exception as exc:
        log_query_execution(
            run_id=req.run_id,
            dialect="sqlite",
            query_sql=req.query_sql,
            status="error",
            rows_returned=0,
            duration_ms=0.0,
        )
        raise HTTPException(status_code=400, detail=f"SQL Sandbox Error: {exc}") from exc


@app.post("/api/export/bundle")
async def export_project_bundle(req: AnalyzeRequest):
    """Generates and downloads a complete ZIP archive with Docker Compose, ORM models, Prisma, CDC pipeline & DB scripts."""
    try:
        res = await run_agentic_pipeline(req)
        zip_bytes = build_export_zip_bytes(
            res.parsed_schema,
            list(req.selected_databases),
            res.architecture,
            res.queries_by_db,
            res.implementation_files,
        )
        return Response(
            content=zip_bytes,
            media_type="application/zip",
            headers={"Content-Disposition": 'attachment; filename="polyglot_db_architecture_bundle.zip"'},
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/analyze/stream")
async def analyze_schema_stream(req: AnalyzeRequest):
    """Streams live LangGraph + CrewAI node execution events (SSE) followed by the final AnalyzeResponse."""

    async def event_generator():
        initial_state = {
            "schema_text": req.schema_text,
            "schema_format": req.schema_format,
            "selected_databases": req.selected_databases or ["postgresql"],
            "custom_query_intent": req.custom_query_intent,
            "rows_per_table": req.rows_per_table,
            "llm_config": req.llm,
            "pipeline_logs": [],
        }
        accumulated = dict(initial_state)
        try:
            async for chunk in LANGGRAPH_APP.astream(initial_state, stream_mode="updates"):
                for node_name, update in chunk.items():
                    accumulated.update(update)
                    logs = accumulated.get("pipeline_logs", [])
                    latest = logs[-1].model_dump() if logs else {"node_id": node_name}
                    yield f"event: step\ndata: {json.dumps({'node': node_name, 'log': latest})}\n\n"

            parsed = accumulated["parsed_schema"]
            artifacts = accumulated["queries_by_db"]
            q_count = sum(len(a.crud_queries) + len(a.analytics_queries) for a in artifacts)
            analytics = compute_analytics_metrics(parsed, req.selected_databases or ["postgresql"], q_count)
            logs = accumulated["pipeline_logs"]
            impl_files = generate_implementation_bundle(
                parsed,
                req.selected_databases or ["postgresql"],
                accumulated["architecture"],
                artifacts,
            )
            response = AnalyzeResponse(
                parsed_schema=parsed,
                er_graph=accumulated["er_graph"],
                architecture=accumulated["architecture"],
                pipeline_graph=build_pipeline_graph_topology(logs),
                pipeline_logs=logs,
                crew_trace=accumulated.get("crew_trace", []),
                queries_by_db=artifacts,
                implementation_files=impl_files,
                generated_data=accumulated.get("generated_data", {}),
                uploaded_seed_rows=accumulated.get("uploaded_seed_rows", {}),
                analytics=analytics,
                engine_mode=accumulated.get("engine_mode", "LangGraph + CrewAI Tool-Orchestrated Engine"),
            )
            res_dict = response.model_dump()
            run_id = save_analysis_run(
                req.source_name,
                req.schema_text,
                list(req.selected_databases),
                req.rows_per_table,
                res_dict,
            )
            response.saved_run_id = run_id
            response.storage_path = res_dict.get("storage_path")
            yield f"event: result\ndata: {response.model_dump_json()}\n\n"
        except Exception as exc:
            yield f"event: error\ndata: {json.dumps({'detail': str(exc)})}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")
