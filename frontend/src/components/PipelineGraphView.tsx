import React, { useMemo, useState } from 'react';
import {
  Background,
  Controls,
  Handle,
  MiniMap,
  NodeProps,
  Position,
  ReactFlow,
} from '@xyflow/react';
import { Activity, CheckCircle2, Clock, RefreshCw, Cpu } from 'lucide-react';
import { PipelineStepLog } from '../types';

function PipelineAgentNode({ data }: NodeProps) {
  const status = (data.status as string) || 'completed';
  const durationMs = Number(data.durationMs || 0);
  const title = String(data.title || '');
  const subtitle = String(data.subtitle || '');
  const summary = String(data.summary || '');

  const borderClass =
    status === 'running'
      ? 'border-amber-400 shadow-amber-500/20 shadow-lg ring-2 ring-amber-400/30'
      : status === 'retried'
      ? 'border-fuchsia-400 shadow-fuchsia-500/20 shadow-md'
      : 'border-emerald-500/70 shadow-emerald-500/10 shadow-md';

  return (
    <div className={`w-64 rounded-xl border bg-slate-900/95 p-3.5 text-left transition-all ${borderClass}`}>
      <Handle type="target" position={Position.Left} className="!bg-indigo-400 !w-2.5 !h-2.5" />
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-center gap-2">
          <div className="rounded-lg bg-indigo-500/15 p-1.5 text-indigo-400">
            <Cpu className="h-4 w-4" />
          </div>
          <div>
            <div className="text-xs font-semibold text-slate-100">{title}</div>
            <div className="text-[11px] text-slate-400">{subtitle}</div>
          </div>
        </div>
        {status === 'running' ? (
          <RefreshCw className="h-4 w-4 animate-spin text-amber-400 shrink-0" />
        ) : (
          <CheckCircle2 className="h-4 w-4 text-emerald-400 shrink-0" />
        )}
      </div>

      {summary && (
        <p className="mt-2.5 line-clamp-2 rounded-md bg-slate-950/80 px-2.5 py-1.5 text-[11px] text-slate-300 border border-slate-800">
          {summary}
        </p>
      )}

      <div className="mt-2.5 flex items-center justify-between text-[10px] text-slate-400">
        <span className="inline-flex items-center gap-1 uppercase tracking-wider font-medium text-emerald-300">
          <Activity className="h-3 w-3" /> {status}
        </span>
        <span className="inline-flex items-center gap-1 font-mono text-slate-300">
          <Clock className="h-3 w-3" /> {durationMs.toFixed(1)} ms
        </span>
      </div>
      <Handle type="source" position={Position.Right} className="!bg-emerald-400 !w-2.5 !h-2.5" />
    </div>
  );
}

const nodeTypes = { pipelineNode: PipelineAgentNode };

interface Props {
  graph: { nodes: any[]; edges: any[] };
  logs: PipelineStepLog[];
  activeNode: string | null;
  engineMode: string;
}

export const PipelineGraphView: React.FC<Props> = ({ graph, logs, activeNode, engineMode }) => {
  const [selectedLog, setSelectedLog] = useState<PipelineStepLog | null>(null);

  const enrichedNodes = useMemo(() => {
    return (graph.nodes || []).map((n) => {
      const nid = n.data?.nodeId;
      const isRunning = activeNode === nid;
      return {
        ...n,
        data: {
          ...n.data,
          status: isRunning ? 'running' : n.data?.status || 'completed',
        },
      };
    });
  }, [graph.nodes, activeNode]);

  const styledEdges = useMemo(() => {
    return (graph.edges || []).map((e) => {
      const isRetry = e.data?.isRetryEdge;
      return {
        ...e,
        style: {
          stroke: isRetry ? '#d946ef' : '#6366f1',
          strokeWidth: isRetry ? 1.5 : 2,
          strokeDasharray: isRetry ? '5 5' : undefined,
        },
        labelStyle: { fill: '#cbd5e1', fontSize: 10, fontWeight: 500 },
        labelBgStyle: { fill: '#0f172a', fillOpacity: 0.9 },
      };
    });
  }, [graph.edges]);

  return (
    <div className="flex flex-col gap-4 h-full">
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-800 bg-slate-900/70 px-4 py-2.5">
        <div className="flex items-center gap-2 text-xs text-slate-300">
          <span className="h-2 w-2 rounded-full bg-emerald-400" />
          <span className="font-semibold text-white">LangGraph Agentic Pipeline</span>
          <span className="text-slate-500">•</span>
          <span className="rounded-md bg-indigo-500/15 px-2 py-0.5 text-[11px] font-medium text-indigo-300 border border-indigo-500/30">
            {engineMode}
          </span>
        </div>
        <div className="text-[11px] text-slate-400">
          Click any node or log step below to inspect agent state output
        </div>
      </div>

      <div className="h-[390px] w-full rounded-xl border border-slate-800 bg-slate-950 overflow-hidden">
        <ReactFlow
          nodes={enrichedNodes}
          edges={styledEdges}
          nodeTypes={nodeTypes}
          fitView
          fitViewOptions={{ padding: 0.2 }}
          onNodeClick={(_, node) => {
            const found = logs.find((l) => l.node_id === node.data?.nodeId);
            if (found) setSelectedLog(found);
          }}
        >
          <Background color="#1e293b" gap={20} />
          <Controls />
          <MiniMap nodeColor="#6366f1" maskColor="rgba(2, 6, 23, 0.75)" />
        </ReactFlow>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-3.5">
          <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2.5">
            Execution Trace ({logs.length} steps)
          </h4>
          <div className="space-y-2 max-h-52 overflow-y-auto pr-1">
            {logs.map((log) => (
              <button
                key={log.node_id}
                onClick={() => setSelectedLog(log)}
                className={`w-full text-left rounded-lg border px-3 py-2 transition ${
                  selectedLog?.node_id === log.node_id
                    ? 'border-indigo-500 bg-indigo-500/10'
                    : 'border-slate-800 bg-slate-950/60 hover:border-slate-700'
                }`}
              >
                <div className="flex items-center justify-between text-xs">
                  <span className="font-semibold text-slate-100">{log.label}</span>
                  <span className="font-mono text-[11px] text-emerald-400">{log.duration_ms.toFixed(1)} ms</span>
                </div>
                <div className="text-[11px] text-slate-400 mt-0.5">{log.summary}</div>
              </button>
            ))}
          </div>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-3.5">
          <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2.5">
            Node State Inspector
          </h4>
          <pre className="h-52 overflow-auto rounded-lg bg-slate-950 p-3 text-[11px] font-mono text-indigo-200 border border-slate-800">
            {JSON.stringify(selectedLog || logs[logs.length - 1] || {}, null, 2)}
          </pre>
        </div>
      </div>
    </div>
  );
};
