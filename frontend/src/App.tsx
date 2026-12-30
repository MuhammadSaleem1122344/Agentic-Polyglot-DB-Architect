import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  BarChart3,
  Bot,
  Code2,
  Cpu,
  Database,
  FileCode2,
  GitBranch,
  History,
  Layers,
  Package,
  Play,
  Plus,
  Settings2,
  Sparkles,
  Table2,
  TableProperties,
  Trash2,
  Upload,
  Workflow,
  X,
} from 'lucide-react';
import {
  deleteSavedRun,
  fetchDatabases,
  fetchDbStats,
  fetchSavedHistory,
  loadSavedRun,
  runAnalyzeStream,
  uploadSqlFile,
} from './api';
import { ArchitectureGraphView } from './components/ArchitectureGraphView';
import { AnalyticsChartsView } from './components/AnalyticsChartsView';
import { ERDiagramView } from './components/ERDiagramView';
import { GeneratedDataView } from './components/GeneratedDataView';
import { ImplementationStudioView } from './components/ImplementationStudioView';
import { PipelineGraphView } from './components/PipelineGraphView';
import { QueryExplorerView } from './components/QueryExplorerView';
import { SCHEMA_PRESETS } from './presets';
import {
  AnalyzeResponse,
  DatabaseId,
  DatabaseMeta,
  DbStatsResponse,
  LLMConfig,
  LLMProvider,
  PipelineStepLog,
  SavedRunSummary,
  SchemaFormat,
} from './types';

type ActiveTab = 'architecture' | 'er' | 'queries' | 'data' | 'implementation' | 'pipeline' | 'charts';

export function App() {
  const [catalog, setCatalog] = useState<DatabaseMeta[]>([]);
  const [schemaText, setSchemaText] = useState(SCHEMA_PRESETS[0].schema);
  const [schemaFormat, setSchemaFormat] = useState<SchemaFormat>(SCHEMA_PRESETS[0].format);
  const [selectedDbs, setSelectedDbs] = useState<DatabaseId[]>(SCHEMA_PRESETS[0].recommendedDbs);
  const [customIntent, setCustomIntent] = useState(SCHEMA_PRESETS[0].intent);
  const [rowsPerTable, setRowsPerTable] = useState<number>(5);
  const [uploadedFileName, setUploadedFileName] = useState<string | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const [llmConfig, setLlmConfig] = useState<LLMConfig>({ provider: 'auto', api_key: '', model: '' });
  const [showSettings, setShowSettings] = useState(false);
  const [showHistory, setShowHistory] = useState(false);
  const [historyRuns, setHistoryRuns] = useState<SavedRunSummary[]>([]);
  const [dbStats, setDbStats] = useState<DbStatsResponse | null>(null);

  const [activeTab, setActiveTab] = useState<ActiveTab>('architecture');
  const [loading, setLoading] = useState(false);
  const [activeNode, setActiveNode] = useState<string | null>(null);
  const [liveLogs, setLiveLogs] = useState<PipelineStepLog[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<AnalyzeResponse | null>(null);

  const refreshHistory = () => {
    fetchSavedHistory()
      .then((runs) => setHistoryRuns(runs))
      .catch(() => {});
    fetchDbStats()
      .then((stats) => setDbStats(stats))
      .catch(() => {});
  };

  useEffect(() => {
    fetchDatabases()
      .then((dbs) => setCatalog(dbs))
      .catch(() => {});
    refreshHistory();
  }, []);

  const executePipeline = async (
    dbsOverride?: DatabaseId[],
    schemaOverride?: string,
    formatOverride?: SchemaFormat,
    rowsOverride?: number,
    sourceNameOverride?: string
  ) => {
    const targetDbs = dbsOverride ?? selectedDbs;
    if (targetDbs.length === 0) {
      setError('Please select at least 1 database engine to design an architecture.');
      return;
    }
    setLoading(true);
    setError(null);
    setLiveLogs([]);
    setActiveNode('parse_schema');

    try {
      const data = await runAnalyzeStream(
        {
          schema_text: schemaOverride ?? schemaText,
          schema_format: formatOverride ?? schemaFormat,
          selected_databases: targetDbs,
          custom_query_intent: customIntent,
          rows_per_table: rowsOverride ?? rowsPerTable,
          source_name: sourceNameOverride ?? (uploadedFileName || 'editor_schema'),
          llm: llmConfig,
        },
        (step) => {
          setActiveNode(step.node);
          if (step.log) {
            setLiveLogs((prev) => [...prev, step.log]);
          }
        }
      );
      setResult(data);
      setActiveNode(null);
      refreshHistory();
    } catch (err: any) {
      setError(err?.message || 'Failed to execute agentic pipeline');
      setActiveNode(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    executePipeline(SCHEMA_PRESETS[0].recommendedDbs);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleSqlFileUpload = async (file: File) => {
    setError(null);
    setLoading(true);
    try {
      const uploaded = await uploadSqlFile(file);
      setUploadedFileName(`${uploaded.filename} (${uploaded.tables.length} tables)`);
      setSchemaText(uploaded.schema_text);
      setSchemaFormat(uploaded.format_detected);
      await executePipeline(selectedDbs, uploaded.schema_text, uploaded.format_detected, rowsPerTable, uploaded.filename);
    } catch (err: any) {
      setError(err?.message || 'Failed to parse uploaded SQL file');
      setLoading(false);
    }
  };

  const onDropFile = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
    const file = e.dataTransfer.files?.[0];
    if (file) handleSqlFileUpload(file);
  };

  const toggleDatabase = (dbId: DatabaseId) => {
    const exists = selectedDbs.includes(dbId);
    const updated = exists ? selectedDbs.filter((d) => d !== dbId) : [...selectedDbs, dbId];
    if (updated.length === 0) return;
    setSelectedDbs(updated);
    executePipeline(updated);
  };

  const applyPreset = (presetId: string) => {
    const p = SCHEMA_PRESETS.find((x) => x.id === presetId);
    if (!p) return;
    setUploadedFileName(null);
    setSchemaText(p.schema);
    setSchemaFormat(p.format);
    setSelectedDbs(p.recommendedDbs);
    setCustomIntent(p.intent);
    executePipeline(p.recommendedDbs, p.schema, p.format, rowsPerTable);
  };

  const selectedDbMetas = useMemo(
    () => catalog.filter((c) => selectedDbs.includes(c.id)),
    [catalog, selectedDbs]
  );

  const tabs: { id: ActiveTab; label: string; icon: any }[] = [
    { id: 'architecture', label: 'Architecture Design', icon: Layers },
    { id: 'er', label: 'ER Diagram', icon: GitBranch },
    { id: 'queries', label: 'Multi-DB Queries', icon: Code2 },
    { id: 'data', label: 'Seed Data & CrewAI', icon: TableProperties },
    { id: 'implementation', label: 'Live Sandbox & Code', icon: Package },
    { id: 'pipeline', label: 'LangGraph Pipeline', icon: Workflow },
    { id: 'charts', label: 'Analytics & Charts', icon: BarChart3 },
  ];

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col">
      {/* Top Header */}
      <header className="border-b border-slate-800/90 bg-slate-900/80 backdrop-blur px-5 py-3 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="h-9 w-9 rounded-xl bg-gradient-to-br from-indigo-500 to-sky-500 flex items-center justify-center shadow-lg shadow-indigo-500/20">
            <Bot className="h-5 w-5 text-white" />
          </div>
          <div>
            <h1 className="text-sm sm:text-base font-bold text-white tracking-tight">
              Agentic Polyglot DB Architect
            </h1>
            <p className="text-[11px] text-slate-400">
              LangGraph + CrewAI + Tools • SQL Upload • Auto Synthetic Data • Multi-DB Queries • Graphs & Charts
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          {result && (
            <span className="hidden md:inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-[11px] text-slate-300">
              <Cpu className="h-3.5 w-3.5 text-emerald-400" />
              {result.engine_mode}
            </span>
          )}
          <button
            onClick={() => {
              refreshHistory();
              setShowHistory((v) => !v);
            }}
            className="inline-flex items-center gap-1.5 rounded-lg border border-emerald-500/40 bg-emerald-500/10 px-3 py-1.5 text-xs font-medium text-emerald-300 hover:bg-emerald-500/20 transition cursor-pointer"
          >
            <History className="h-3.5 w-3.5" />
            Saved in DB ({historyRuns.length})
          </button>
          <button
            onClick={() => setShowSettings((v) => !v)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800/80 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700 transition cursor-pointer"
          >
            <Settings2 className="h-3.5 w-3.5 text-indigo-400" />
            AI Model Settings
          </button>
          <button
            onClick={() => executePipeline()}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-60 px-4 py-1.5 text-xs font-semibold text-white shadow-md shadow-indigo-500/20 transition cursor-pointer"
          >
            <Play className="h-3.5 w-3.5" />
            {loading ? 'Running Agents...' : 'Run Agentic Build'}
          </button>
        </div>
      </header>

      {/* Saved Backend Runs Drawer */}
      {showHistory && (
        <div className="border-b border-slate-800 bg-slate-900/95 px-5 py-3">
          <div className="max-w-7xl mx-auto">
            <div className="flex items-center justify-between mb-2">
              <div className="text-xs font-semibold text-emerald-300 flex items-center gap-2">
                <History className="h-4 w-4" />
                Saved in Backend SQLite (`backend/data/architect_store.db`) — {historyRuns.length} run(s)
              </div>
              <button
                onClick={() => setShowHistory(false)}
                className="inline-flex items-center gap-1 rounded border border-slate-700 px-2 py-1 text-[11px] text-slate-300 hover:bg-slate-800"
              >
                <X className="h-3 w-3" /> Close
              </button>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2 max-h-48 overflow-y-auto">
              {historyRuns.map((run) => (
                <div
                  key={run.id}
                  className="rounded-lg border border-slate-800 bg-slate-950 p-2.5 flex items-center justify-between gap-2"
                >
                  <button
                    onClick={async () => {
                      const item = await loadSavedRun(run.id);
                      setSchemaText(item.schema_text);
                      setResult(item.response);
                      setSelectedDbs(run.selected_databases);
                      setShowHistory(false);
                    }}
                    className="text-left min-w-0 flex-1 cursor-pointer"
                  >
                    <div className="text-xs font-semibold text-white truncate">{run.source_name}</div>
                    <div className="text-[10px] text-slate-400 truncate">
                      {run.tables_count} tables • {run.generated_rows_count} rows • {run.selected_databases.length} DBs
                    </div>
                  </button>
                  <button
                    onClick={async () => {
                      await deleteSavedRun(run.id);
                      refreshHistory();
                    }}
                    className="text-slate-500 hover:text-rose-400 p-1 cursor-pointer"
                    title="Delete saved run"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Optional LLM Settings Drawer */}
      {showSettings && (
        <div className="border-b border-slate-800 bg-slate-900/95 px-5 py-3">
          <div className="max-w-6xl mx-auto flex flex-wrap items-end gap-3">
            <div>
              <label className="block text-[11px] text-slate-400 mb-1">Agent LLM Provider (LangGraph + CrewAI)</label>
              <select
                value={llmConfig.provider}
                onChange={(e) => setLlmConfig({ ...llmConfig, provider: e.target.value as LLMProvider })}
                className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-slate-100"
              >
                <option value="auto">Auto (Env Key or Tool-Orchestrated Engine)</option>
                <option value="heuristic">Offline CrewAI Tools + sqlglot Engine (No API key)</option>
                <option value="gemini">Google Gemini</option>
                <option value="openai">OpenAI / Compatible</option>
                <option value="ollama">Local Ollama</option>
              </select>
            </div>
            {(llmConfig.provider === 'gemini' || llmConfig.provider === 'openai') && (
              <div>
                <label className="block text-[11px] text-slate-400 mb-1">API Key (Optional)</label>
                <input
                  type="password"
                  placeholder="Paste API key..."
                  value={llmConfig.api_key || ''}
                  onChange={(e) => setLlmConfig({ ...llmConfig, api_key: e.target.value })}
                  className="w-60 rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-slate-100"
                />
              </div>
            )}
            <div>
              <label className="block text-[11px] text-slate-400 mb-1">Model Override</label>
              <input
                type="text"
                placeholder={llmConfig.provider === 'ollama' ? 'llama3.1' : 'gemini-2.5-flash / gpt-4o-mini'}
                value={llmConfig.model || ''}
                onChange={(e) => setLlmConfig({ ...llmConfig, model: e.target.value })}
                className="w-52 rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-slate-100"
              />
            </div>
            <button
              onClick={() => setShowSettings(false)}
              className="ml-auto inline-flex items-center gap-1 rounded-lg border border-slate-700 px-2.5 py-1.5 text-xs text-slate-300 hover:bg-slate-800"
            >
              <X className="h-3.5 w-3.5" /> Close
            </button>
          </div>
        </div>
      )}

      {/* Main Split Layout */}
      <div className="flex-1 grid grid-cols-1 lg:grid-cols-12">
        {/* Left Control Panel: SQL Upload + Schema + Data Rows + Insert Databases */}
        <aside className="lg:col-span-4 xl:col-span-3 border-r border-slate-800 bg-slate-900/40 p-4 flex flex-col gap-4 overflow-y-auto">
          {/* SQL File Upload Dropzone */}
          <div
            onDragOver={(e) => {
              e.preventDefault();
              setIsDragging(true);
            }}
            onDragLeave={() => setIsDragging(false)}
            onDrop={onDropFile}
            onClick={() => fileInputRef.current?.click()}
            className={`rounded-xl border-2 border-dashed p-3.5 text-center cursor-pointer transition ${
              isDragging
                ? 'border-indigo-400 bg-indigo-500/15'
                : 'border-slate-700 bg-slate-950/70 hover:border-indigo-500/70'
            }`}
          >
            <input
              ref={fileInputRef}
              type="file"
              accept=".sql,.prisma,.json,.dbml,.txt"
              className="hidden"
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) handleSqlFileUpload(f);
              }}
            />
            <div className="flex items-center justify-center gap-2 text-xs font-semibold text-indigo-300">
              <Upload className="h-4 w-4" />
              <span>Upload .SQL / Schema File</span>
            </div>
            <p className="text-[11px] text-slate-400 mt-1">
              Drag & drop or click to upload `.sql` — auto-generates data & multi-DB queries
            </p>
            {uploadedFileName && (
              <div className="mt-2 inline-flex items-center gap-1.5 rounded-md bg-emerald-500/15 px-2 py-0.5 text-[11px] text-emerald-300 border border-emerald-500/30">
                <FileCode2 className="h-3 w-3" /> {uploadedFileName}
              </div>
            )}
          </div>

          {/* Presets */}
          <div>
            <div className="flex items-center justify-between mb-1.5">
              <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                Quick Schema Presets
              </span>
            </div>
            <div className="flex flex-wrap gap-1.5">
              {SCHEMA_PRESETS.map((p) => (
                <button
                  key={p.id}
                  onClick={() => applyPreset(p.id)}
                  className="rounded-md border border-slate-700 bg-slate-900 px-2.5 py-1 text-[11px] text-slate-200 hover:border-indigo-500 hover:text-white transition cursor-pointer"
                >
                  {p.label}
                </button>
              ))}
            </div>
          </div>

          {/* Schema Code Editor */}
          <div className="flex flex-col gap-2">
            <div className="flex items-center justify-between">
              <label className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                SQL / Schema Input
              </label>
              <select
                value={schemaFormat}
                onChange={(e) => setSchemaFormat(e.target.value as SchemaFormat)}
                className="rounded border border-slate-700 bg-slate-950 px-2 py-0.5 text-[11px] text-slate-200"
              >
                <option value="auto">Auto Detect</option>
                <option value="sql">SQL DDL</option>
                <option value="prisma">Prisma</option>
                <option value="json">JSON</option>
                <option value="dsl">DSL / DBML</option>
              </select>
            </div>
            <textarea
              value={schemaText}
              onChange={(e) => setSchemaText(e.target.value)}
              rows={9}
              spellCheck={false}
              className="w-full rounded-xl border border-slate-800 bg-slate-950 p-3 font-mono text-xs text-sky-100 focus:border-indigo-500 focus:outline-none leading-relaxed"
              placeholder="Upload a .sql file or paste CREATE TABLE SQL, Prisma, JSON, or DSL..."
            />
          </div>

          {/* Auto Data Generation Settings + Query Intent */}
          <div className="grid grid-cols-3 gap-2 items-end">
            <div className="col-span-2">
              <label className="block text-[11px] font-semibold uppercase tracking-wider text-slate-400 mb-1">
                Query Intent (Optional)
              </label>
              <input
                type="text"
                value={customIntent}
                onChange={(e) => setCustomIntent(e.target.value)}
                placeholder="e.g., Top spending users"
                className="w-full rounded-lg border border-slate-800 bg-slate-950 px-2.5 py-1.5 text-xs text-slate-100 focus:border-indigo-500 focus:outline-none"
              />
            </div>
            <div>
              <label className="block text-[11px] font-semibold uppercase tracking-wider text-slate-400 mb-1">
                Seed Rows
              </label>
              <select
                value={rowsPerTable}
                onChange={(e) => {
                  const val = Number(e.target.value);
                  setRowsPerTable(val);
                  executePipeline(selectedDbs, schemaText, schemaFormat, val);
                }}
                className="w-full rounded-lg border border-slate-800 bg-slate-950 px-2 py-1.5 text-xs text-amber-300 font-semibold"
              >
                <option value={3}>3 rows</option>
                <option value={5}>5 rows</option>
                <option value={10}>10 rows</option>
                <option value={20}>20 rows</option>
              </select>
            </div>
          </div>

          {/* Interactive Insert DB Simulator */}
          <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-3">
            <div className="flex items-center justify-between mb-2">
              <span className="text-[11px] font-semibold uppercase tracking-wider text-indigo-300 flex items-center gap-1.5">
                <Database className="h-3.5 w-3.5" /> Insert / Toggle Databases
              </span>
              <span className="text-[10px] text-slate-400">{selectedDbs.length} active</span>
            </div>
            <p className="text-[11px] text-slate-400 mb-2.5">
              Click any DB to insert/remove it and re-generate architecture, data & queries:
            </p>
            <div className="grid grid-cols-2 gap-2">
              {catalog.map((db) => {
                const active = selectedDbs.includes(db.id);
                return (
                  <button
                    key={db.id}
                    onClick={() => toggleDatabase(db.id)}
                    className={`flex items-center justify-between rounded-lg border px-2.5 py-2 text-left transition cursor-pointer ${
                      active
                        ? 'bg-slate-900 text-white shadow-sm'
                        : 'border-slate-800 bg-slate-950/80 text-slate-400 hover:border-slate-700'
                    }`}
                    style={active ? { borderColor: db.color } : undefined}
                  >
                    <div className="min-w-0">
                      <div className="text-xs font-semibold truncate">{db.name}</div>
                      <div className="text-[9px] text-slate-400 truncate">{db.category}</div>
                    </div>
                    <span
                      className="ml-1.5 h-4 w-4 rounded flex items-center justify-center text-[10px] shrink-0"
                      style={{
                        backgroundColor: active ? `${db.color}30` : '#1e293b',
                        color: active ? db.color : '#64748b',
                      }}
                    >
                      {active ? '✓' : <Plus className="h-3 w-3" />}
                    </span>
                  </button>
                );
              })}
            </div>
          </div>

          {error && (
            <div className="rounded-lg border border-rose-500/40 bg-rose-950/50 p-3 text-xs text-rose-200">
              {error}
            </div>
          )}
        </aside>

        {/* Right Workspace: Tabs & Visualizations */}
        <main className="lg:col-span-8 xl:col-span-9 p-4 sm:p-5 flex flex-col gap-4 overflow-y-auto">
          {/* Navigation Tabs */}
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 pb-3">
            <div className="flex flex-wrap gap-1.5">
              {tabs.map((tab) => {
                const Icon = tab.icon;
                const isActive = activeTab === tab.id;
                return (
                  <button
                    key={tab.id}
                    onClick={() => setActiveTab(tab.id)}
                    className={`inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-xs font-semibold transition cursor-pointer ${
                      isActive
                        ? 'bg-indigo-600 text-white shadow-md shadow-indigo-500/20'
                        : 'bg-slate-900/80 text-slate-300 border border-slate-800 hover:border-slate-700'
                    }`}
                  >
                    <Icon className="h-3.5 w-3.5" />
                    {tab.label}
                  </button>
                );
              })}
            </div>

            {loading && (
              <div className="inline-flex items-center gap-2 rounded-full bg-amber-500/15 px-3 py-1 text-xs text-amber-300 border border-amber-500/30">
                <Sparkles className="h-3.5 w-3.5 animate-pulse" />
                Agent executing: <span className="font-mono">{activeNode || 'starting'}</span>
              </div>
            )}
          </div>

          {/* Active Tab Content */}
          {!result ? (
            <div className="flex-1 flex items-center justify-center rounded-2xl border border-dashed border-slate-800 bg-slate-900/30 p-12 text-center">
              <div>
                <Bot className="h-10 w-10 text-indigo-400 mx-auto mb-3 animate-bounce" />
                <h2 className="text-sm font-semibold text-white">Initializing LangGraph + CrewAI Agents...</h2>
                <p className="text-xs text-slate-400 mt-1">
                  Generating architecture, ER diagram, synthetic seed data, multi-DB queries, and charts.
                </p>
              </div>
            </div>
          ) : (
            <>
              {/* Live Table Inventory & Backend DB Status Strip */}
              <div className="rounded-xl border border-slate-800 bg-slate-900/60 px-4 py-2.5 flex flex-wrap items-center justify-between gap-2 text-xs">
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="inline-flex items-center gap-1 font-semibold text-sky-300">
                    <Table2 className="h-3.5 w-3.5" />
                    Schema Tables ({result.parsed_schema.tables.length}):
                  </span>
                  {result.parsed_schema.tables.map((t) => (
                    <span
                      key={t.name}
                      className="rounded-md bg-slate-950 px-2 py-0.5 font-mono text-[11px] text-slate-200 border border-slate-800"
                    >
                      {t.name} ({t.columns.length})
                    </span>
                  ))}
                </div>
                {dbStats && (
                  <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-emerald-300">
                    <Database className="h-3.5 w-3.5" />
                    <span>
                      Backend DB ({dbStats.backend_tables_count} tables):{' '}
                      <span className="font-mono text-slate-300">
                        {dbStats.backend_tables.map((t) => `${t}(${dbStats.row_counts[t] ?? 0})`).join(' · ')}
                      </span>
                    </span>
                  </div>
                )}
              </div>

              {activeTab === 'architecture' && <ArchitectureGraphView architecture={result.architecture} />}
              {activeTab === 'er' && (
                <ERDiagramView erGraph={result.er_graph} parsedSchema={result.parsed_schema} />
              )}
              {activeTab === 'queries' && <QueryExplorerView artifacts={result.queries_by_db} />}
              {activeTab === 'data' && (
                <GeneratedDataView
                  generatedData={result.generated_data}
                  uploadedSeedRows={result.uploaded_seed_rows}
                  crewTrace={result.crew_trace}
                  artifacts={result.queries_by_db}
                />
              )}
              {activeTab === 'implementation' && (
                <ImplementationStudioView
                  schemaText={schemaText}
                  schemaFormat={schemaFormat}
                  selectedDbs={selectedDbs}
                  customIntent={customIntent}
                  rowsPerTable={rowsPerTable}
                  sourceName={uploadedFileName || 'editor_schema'}
                  llmConfig={llmConfig}
                  savedRunId={result.saved_run_id}
                  parsedSchema={result.parsed_schema}
                  artifacts={result.queries_by_db}
                  implementationFiles={result.implementation_files || []}
                  onQueryExecuted={refreshHistory}
                />
              )}
              {activeTab === 'pipeline' && (
                <PipelineGraphView
                  graph={result.pipeline_graph}
                  logs={liveLogs.length > 0 && loading ? liveLogs : result.pipeline_logs}
                  activeNode={activeNode}
                  engineMode={result.engine_mode}
                />
              )}
              {activeTab === 'charts' && (
                <AnalyticsChartsView analytics={result.analytics} selectedDbMetas={selectedDbMetas} />
              )}
            </>
          )}
        </main>
      </div>
    </div>
  );
}

export default App;
