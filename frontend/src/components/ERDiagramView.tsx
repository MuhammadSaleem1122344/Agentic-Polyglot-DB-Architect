import React, { useMemo } from 'react';
import {
  Background,
  Controls,
  Handle,
  MiniMap,
  NodeProps,
  Position,
  ReactFlow,
} from '@xyflow/react';
import { KeyRound, Link2, Table2 } from 'lucide-react';
import { ColumnDef, ParsedSchema } from '../types';

function ERTableNode({ data }: NodeProps) {
  const tableName = String(data.tableName || '');
  const workload = String(data.workloadPattern || 'transactional');
  const store = String(data.recommendedStore || 'postgresql');
  const columns = (data.columns as ColumnDef[]) || [];

  return (
    <div className="min-w-[250px] max-w-[290px] rounded-xl border border-slate-700 bg-slate-900 shadow-xl overflow-hidden">
      <Handle type="target" position={Position.Left} className="!bg-sky-400 !w-2.5 !h-2.5" />
      <div className="flex items-center justify-between gap-2 bg-gradient-to-r from-indigo-600/30 to-sky-600/20 px-3 py-2 border-b border-slate-700">
        <div className="flex items-center gap-1.5 font-semibold text-xs text-white">
          <Table2 className="h-3.5 w-3.5 text-sky-400" />
          <span>{tableName}</span>
        </div>
        <span className="rounded bg-slate-950/80 px-1.5 py-0.5 text-[10px] font-mono text-sky-300 border border-slate-700">
          {store}
        </span>
      </div>

      <div className="divide-y divide-slate-800/80 bg-slate-950/70">
        {columns.map((col) => (
          <div key={col.name} className="flex items-center justify-between gap-2 px-3 py-1.5 text-[11px]">
            <div className="flex items-center gap-1.5 min-w-0">
              {col.is_pk ? (
                <KeyRound className="h-3 w-3 text-amber-400 shrink-0" />
              ) : col.is_fk ? (
                <Link2 className="h-3 w-3 text-emerald-400 shrink-0" />
              ) : (
                <span className="w-3 inline-block shrink-0" />
              )}
              <span className={`truncate ${col.is_pk ? 'font-semibold text-amber-200' : 'text-slate-200'}`}>
                {col.name}
              </span>
            </div>
            <div className="flex items-center gap-1 shrink-0">
              {col.is_pk && (
                <span className="rounded bg-amber-500/15 px-1 text-[9px] font-bold text-amber-300">PK</span>
              )}
              {col.is_fk && (
                <span className="rounded bg-emerald-500/15 px-1 text-[9px] font-bold text-emerald-300">FK</span>
              )}
              <span className="font-mono text-[10px] text-slate-400">{col.canonical_type}</span>
            </div>
          </div>
        ))}
      </div>

      <div className="bg-slate-900/90 px-3 py-1 text-[10px] text-slate-400 border-t border-slate-800 flex justify-between">
        <span>Workload: {workload}</span>
        <span>{columns.length} cols</span>
      </div>
      <Handle type="source" position={Position.Right} className="!bg-emerald-400 !w-2.5 !h-2.5" />
    </div>
  );
}

const nodeTypes = { erTableNode: ERTableNode };

interface Props {
  erGraph: { nodes: any[]; edges: any[] };
  parsedSchema: ParsedSchema;
}

export const ERDiagramView: React.FC<Props> = ({ erGraph, parsedSchema }) => {
  const styledEdges = useMemo(() => {
    return (erGraph.edges || []).map((e) => ({
      ...e,
      style: { stroke: '#38bdf8', strokeWidth: 2 },
      labelStyle: { fill: '#e0f2fe', fontSize: 10, fontWeight: 600 },
      labelBgStyle: { fill: '#0f172a', fillOpacity: 0.92 },
    }));
  }, [erGraph.edges]);

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-800 bg-slate-900/70 px-4 py-2.5">
        <div className="text-xs text-slate-300">
          <span className="font-semibold text-white">Auto-Generated ER Diagram</span> —{' '}
          {parsedSchema.tables.length} Entities • {parsedSchema.relations.length} Foreign-Key Relationships
        </div>
        <div className="flex items-center gap-3 text-[11px] text-slate-400">
          <span className="inline-flex items-center gap-1">
            <KeyRound className="h-3 w-3 text-amber-400" /> Primary Key
          </span>
          <span className="inline-flex items-center gap-1">
            <Link2 className="h-3 w-3 text-emerald-400" /> Foreign Key
          </span>
        </div>
      </div>

      <div className="h-[540px] w-full rounded-xl border border-slate-800 bg-slate-950 overflow-hidden">
        <ReactFlow
          nodes={erGraph.nodes || []}
          edges={styledEdges}
          nodeTypes={nodeTypes}
          fitView
          fitViewOptions={{ padding: 0.2 }}
        >
          <Background color="#1e293b" gap={22} />
          <Controls />
          <MiniMap nodeColor="#38bdf8" maskColor="rgba(2, 6, 23, 0.75)" />
        </ReactFlow>
      </div>
    </div>
  );
};
