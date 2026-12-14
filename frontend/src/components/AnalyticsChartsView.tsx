import React from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  PolarAngleAxis,
  PolarGrid,
  PolarRadiusAxis,
  Radar,
  RadarChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { AnalyticsMetrics, DatabaseMeta } from '../types';

const PALETTE = ['#6366f1', '#22c55e', '#f59e0b', '#ec4899', '#06b6d4', '#a855f7', '#ef4444', '#eab308'];

interface Props {
  analytics: AnalyticsMetrics;
  selectedDbMetas: DatabaseMeta[];
}

export const AnalyticsChartsView: React.FC<Props> = ({ analytics, selectedDbMetas }) => {
  return (
    <div className="flex flex-col gap-5">
      {/* KPI Cards */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        {[
          { label: 'Entities / Tables', value: analytics.total_tables, accent: 'text-sky-400' },
          { label: 'Total Attributes', value: analytics.total_columns, accent: 'text-indigo-400' },
          { label: 'Relationships (FK)', value: analytics.total_relations, accent: 'text-emerald-400' },
          { label: 'Generated Queries', value: analytics.estimated_query_count, accent: 'text-amber-400' },
        ].map((kpi) => (
          <div key={kpi.label} className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
            <div className="text-[11px] uppercase tracking-wider text-slate-400">{kpi.label}</div>
            <div className={`mt-1 text-2xl font-bold ${kpi.accent}`}>{kpi.value}</div>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
        {/* Radar Chart: Multi-DB Trade-off Comparison */}
        <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
          <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-300 mb-3">
            Database Engine Capability Radar
          </h4>
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <RadarChart data={analytics.radar_metrics}>
                <PolarGrid stroke="#334155" />
                <PolarAngleAxis dataKey="metric" tick={{ fill: '#cbd5e1', fontSize: 11 }} />
                <PolarRadiusAxis domain={[0, 100]} tick={{ fill: '#64748b', fontSize: 10 }} />
                {selectedDbMetas.map((db, idx) => (
                  <Radar
                    key={db.id}
                    name={db.name}
                    dataKey={db.name}
                    stroke={db.color || PALETTE[idx % PALETTE.length]}
                    fill={db.color || PALETTE[idx % PALETTE.length]}
                    fillOpacity={0.18}
                  />
                ))}
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }} />
              </RadarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Bar Chart: DB Performance Profile */}
        <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
          <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-300 mb-3">
            Read Latency vs Write Throughput vs Analytics Score
          </h4>
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={analytics.db_comparison_bars}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="database" tick={{ fill: '#cbd5e1', fontSize: 11 }} />
                <YAxis domain={[0, 100]} tick={{ fill: '#94a3b8', fontSize: 11 }} />
                <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="ReadLatency" name="Read Speed" fill="#38bdf8" radius={[4, 4, 0, 0]} />
                <Bar dataKey="WriteThroughput" name="Write Throughput" fill="#22c55e" radius={[4, 4, 0, 0]} />
                <Bar dataKey="Analytics" name="OLAP Analytics" fill="#eab308" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Table Complexity Breakdown */}
        <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
          <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-300 mb-3">
            Schema Entity Complexity (Columns, FKs & Indexes)
          </h4>
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={analytics.table_complexity_bars}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="table" tick={{ fill: '#cbd5e1', fontSize: 11 }} />
                <YAxis tick={{ fill: '#94a3b8', fontSize: 11 }} />
                <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="columns" name="Columns" fill="#818cf8" radius={[4, 4, 0, 0]} />
                <Bar dataKey="indexes" name="Indexes" fill="#f472b6" radius={[4, 4, 0, 0]} />
                <Bar dataKey="relations" name="Relations" fill="#34d399" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Workload Distribution Pie */}
        <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
          <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-300 mb-3">
            Detected Entity Workload Classification
          </h4>
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={analytics.workload_distribution}
                  dataKey="count"
                  nameKey="workload"
                  cx="50%"
                  cy="50%"
                  innerRadius={55}
                  outerRadius={95}
                  paddingAngle={4}
                  label={({ workload, count }) => `${workload} (${count})`}
                >
                  {analytics.workload_distribution.map((_, index) => (
                    <Cell key={index} fill={PALETTE[index % PALETTE.length]} />
                  ))}
                </Pie>
                <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }} />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
};
