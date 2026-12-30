export type DatabaseId =
  | 'postgresql'
  | 'mysql'
  | 'sqlite'
  | 'mongodb'
  | 'redis'
  | 'neo4j'
  | 'clickhouse'
  | 'pgvector';

export type SchemaFormat = 'auto' | 'sql' | 'prisma' | 'json' | 'dsl';
export type LLMProvider = 'auto' | 'gemini' | 'openai' | 'ollama' | 'heuristic';

export interface DatabaseMeta {
  id: DatabaseId;
  name: string;
  category: string;
  role: string;
  color: string;
  icon: string;
  strengths: string[];
  best_for: string;
  read_latency_score: number;
  write_throughput_score: number;
  scalability_score: number;
  consistency_score: number;
  analytics_score: number;
  flexibility_score: number;
}

export interface ColumnDef {
  name: string;
  data_type: string;
  canonical_type: string;
  is_pk: boolean;
  is_fk: boolean;
  is_unique: boolean;
  is_indexed: boolean;
  nullable: boolean;
  references_table?: string | null;
  references_column?: string | null;
}

export interface TableDef {
  name: string;
  columns: ColumnDef[];
  description: string;
  recommended_store: DatabaseId;
  workload_pattern: string;
}

export interface RelationDef {
  id: string;
  source_table: string;
  source_column: string;
  target_table: string;
  target_column: string;
  cardinality: '1:1' | '1:N' | 'N:M';
}

export interface ParsedSchema {
  format_detected: string;
  tables: TableDef[];
  relations: RelationDef[];
  summary: string;
}

export interface QueryItem {
  title: string;
  type: string;
  query: string;
}

export interface QueryArtifact {
  db_id: DatabaseId;
  db_name: string;
  category: string;
  ddl_script: string;
  seed_query: string;
  crud_queries: QueryItem[];
  analytics_queries: QueryItem[];
  index_recommendations: string[];
  validated: boolean;
  validation_note: string;
  assigned_tables: string[];
}

export interface CrewAgentTrace {
  agent_role: string;
  task_name: string;
  tools_used: string[];
  framework: string;
  status: string;
  output_summary: string;
  duration_ms: number;
}

export interface PipelineStepLog {
  node_id: string;
  label: string;
  status: 'pending' | 'running' | 'completed' | 'retried';
  duration_ms: number;
  summary: string;
  details: Record<string, unknown>;
}

export interface ArchitectureDesign {
  pattern_name: string;
  complexity_tier: string;
  summary: string;
  data_flow_narrative: string[];
  tradeoffs: string[];
  recommendations: string[];
  nodes: any[];
  edges: any[];
}

export interface AnalyticsMetrics {
  radar_metrics: Record<string, string | number>[];
  db_comparison_bars: Record<string, string | number>[];
  table_complexity_bars: Record<string, string | number>[];
  workload_distribution: { workload: string; count: number }[];
  estimated_query_count: number;
  total_tables: number;
  total_columns: number;
  total_relations: number;
}

export interface ImplementationFile {
  filename: string;
  language: string;
  description: string;
  content: string;
}

export interface SandboxExecuteResponse {
  status: string;
  columns: string[];
  rows: Record<string, unknown>[];
  rows_returned: number;
  duration_ms: number;
  explain_plan: string[];
  tables_seeded: string[];
}

export interface DbStatsResponse {
  db_path: string;
  backend_tables_count: number;
  backend_tables: string[];
  row_counts: Record<string, number>;
}

export interface AnalyzeResponse {
  parsed_schema: ParsedSchema;
  er_graph: { nodes: any[]; edges: any[] };
  architecture: ArchitectureDesign;
  pipeline_graph: { nodes: any[]; edges: any[] };
  pipeline_logs: PipelineStepLog[];
  crew_trace: CrewAgentTrace[];
  queries_by_db: QueryArtifact[];
  implementation_files: ImplementationFile[];
  generated_data: Record<string, Record<string, unknown>[]>;
  uploaded_seed_rows: Record<string, Record<string, unknown>[]>;
  analytics: AnalyticsMetrics;
  engine_mode: string;
  saved_run_id?: string | null;
  storage_path?: string | null;
}

export interface SavedRunSummary {
  id: string;
  created_at: string;
  source_name: string;
  schema_format: string;
  selected_databases: DatabaseId[];
  rows_per_table: number;
  architecture_pattern: string;
  tables_count: number;
  generated_rows_count: number;
}

export interface LLMConfig {
  provider: LLMProvider;
  api_key?: string;
  model?: string;
  base_url?: string;
}
