import React, { useState } from 'react';
import { CheckCircle2, Copy, Check, Database, Sparkles, Terminal } from 'lucide-react';
import { QueryArtifact } from '../types';

interface Props {
  artifacts: QueryArtifact[];
}

export const QueryExplorerView: React.FC<Props> = ({ artifacts }) => {
  const [selectedIdx, setSelectedIdx] = useState(0);
  const [copiedId, setCopiedId] = useState<string | null>(null);

  const active = artifacts[Math.min(selectedIdx, Math.max(0, artifacts.length - 1))];

  const handleCopy = (id: string, text: string) => {
    navigator.clipboard.writeText(text);
    setCopiedId(id);
    setTimeout(() => setCopiedId(null), 1500);
  };

  if (!active) {
    return (
      <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-8 text-center text-sm text-slate-400">
        Select at least one database and run the Agentic Pipeline to generate queries.
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-4">
      {/* Database Tabs */}
      <div className="flex flex-wrap gap-2">
        {artifacts.map((art, idx) => (
          <button
            key={art.db_id}
            onClick={() => setSelectedIdx(idx)}
            className={`flex items-center gap-2 rounded-lg border px-3.5 py-2 text-xs font-semibold transition ${
              idx === selectedIdx
                ? 'border-indigo-500 bg-indigo-500/20 text-white shadow-sm'
                : 'border-slate-800 bg-slate-900/70 text-slate-300 hover:border-slate-700'
            }`}
          >
            <Database className="h-3.5 w-3.5 text-indigo-400" />
            <span>{art.db_name}</span>
            <span className="rounded bg-slate-950/80 px-1.5 py-0.5 text-[10px] text-slate-400">
              {art.crud_queries.length + art.analytics_queries.length} queries
            </span>
          </button>
        ))}
      </div>

      {/* Validation & Assigned Tables Banner */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-800 bg-slate-900/70 px-4 py-3">
        <div className="flex items-center gap-2 text-xs">
          <CheckCircle2 className={`h-4 w-4 ${active.validated ? 'text-emerald-400' : 'text-amber-400'}`} />
          <span className="font-semibold text-white">{active.db_name}</span>
          <span className="text-slate-500">•</span>
          <span className="text-emerald-300">{active.validation_note}</span>
        </div>
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="text-[11px] text-slate-400">Owned/Mirrored Entities:</span>
          {active.assigned_tables.map((t) => (
            <span
              key={t}
              className="rounded bg-slate-950 px-2 py-0.5 font-mono text-[11px] text-sky-300 border border-slate-800"
            >
              {t}
            </span>
          ))}
        </div>
      </div>

      {/* DDL Section */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/60 overflow-hidden">
        <div className="flex items-center justify-between border-b border-slate-800 bg-slate-900 px-4 py-2.5">
          <div className="flex items-center gap-2 text-xs font-semibold text-white">
            <Terminal className="h-4 w-4 text-sky-400" />
            <span>Schema & DDL Blueprint ({active.db_name})</span>
          </div>
          <button
            onClick={() => handleCopy(`ddl_${active.db_id}`, active.ddl_script)}
            className="inline-flex items-center gap-1 rounded-md border border-slate-700 bg-slate-800 px-2.5 py-1 text-[11px] text-slate-200 hover:bg-slate-700"
          >
            {copiedId === `ddl_${active.db_id}` ? <Check className="h-3 w-3 text-emerald-400" /> : <Copy className="h-3 w-3" />}
            Copy DDL
          </button>
        </div>
        <pre className="max-h-72 overflow-auto bg-slate-950 p-4 font-mono text-xs text-sky-100 leading-relaxed">
          {active.ddl_script}
        </pre>
      </div>

      {/* Auto-Generated Bulk Seed / Insert Data Queries */}
      {active.seed_query && (
        <div className="rounded-xl border border-emerald-500/30 bg-slate-900/60 overflow-hidden">
          <div className="flex items-center justify-between border-b border-slate-800 bg-slate-900 px-4 py-2.5">
            <div className="flex items-center gap-2 text-xs font-semibold text-emerald-300">
              <Sparkles className="h-4 w-4 text-emerald-400" />
              <span>Auto-Generated Bulk Seed / Insert Data ({active.db_name})</span>
            </div>
            <button
              onClick={() => handleCopy(`seed_${active.db_id}`, active.seed_query)}
              className="inline-flex items-center gap-1 rounded-md border border-slate-700 bg-slate-800 px-2.5 py-1 text-[11px] text-slate-200 hover:bg-slate-700 cursor-pointer"
            >
              {copiedId === `seed_${active.db_id}` ? <Check className="h-3 w-3 text-emerald-400" /> : <Copy className="h-3 w-3" />}
              Copy Seed Queries
            </button>
          </div>
          <pre className="max-h-72 overflow-auto bg-slate-950 p-4 font-mono text-xs text-emerald-200 leading-relaxed">
            {active.seed_query}
          </pre>
        </div>
      )}

      {/* CRUD + Analytics Queries Grid */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
        <div className="space-y-3">
          <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
            CRUD & Operational Queries
          </h4>
          {active.crud_queries.map((q, i) => {
            const cid = `crud_${active.db_id}_${i}`;
            return (
              <div key={cid} className="rounded-xl border border-slate-800 bg-slate-900/60 overflow-hidden">
                <div className="flex items-center justify-between border-b border-slate-800 px-3.5 py-2">
                  <div className="flex items-center gap-2">
                    <span className="rounded bg-indigo-500/20 px-1.5 py-0.5 font-mono text-[10px] font-bold text-indigo-300">
                      {q.type}
                    </span>
                    <span className="text-xs font-medium text-slate-100">{q.title}</span>
                  </div>
                  <button
                    onClick={() => handleCopy(cid, q.query)}
                    className="text-slate-400 hover:text-white"
                    title="Copy query"
                  >
                    {copiedId === cid ? <Check className="h-3.5 w-3.5 text-emerald-400" /> : <Copy className="h-3.5 w-3.5" />}
                  </button>
                </div>
                <pre className="overflow-x-auto bg-slate-950 p-3 font-mono text-xs text-emerald-200">
                  {q.query}
                </pre>
              </div>
            );
          })}
        </div>

        <div className="space-y-3">
          <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
            Analytics, Joins & Intent Queries
          </h4>
          {active.analytics_queries.map((q, i) => {
            const cid = `ana_${active.db_id}_${i}`;
            return (
              <div key={cid} className="rounded-xl border border-slate-800 bg-slate-900/60 overflow-hidden">
                <div className="flex items-center justify-between border-b border-slate-800 px-3.5 py-2">
                  <div className="flex items-center gap-2">
                    <span className="rounded bg-amber-500/20 px-1.5 py-0.5 font-mono text-[10px] font-bold text-amber-300">
                      {q.type}
                    </span>
                    <span className="text-xs font-medium text-slate-100">{q.title}</span>
                  </div>
                  <button
                    onClick={() => handleCopy(cid, q.query)}
                    className="text-slate-400 hover:text-white"
                    title="Copy query"
                  >
                    {copiedId === cid ? <Check className="h-3.5 w-3.5 text-emerald-400" /> : <Copy className="h-3.5 w-3.5" />}
                  </button>
                </div>
                <pre className="overflow-x-auto bg-slate-950 p-3 font-mono text-xs text-amber-100">
                  {q.query}
                </pre>
              </div>
            );
          })}

          {active.index_recommendations.length > 0 && (
            <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-3.5">
              <div className="flex items-center gap-1.5 text-xs font-semibold text-fuchsia-300 mb-2">
                <Sparkles className="h-3.5 w-3.5" /> Recommended Indexes
              </div>
              <div className="space-y-1.5">
                {active.index_recommendations.map((idxSql, idx) => (
                  <pre key={idx} className="overflow-x-auto rounded bg-slate-950 px-2.5 py-1.5 font-mono text-[11px] text-fuchsia-200 border border-slate-800">
                    {idxSql}
                  </pre>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
