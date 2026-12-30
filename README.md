# Agentic Polyglot DB Architect

An advanced, portfolio-ready **Multi-Agent Database Architecture, Query Synthesis, Live SQL Sandbox & Implementation Studio** powered by **LangGraph + CrewAI + FastAPI + sqlglot** (Backend) and **React + TypeScript + Tailwind CSS + React Flow + Recharts** (Frontend).

---

## Core Architecture & Agentic Pipeline

1. **LangGraph Orchestration (`backend/app/graph.py`)**:
   - Stateful 5-node workflow with live SSE streaming (`/api/analyze/stream`) and self-correcting validation edges:
     1. `parse_schema` — SQL / Prisma / JSON / DSL AST parser + uploaded `INSERT` seed extractor
     2. `crewai_orchestration` — Executes 3 CrewAI Agents & 4 specialized `BaseTool` tools
     3. `generate_queries` — Synthesizes DDL, CRUD, Joins/Analytics, Cypher/Vector & Bulk Seed scripts
     4. `validate_queries` — Validates dialect syntax via `sqlglot` AST with automatic retry loop
     5. `compute_analytics` — Computes radar, throughput, complexity, and workload distribution metrics

2. **CrewAI Multi-Agent Crew & Tools (`backend/app/crew.py`, `backend/app/tools.py`)**:
   - `Senior SQL Schema & Seed Inspector` (`SQLSchemaParserTool`)
   - `Synthetic Data & Polyglot Seed Architect` (`SyntheticDataGeneratorTool`)
   - `Polyglot Architecture & Dialect Validation Engineer` (`PolyglotArchitectureAdvisorTool`, `SQLGlotDialectTranspilerTool`)

3. **8 Supported Database Engines**:
   - `PostgreSQL`, `MySQL`, `SQLite`, `MongoDB`, `Redis`, `Neo4j`, `ClickHouse`, `pgvector`

4. **Backend Persistence Database (`backend/data/architect_store.db`)**:
   - **3 Relational SQLite Tables** with foreign keys:
     - `saved_runs` — Uploaded/analyzed schemas, architecture pattern, timestamps, full snapshot
     - `schema_entities` — Normalized entity breakdown per run (columns, PKs, FKs, workload, store)
     - `query_executions` — Live SQL Sandbox execution logs (query, status, row count, latency ms)

5. **Live SQL Sandbox & Production Code Export (`backend/app/sandbox.py`, `backend/app/implementation.py`)**:
   - Execute real SQL (`SELECT`, `JOIN`, `GROUP BY`) against an isolated SQLite sandbox seeded with your generated data + inspect `EXPLAIN QUERY PLAN`.
   - Generate and download a complete `.zip` bundle containing `docker-compose.yml`, `models_sqlalchemy.py`, `schema.prisma`, `pipeline_blueprint.yaml`, `ARCHITECTURE.md`, and `databases/*`.

---

## Quick Start

Run both servers together:
```powershell
.\start.ps1
```
Or run separately:
- **Backend**:
  ```powershell
  cd backend
  .\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
  ```
- **Frontend**:
  ```powershell
  cd frontend
  cmd /c "npm run dev"
  ```
Open `http://localhost:5173` (API docs at `http://127.0.0.1:8000/docs`).
