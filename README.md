# Agentic Polyglot DB Architect

![Python](https://img.shields.io/badge/Python-60.22%25-3776AB?style=flat-square&logo=python&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript%20%2F%20React-36.84%25-3178C6?style=flat-square&logo=typescript&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688?style=flat-square&logo=fastapi&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-0.2.50%2B-1C3C3C?style=flat-square)
![CrewAI](https://img.shields.io/badge/CrewAI-0.100%2B-FF5A5F?style=flat-square)
![React](https://img.shields.io/badge/React-19-61DAFB?style=flat-square&logo=react&logoColor=black)
![TailwindCSS](https://img.shields.io/badge/Tailwind%20CSS-4.0-06B6D4?style=flat-square&logo=tailwindcss&logoColor=white)

A full-stack **Agentic AI Database Architecture & Multi-DB Query Studio** powered by **LangGraph + CrewAI + FastAPI + sqlglot** on the backend and **React 19 + TypeScript + Tailwind CSS v4 + React Flow (`@xyflow/react`) + Recharts** on the frontend.

Upload or paste any database schema (**SQL DDL**, **Prisma**, **JSON**, or **DSL / DBML**) and watch a 5-stage agentic pipeline parse entities, orchestrate multi-agent CrewAI analysis, synthesize polyglot architectures across 8 database engines, generate synthetic seed data, validate dialect queries via `sqlglot` AST checks, and render interactive graphs and analytics.

---

## Technology Stack & Language Breakdown

Exact source-code distribution across the repository (**31 source files**, **214,218 bytes**, **5,142 lines of code**, excluding lockfiles and binary SQLite storage):

| Language / Technology | Role in Project | Files | Lines | Size (Bytes) | Share (%) |
| :--- | :--- | :---: | :---: | :---: | :---: |
| **Python** | FastAPI API, LangGraph pipeline, CrewAI agents/tools, `sqlglot` parser & query validator, synthetic data generator, SQLite storage, tests | 13 | 3,087 | 129,005 | **60.22%** |
| **TypeScript & React (`TSX` + `TS`)** | React 19 UI components (`TSX`: **31.94%** / 68,424 B) & typed API/presets/models (`TS`: **4.90%** / 10,494 B) | 12 | 1,895 | 78,918 | **36.84%** |
| **SQL** | Sample schemas & uploaded SQL seed fixtures | 3 | 110 | 4,639 | **2.17%** |
| **CSS (Tailwind CSS v4)** | Styling & theme configuration | 1 | 31 | 668 | **0.31%** |
| **PowerShell** | One-command local dev launcher (`start.ps1`) | 1 | 7 | 584 | **0.27%** |
| **HTML** | Vite SPA entry shell (`index.html`) | 1 | 12 | 404 | **0.19%** |

```text
Python                  ██████████████████████████████░░░░░░░░░░░░░░░░░░░░  60.22%
TypeScript / React      ██████████████████░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░  36.84%  (React TSX: 31.94% | TS: 4.90%)
SQL                     █░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░   2.17%
CSS / PowerShell / HTML ░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░   0.77%
```

### Core Frameworks & Libraries

| Layer | Technologies Used |
| :--- | :--- |
| **Backend API & Validation** | `FastAPI >=0.115.0`, `Uvicorn >=0.32.0`, `Pydantic >=2.9.0`, `python-multipart`, `python-dotenv`, `httpx` |
| **Agentic AI & Orchestration** | `LangGraph >=0.2.50`, `LangChain Core >=0.3.20`, `CrewAI >=0.100.0` (with optional Gemini, OpenAI, Ollama, or offline deterministic tool mode) |
| **SQL Parsing & Transpilation** | `sqlglot >=25.30.0` (AST parsing, multi-dialect DDL/CRUD generation & validation) |
| **Frontend UI & Visualization** | `React 19`, `TypeScript 5.7`, `Vite 6`, `Tailwind CSS v4`, `@xyflow/react 12` (ER, Pipeline & Architecture graphs), `Recharts 2.15`, `Lucide React` |
| **Persistence & Testing** | SQLite (`backend/data/architect_store.db` run history & uploaded schemas), `pytest >=8.3.0` |

---

## Agentic Pipeline Architecture

Every schema analysis executes through a 5-node **LangGraph** state machine (`backend/app/graph.py`) with real-time Server-Sent Events (SSE) streaming and **CrewAI** specialized agents (`backend/app/crew.py`):

```mermaid
flowchart LR
    A["1. parse_schema<br/>(SQLSchemaParserTool)"] --> B["2. crewai_orchestration<br/>(Inspector + Data Synth + Architect)"]
    B --> C["3. generate_queries<br/>(Multi-DB DDL, CRUD, Seeds)"]
    C --> D["4. validate_queries<br/>(sqlglot AST Verification)"]
    D -- "Retry on failure" --> C
    D -- "Passed" --> E["5. compute_analytics<br/>(Benchmarks & Charts)"]
```

### Supported Polyglot Databases (`DB_CATALOG`)
Toggle any combination of **8 database engines** to see the architecture, table placement, and generated queries adapt dynamically:

- **OLTP Relational:** PostgreSQL, MySQL, SQLite
- **Document NoSQL:** MongoDB
- **In-Memory Cache:** Redis
- **Graph DB:** Neo4j
- **OLAP Columnar:** ClickHouse
- **Vector Store:** pgvector

---

## Features

1. **Universal Schema Input & File Upload**: Paste or upload `.sql`, `.prisma`, `.json`, or `.dbml` files; automatically detects format and extracts existing `INSERT` seed rows.
2. **Live LangGraph + CrewAI Pipeline Graph**: Streams step-by-step execution over SSE (`/api/analyze/stream`) with node latency, CrewAI agent trace, and self-correcting `sqlglot` validation loop.
3. **Interactive Polyglot Architecture Simulator**: Visualizes data flows across OLTP, Cache-Aside, CDC Event Bus, OLAP, Graph, and Vector RAG layers in React Flow.
4. **Auto-Generated ER Diagram**: Interactive entity-relationship canvas with primary/foreign key badges, column types, and relationship edges.
5. **Multi-Database Query & Seed Generator**: Produces dialect-verified DDL, CRUD queries, analytics/aggregations, Cypher/Vector queries, and synthetic seed datasets.
6. **Analytics & Comparison Charts**: Recharts radar comparisons, read/write/OLAP throughput bars, and entity complexity distributions.
7. **Saved Run History**: Persists uploaded SQL files and analysis snapshots in local SQLite (`backend/data/architect_store.db`).

---

## API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Service health & active frameworks (`langgraph`, `crewai`, `sqlglot`) |
| `GET` | `/api/databases` | Lists all 8 supported database engines & capability scores |
| `POST` | `/api/upload-sql` | Uploads a schema file, detects format, and extracts `INSERT` seed rows |
| `POST` | `/api/upload-and-analyze` | Uploads a file and runs the full agentic pipeline |
| `POST` | `/api/analyze` | Runs the pipeline for pasted schema text & selected databases |
| `POST` | `/api/analyze/stream` | Streams live LangGraph + CrewAI step events via SSE |
| `GET` / `DELETE` | `/api/history`, `/api/history/{run_id}` | List, inspect, or delete saved analysis runs |

---

## Project Structure

```text
Agentic-Polyglot-DB-Architect/
├── backend/
│   ├── app/
│   │   ├── main.py             # FastAPI app, REST & SSE streaming endpoints
│   │   ├── graph.py            # LangGraph 5-node state machine & topology builder
│   │   ├── crew.py             # CrewAI multi-agent crew & LLM resolver
│   │   ├── tools.py            # CrewAI BaseTool wrappers (parser, data, sqlglot, arch)
│   │   ├── parser.py           # SQL / Prisma / JSON / DBML parser & ER graph builder
│   │   ├── architecture.py     # Polyglot placement & analytics metrics engine
│   │   ├── generators.py       # Multi-DB DDL, CRUD, Cypher, Vector & OLAP generators
│   │   ├── data_generator.py   # Synthetic row generator & seed formatter
│   │   ├── llm.py              # Optional Gemini / OpenAI / Ollama client
│   │   ├── models.py           # Pydantic models & DB_CATALOG
│   │   └── storage.py          # SQLite run history & upload persistence
│   ├── data/                   # SQLite history DB & sample uploaded SQL schemas
│   ├── tests/test_pipeline.py  # Pytest suite for parser & agentic pipeline
│   ├── .env.example            # Optional LLM environment variables
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── App.tsx             # Main studio layout & state orchestration
│   │   ├── api.ts              # Backend REST & SSE client
│   │   ├── presets.ts          # Built-in sample schemas
│   │   ├── types.ts            # Shared TypeScript interfaces
│   │   └── components/         # ERDiagram, ArchitectureGraph, PipelineGraph, QueryExplorer, GeneratedData, AnalyticsCharts
│   ├── package.json
│   └── vite.config.ts
├── sample_workspace_rag.sql    # Sample RAG SQL schema
└── start.ps1                   # Windows PowerShell dual-server launcher
```

---

## Quick Start

### 1. Backend Setup
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env   # Optional: add GEMINI_API_KEY, OPENAI_API_KEY, or Ollama settings
uvicorn app.main:app --reload --port 8000
```
> The system also runs completely offline using its deterministic `sqlglot` + CrewAI tool-orchestrated engine when no external LLM API key is set.

### 2. Frontend Setup
```powershell
cd frontend
npm install
npm run dev
```

### 3. One-Command Launch (Windows PowerShell)
Once both virtual environment and `node_modules` are installed:
```powershell
.\start.ps1
```
- **Frontend UI:** `http://localhost:5173`
- **Backend Swagger Docs:** `http://127.0.0.1:8000/docs`

### 4. Run Backend Tests
```powershell
cd backend
.\.venv\Scripts\pytest.exe
```
