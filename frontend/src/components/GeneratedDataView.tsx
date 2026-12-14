import React, { useState } from 'react';
import { Bot, Download, Table2, Wrench, CheckCircle2, Sparkles } from 'lucide-react';
import { CrewAgentTrace, QueryArtifact } from '../types';

interface Props {
  generatedData: Record<string, Record<string, unknown>[]>;
  uploadedSeedRows: Record<string, Record<string, unknown>[]>;
  crewTrace: CrewAgentTrace[];
  artifacts: QueryArtifact[];
}

export const GeneratedDataView: React.FC<Props> = ({
  generatedData,
  uploadedSeedRows,
  crewTrace,
  artifacts,
}) => {
  const tableNames = Object.keys(generatedData);
  const [activeTable, setActiveTable] = useState<string>(tableNames[0] || '');
  const currentTable = tableNames.includes(activeTable) ? activeTable : tableNames[0] || '';
  const rows = generatedData[currentTable] || [];
  const uploadedRows = uploadedSeedRows[currentTable] || [];
  const columns = rows.length > 0 ? Object.keys(rows[0]) : [];

  const downloadJson = () => {
    const blob = new Blob([JSON.stringify(generatedData, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'generated_synthetic_dataset.json';
    a.click();
    URL.revokeObjectURL(url);
  };

  const downloadSqlSeeds = () => {
    const sqlArt = artifacts.find((a) => a.db_id === 'postgresql' || a.db_id === 'mysql' || a.db_id === 'sqlite') || artifacts[0];
    if (!sqlArt) return;
    const content = `${sqlArt.ddl_script}\n\n-- Auto-Generated Seed Data\n${sqlArt.seed_query}`;
    const blob = new Blob([content], { type: 'text/sql' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${sqlArt.db_id}_schema_and_seed.sql`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="flex flex-col gap-5">
      {/* CrewAI Multi-Agent & Tools Panel */}
      <div className="rounded-xl border border-indigo-500/30 bg-gradient-to-r from-indigo-950/50 via-slate-900 to-slate-900 p-4">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
          <div className="flex items-center gap-2">
            <Bot className="h-5 w-5 text-indigo-400" />
            <h3 className="text-sm font-bold text-white">CrewAI Multi-Agent & Specialized Tools Trace</h3>
          </div>
          <span className="rounded-full bg-emerald-500/15 px-3 py-0.5 text-[11px] font-semibold text-emerald-300 border border-emerald-500/30">
            {crewTrace.length} CrewAI Agents Executed
          </span>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          {crewTrace.map((c, idx) => (
            <div key={idx} className="rounded-xl border border-slate-800 bg-slate-950/80 p-3 flex flex-col gap-2">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="text-xs font-bold text-white">{c.agent_role}</div>
                  <div className="text-[11px] text-indigo-300">{c.task_name}</div>
                </div>
                <CheckCircle2 className="h-4 w-4 text-emerald-400 shrink-0" />
              </div>

              <div className="flex flex-wrap gap-1">
                {c.tools_used.map((tool) => (
                  <span
                    key={tool}
                    className="inline-flex items-center gap-1 rounded bg-sky-500/15 px-1.5 py-0.5 font-mono text-[10px] text-sky-300 border border-sky-500/25"
                  >
                    <Wrench className="h-2.5 w-2.5" /> {tool}
                  </span>
                ))}
              </div>

              <p className="text-[11px] text-slate-400 line-clamp-3 font-mono bg-slate-900/80 p-2 rounded border border-slate-800">
                {c.output_summary}
              </p>

              <div className="mt-auto text-right text-[10px] font-mono text-emerald-400">
                {c.duration_ms.toFixed(2)} ms
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Synthetic Data Explorer */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4 flex flex-col gap-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-amber-400" />
            <h4 className="text-sm font-bold text-white">
              Auto-Generated Synthetic Data (FK-Consistent Across Tables)
            </h4>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={downloadJson}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700 cursor-pointer"
            >
              <Download className="h-3.5 w-3.5 text-sky-400" />
              Download JSON
            </button>
            <button
              onClick={downloadSqlSeeds}
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 px-3 py-1.5 text-xs font-semibold text-white cursor-pointer"
            >
              <Download className="h-3.5 w-3.5" />
              Download .SQL Seed File
            </button>
          </div>
        </div>

        {/* Table Selector Tabs */}
        <div className="flex flex-wrap gap-1.5">
          {tableNames.map((tname) => (
            <button
              key={tname}
              onClick={() => setActiveTable(tname)}
              className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-semibold transition cursor-pointer ${
                currentTable === tname
                  ? 'border-amber-500 bg-amber-500/20 text-amber-200'
                  : 'border-slate-800 bg-slate-950 text-slate-300 hover:border-slate-700'
              }`}
            >
              <Table2 className="h-3.5 w-3.5" />
              {tname}
              <span className="rounded bg-slate-900 px-1.5 text-[10px] text-slate-400">
                {(generatedData[tname] || []).length}
              </span>
            </button>
          ))}
        </div>

        {/* Data Table */}
        {columns.length > 0 ? (
          <div className="overflow-x-auto rounded-xl border border-slate-800 bg-slate-950">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-900 text-slate-300 border-b border-slate-800">
                <tr>
                  <th className="px-3 py-2 font-mono text-[11px] text-slate-500">#</th>
                  {columns.map((col) => (
                    <th key={col} className="px-3 py-2 font-mono text-[11px] font-semibold">
                      {col}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {rows.map((row, rIdx) => (
                  <tr key={rIdx} className="hover:bg-slate-900/50">
                    <td className="px-3 py-2 font-mono text-[11px] text-slate-500">{rIdx + 1}</td>
                    {columns.map((col) => {
                      const val = row[col];
                      const display =
                        typeof val === 'object' && val !== null ? JSON.stringify(val) : String(val ?? 'NULL');
                      return (
                        <td key={col} className="px-3 py-2 font-mono text-[11px] text-slate-200 max-w-[240px] truncate" title={display}>
                          {display}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="text-xs text-slate-400 p-4">No synthetic rows generated.</div>
        )}

        {uploadedRows.length > 0 && (
          <div className="rounded-lg border border-emerald-500/30 bg-emerald-950/20 p-3 text-xs text-emerald-200">
            Detected <strong>{uploadedRows.length}</strong> pre-existing INSERT row(s) inside your uploaded SQL for table <code>{currentTable}</code>.
          </div>
        )}
      </div>
    </div>
  );
};
