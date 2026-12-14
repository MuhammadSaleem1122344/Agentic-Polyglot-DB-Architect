# Agentic Polyglot DB Architect

A complete full-stack **Agentic AI Database Architecture & Multi-DB Query Studio** built with **LangGraph + FastAPI + sqlglot** (backend) and **React + TypeScript + Tailwind CSS + React Flow + Recharts** (frontend).

## Features
1. **Universal Schema Input**: Write or paste schemas in **SQL DDL**, **Prisma**, **JSON**, or **DSL / DBML**.
2. **LangGraph Agentic Pipeline (with Live Pipeline Graph)**:
   - `parse_schema` → `design_architecture` → `generate_queries` → `validate_queries` (with self-correction loop) → `compute_analytics`.
   - Visualized as an interactive DAG with execution latency and state inspection.
3. **Interactive "Insert DB" Architecture Simulator**:
   - Toggle **PostgreSQL, MySQL, SQLite, MongoDB, Redis, Neo4j, ClickHouse, pgvector** and instantly see the complete system & data-flow architecture adapt (OLTP, Cache-Aside, CDC Event Bus, OLAP, Graph, Vector RAG).
4. **Auto-Generated ER Diagram**:
   - Interactive entity-relationship canvas with PK/FK badges, column types, workload classification, and relationship edges.
5. **Multi-Database Query & DDL Generator**:
   - Generates DDL, CRUD, Joins/Aggregations, Cypher/Vector queries, and Index recommendations per engine, verified with **`sqlglot`**.
6. **Analytics & Comparison Charts**:
   - Radar chart, Read/Write/OLAP comparison bars, entity complexity chart, and workload distribution.

## Quick Start
Run both servers with one script:
```powershell
.\start.ps1
```
Or manually:
- Backend: `.\backend\.venv\Scripts\uvicorn app.main:app --reload --port 8000` (from `backend/`)
- Frontend: `npm run dev` (from `frontend/`)
