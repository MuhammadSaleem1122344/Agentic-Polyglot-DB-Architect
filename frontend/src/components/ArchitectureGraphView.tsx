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
import { AlertTriangle, CheckCircle2, Database, GitBranch, Layers, Server } from 'lucide-react';
import { ArchitectureDesign } from '../types';

function ArchitectureNode({ data }: NodeProps) {
  const title = String(data.title || '');
  const subtitle = String(data.subtitle || '');
  const badge = String(data.badge || '');
  const color = String(data.color || '#6366f1');
  const tables = (data.tables as string[]) || [];
  const kind = String(data.kind || 'database');

  return (
    <div
      className="w-60 rounded-xl border bg-slate-900/95 p-3 shadow-lg"
      style={{ borderColor: color }}
    >
      <Handle type="target" position={Position.Left} className="!w-2.5 !h-2.5" style={{ background: color }} />
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-center gap-2">
          <div
            className="rounded-lg p-1.5"
            style={{ backgroundColor: `${color}22`, color }}
          >
            {kind === 'gateway' || kind === 'service' ? (
              <Server className="h-4 w-4" />
            ) : kind === 'bus' ? (
              <GitBranch className="h-4 w-4" />
            ) : (
              <Database className="h-4 w-4" />
            )}
          </div>
          <div>
            <div className="text-xs font-bold text-white">{title}</div>
            <div className="text-[10px] text-slate-400 leading-tight">{subtitle}</div>
          </div>
        </div>
      </div>

      <div className="mt-2 flex items-center justify-between">
        <span
          className="rounded-md px-1.5 py-0.5 text-[10px] font-medium"
          style={{ backgroundColor: `${color}22`, color }}
        >
          {badge}
        </span>
        {tables.length > 0 && (
          <span className="text-[10px] text-slate-400">{tables.length} entities</span>
        )}
      </div>

      {tables.length > 0 && (
        <div className="mt-2 flex flex-wrap gap-1">
          {tables.slice(0, 5).map((t) => (
            <span
              key={t}
              className="rounded bg-slate-950 px-1.5 py-0.5 font-mono text-[10px] text-slate-300 border border-slate-800"
            >
              {t}
            </span>
          ))}
          {tables.length > 5 && (
            <span className="text-[10px] text-slate-400">+{tables.length - 5}</span>
          )}
        </div>
      )}
      <Handle type="source" position={Position.Right} className="!w-2.5 !h-2.5" style={{ background: color }} />
    </div>
  );
}

const nodeTypes = { archNode: ArchitectureNode };

interface Props {
  architecture: ArchitectureDesign;
}

export const ArchitectureGraphView: React.FC<Props> = ({ architecture }) => {
  const styledEdges = useMemo(() => {
    return (architecture.edges || []).map((e) => ({
      ...e,
      style: { stroke: e.animated ? '#818cf8' : '#475569', strokeWidth: 2 },
      labelStyle: { fill: '#e2e8f0', fontSize: 10, fontWeight: 500 },
      labelBgStyle: { fill: '#0f172a', fillOpacity: 0.9 },
    }));
  }, [architecture.edges]);

  return (
    <div className="flex flex-col gap-4">
      <div className="rounded-xl border border-indigo-500/30 bg-gradient-to-r from-indigo-950/60 via-slate-900 to-slate-900 p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Layers className="h-5 w-5 text-indigo-400" />
            <h3 className="text-sm font-bold text-white">{architecture.pattern_name}</h3>
          </div>
          <span className="rounded-full bg-indigo-500/20 px-3 py-0.5 text-xs font-semibold text-indigo-300 border border-indigo-500/30">
            {architecture.complexity_tier}
          </span>
        </div>
        <p className="mt-1.5 text-xs text-slate-300">{architecture.summary}</p>
      </div>

      <div className="h-[440px] w-full rounded-xl border border-slate-800 bg-slate-950 overflow-hidden">
        <ReactFlow
          nodes={architecture.nodes || []}
          edges={styledEdges}
          nodeTypes={nodeTypes}
          fitView
          fitViewOptions={{ padding: 0.2 }}
        >
          <Background color="#1e293b" gap={20} />
          <Controls />
          <MiniMap nodeColor="#818cf8" maskColor="rgba(2, 6, 23, 0.75)" />
        </ReactFlow>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
          <h4 className="text-xs font-semibold uppercase tracking-wider text-sky-400 mb-2">
            Data Flow Narrative
          </h4>
          <ul className="space-y-2 text-xs text-slate-300">
            {architecture.data_flow_narrative.map((item, i) => (
              <li key={i} className="flex items-start gap-2">
                <span className="mt-1 h-1.5 w-1.5 rounded-full bg-sky-400 shrink-0" />
                <span>{item}</span>
              </li>
            ))}
          </ul>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
          <h4 className="text-xs font-semibold uppercase tracking-wider text-emerald-400 mb-2">
            Architect Recommendations
          </h4>
          <ul className="space-y-2 text-xs text-slate-300">
            {architecture.recommendations.map((item, i) => (
              <li key={i} className="flex items-start gap-2">
                <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400 mt-0.5 shrink-0" />
                <span>{item}</span>
              </li>
            ))}
          </ul>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
          <h4 className="text-xs font-semibold uppercase tracking-wider text-amber-400 mb-2">
            Key Tradeoffs
          </h4>
          <ul className="space-y-2 text-xs text-slate-300">
            {architecture.tradeoffs.map((item, i) => (
              <li key={i} className="flex items-start gap-2">
                <AlertTriangle className="h-3.5 w-3.5 text-amber-400 mt-0.5 shrink-0" />
                <span>{item}</span>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
};
