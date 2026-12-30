import React, { useMemo, useState } from 'react';
import {
  Check,
  Copy,
  Download,
  FileCode2,
  Play,
  Terminal,
  Cpu,
  Package,
  AlertCircle,
} from 'lucide-react';
import { executeSandboxQuery, downloadProjectBundleZip } from '../api';
import {
  DatabaseId,
  ImplementationFile,
  LLMConfig,
  ParsedSchema,
  QueryArtifact,
  SandboxExecuteResponse,
  SchemaFormat,
} from '../types';

interface Props {
  schemaText: string;
  schemaFormat: SchemaFormat;
  selectedDbs: DatabaseId[];
  customIntent: string;
  rowsPerTable: number;
  sourceName: string;
  llmConfig: LLMConfig;
  savedRunId?: string | null;
  parsedSchema: ParsedSchema;
  artifacts: QueryArtifact[];
  implementationFiles: ImplementationFile[];
  onQueryExecuted?: () => void;
}

export const ImplementationStudioView: React.FC<Props> = ({
  schemaText,
  schemaFormat,
  selectedDbs,
  customIntent,
  rowsPerTable,
  sourceName,
  llmConfig,
  savedRunId,
  parsedSchema,
  artifacts,
  implementationFiles,
  onQueryExecuted,
}) => {
  const firstTable = parsedSchema.tables[0]?.name || 'users';
  const defaultQuery = useMemo(() => {
    if (parsedSchema.relations.length > 0) {
      const r = parsedSchema.relations[0];
      return `SELECT t.*, COUNT(s.${r.source_column}) AS linked_count\nFROM ${r.target_table} AS t\nLEFT JOIN ${r.source_table} AS s ON s.${r.source_column} = t.${r.target_column}\nGROUP BY t.${r.target_column}\nLIMIT 25;`;
    }
    return `SELECT * FROM ${firstTable} LIMIT 25;`;
  }, [parsedSchema, firstTable]);

  const [querySql, setQuerySql] = useState(defaultQuery);
  const [running, setRunning] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const [sandboxRes, setSandboxRes] = useState<SandboxExecuteResponse | null>(null);
  const [sandboxErr, setSandboxErr] = useState<string | null>(null);
  const [selectedFileIdx, setSelectedFileIdx] = useState(0);
  const [copiedFile, setCopiedFile] = useState<string | null>(null);

  const quickQueries = useMemo(() => {
    const list: { label: string; sql: string }[] = parsedSchema.tables.slice(0, 4).map((t) => ({
      label: `SELECT ${t.name}`,
      sql: `SELECT * FROM ${t.name} LIMIT 15;`,
    }));
    if (parsedSchema.relations.length > 0) {
      const r = parsedSchema.relations[0];
      list.unshift({
        label: `JOIN ${r.target_table} + ${r.source_table}`,
        sql: `SELECT t.*, COUNT(s.${r.source_column}) AS linked_count\nFROM ${r.target_table} AS t\nLEFT JOIN ${r.source_column ? r.source_table : firstTable} AS s ON s.${r.source_column} = t.${r.target_column}\nGROUP BY t.${r.target_column}\nLIMIT 25;`,
      });
    }
    return list;
  }, [parsedSchema, firstTable]);

  const handleRunSandbox = async (sqlOverride?: string) => {
    const targetSql = sqlOverride ?? querySql;
    setRunning(true);
    setSandboxErr(null);
    try {
      const res = await executeSandboxQuery({
        schema_text: schemaText,
        schema_format: schemaFormat,
        query_sql: targetSql,
        rows_per_table: rowsPerTable,
        run_id: savedRunId,
      });
      setSandboxRes(res);
      onQueryExecuted?.();
    } catch (err: any) {
      setSandboxErr(err?.message || 'Sandbox execution failed');
    } finally {
      setRunning(false);
    }
  };

  const handleDownloadZip = async () => {
    setDownloading(true);
    try {
      await downloadProjectBundleZip({
        schema_text: schemaText,
        schema_format: schemaFormat,
        selected_databases: selectedDbs,
        custom_query_intent: customIntent,
        rows_per_table: rowsPerTable,
        source_name: sourceName,
        llm: llmConfig,
      });
    } finally {
      setDownloading(false);
    }
  };

  const activeImpl = implementationFiles[Math.min(selectedFileIdx, Math.max(0, implementationFiles.length - 1))];

  return (
    <div className="flex flex-col gap-5">
      {/* Live SQL Execution Sandbox */}
      <div className="rounded-xl border border-emerald-500/30 bg-slate-900/70 p-4 flex flex-col gap-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Terminal className="h-4 w-4 text-emerald-400" />
            <h3 className="text-sm font-bold text-white">
              Live SQL Sandbox (Real Execution on Seeded Tables)
            </h3>
          </div>
          <button
            onClick={() => handleRunSandbox()}
            disabled={running}
            className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 disabled:opacity-60 px-4 py-1.5 text-xs font-semibold text-white cursor-pointer"
          >
            <Play className="h-3.5 w-3.5" />
            {running ? 'Executing...' : 'Execute Live SQL'}
          </button>
        </div>

        <div className="flex flex-wrap gap-1.5">
          {quickQueries.map((q) => (
            <button
              key={q.label}
              onClick={() => {
                setQuerySql(q.sql);
                handleRunSandbox(q.sql);
              }}
              className="rounded-md border border-slate-700 bg-slate-950 px-2.5 py-1 text-[11px] font-mono text-sky-300 hover:border-emerald-500 cursor-pointer"
            >
              {q.label}
            </button>
          ))}
        </div>

        <textarea
          value={querySql}
          onChange={(e) => setQuerySql(e.target.value)}
          rows={4}
          spellCheck={false}
          className="w-full rounded-xl border border-slate-800 bg-slate-950 p-3 font-mono text-xs text-emerald-200 focus:border-emerald-500 focus:outline-none"
        />

        {sandboxErr && (
          <div className="flex items-center gap-2 rounded-lg border border-rose-500/40 bg-rose-950/40 p-3 text-xs text-rose-200">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{sandboxErr}</span>
          </div>
        )}

        {sandboxRes && (
          <div className="flex flex-col gap-3">
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-300 bg-slate-950/80 rounded-lg px-3 py-2 border border-slate-800">
              <span>
                Returned <strong className="text-emerald-400">{sandboxRes.rows_returned}</strong> row(s) in{' '}
                <strong className="text-sky-400">{sandboxRes.duration_ms} ms</strong>
              </span>
              {sandboxRes.explain_plan.length > 0 && (
                <span className="inline-flex items-center gap-1 font-mono text-[11px] text-amber-300">
                  <Cpu className="h-3.5 w-3.5" /> Plan: {sandboxRes.explain_plan.join(' | ')}
                </span>
              )}
            </div>

            {sandboxRes.columns.length > 0 && (
              <div className="overflow-x-auto rounded-xl border border-slate-800 bg-slate-950 max-h-64">
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-900 text-slate-300 border-b border-slate-800 sticky top-0">
                    <tr>
                      {sandboxRes.columns.map((c) => (
                        <th key={c} className="px-3 py-2 font-mono text-[11px] font-semibold">
                          {c}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/70">
                    {sandboxRes.rows.map((row, idx) => (
                      <tr key={idx} className="hover:bg-slate-900/50">
                        {sandboxRes.columns.map((c) => (
                          <td key={c} className="px-3 py-1.5 font-mono text-[11px] text-slate-200 max-w-[240px] truncate">
                            {String(row[c] ?? 'NULL')}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Production Implementation Code & ZIP Bundle */}
      <div className="rounded-xl border border-indigo-500/30 bg-slate-900/70 p-4 flex flex-col gap-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Package className="h-4 w-4 text-indigo-400" />
            <div>
              <h3 className="text-sm font-bold text-white">
                Production Implementation & Deployment Code
              </h3>
              <p className="text-[11px] text-slate-400">
                Auto-generated Docker Compose, SQLAlchemy 2.0 ORM, Prisma Schema, CDC Pipeline & all {artifacts.length} DB scripts
              </p>
            </div>
          </div>

          <button
            onClick={handleDownloadZip}
            disabled={downloading}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-60 px-4 py-2 text-xs font-semibold text-white cursor-pointer"
          >
            <Download className="h-3.5 w-3.5" />
            {downloading ? 'Packaging ZIP...' : 'Download Full Project Bundle (.zip)'}
          </button>
        </div>

        <div className="flex flex-wrap gap-1.5">
          {implementationFiles.map((file, idx) => (
            <button
              key={file.filename}
              onClick={() => setSelectedFileIdx(idx)}
              className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-semibold transition cursor-pointer ${
                idx === selectedFileIdx
                  ? 'border-indigo-500 bg-indigo-500/20 text-white'
                  : 'border-slate-800 bg-slate-950 text-slate-300 hover:border-slate-700'
              }`}
            >
              <FileCode2 className="h-3.5 w-3.5 text-sky-400" />
              {file.filename}
            </button>
          ))}
        </div>

        {activeImpl && (
          <div className="rounded-xl border border-slate-800 bg-slate-950 overflow-hidden">
            <div className="flex items-center justify-between border-b border-slate-800 bg-slate-900/90 px-4 py-2">
              <span className="text-[11px] text-slate-300">{activeImpl.description}</span>
              <button
                onClick={() => {
                  navigator.clipboard.writeText(activeImpl.content);
                  setCopiedFile(activeImpl.filename);
                  setTimeout(() => setCopiedFile(null), 1500);
                }}
                className="inline-flex items-center gap-1 rounded border border-slate-700 bg-slate-800 px-2.5 py-1 text-[11px] text-slate-200 hover:bg-slate-700 cursor-pointer"
              >
                {copiedFile === activeImpl.filename ? (
                  <Check className="h-3 w-3 text-emerald-400" />
                ) : (
                  <Copy className="h-3 w-3" />
                )}
                Copy
              </button>
            </div>
            <pre className="max-h-96 overflow-auto p-4 font-mono text-xs text-sky-100 leading-relaxed">
              {activeImpl.content}
            </pre>
          </div>
        )}
      </div>
    </div>
  );
};
