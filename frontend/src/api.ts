import {
  AnalyzeResponse,
  DatabaseId,
  DatabaseMeta,
  DbStatsResponse,
  LLMConfig,
  SandboxExecuteResponse,
  SavedRunSummary,
  SchemaFormat,
} from './types';

export async function fetchDatabases(): Promise<DatabaseMeta[]> {
  const res = await fetch('/api/databases');
  if (!res.ok) throw new Error('Failed to load databases catalog');
  const data = await res.json();
  return data.databases;
}

export async function fetchDbStats(): Promise<DbStatsResponse> {
  const res = await fetch('/api/db-stats');
  if (!res.ok) throw new Error('Failed to load DB stats');
  return res.json();
}

export async function executeSandboxQuery(payload: {
  schema_text: string;
  schema_format: SchemaFormat;
  query_sql: string;
  rows_per_table: number;
  run_id?: string | null;
}): Promise<SandboxExecuteResponse> {
  const res = await fetch('/api/sandbox/execute', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Sandbox query failed' }));
    throw new Error(err.detail || 'Sandbox query failed');
  }
  return res.json();
}

export async function downloadProjectBundleZip(payload: {
  schema_text: string;
  schema_format: SchemaFormat;
  selected_databases: DatabaseId[];
  custom_query_intent: string;
  rows_per_table: number;
  source_name?: string;
  llm: LLMConfig;
}): Promise<void> {
  const res = await fetch('/api/export/bundle', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error('Failed to export project ZIP bundle');
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = 'polyglot_db_architecture_bundle.zip';
  a.click();
  URL.revokeObjectURL(url);
}

export async function fetchSavedHistory(): Promise<SavedRunSummary[]> {
  const res = await fetch('/api/history');
  if (!res.ok) throw new Error('Failed to load saved runs');
  const data = await res.json();
  return data.runs || [];
}

export async function loadSavedRun(runId: string): Promise<{ schema_text: string; response: AnalyzeResponse }> {
  const res = await fetch(`/api/history/${runId}`);
  if (!res.ok) throw new Error('Saved run not found');
  return res.json();
}

export async function deleteSavedRun(runId: string): Promise<void> {
  await fetch(`/api/history/${runId}`, { method: 'DELETE' });
}

export async function uploadSqlFile(file: File): Promise<{
  filename: string;
  size_bytes: number;
  schema_text: string;
  format_detected: SchemaFormat;
  summary: string;
  tables: string[];
  uploaded_insert_counts: Record<string, number>;
}> {
  const formData = new FormData();
  formData.append('file', file);
  const res = await fetch('/api/upload-sql', {
    method: 'POST',
    body: formData,
  });
  if (!res.ok) {
    const errText = await res.text();
    throw new Error(errText || `Upload failed (${res.status})`);
  }
  return res.json();
}

export async function runAnalyzeStream(
  payload: {
    schema_text: string;
    schema_format: SchemaFormat;
    selected_databases: DatabaseId[];
    custom_query_intent: string;
    rows_per_table: number;
    source_name?: string;
    llm: LLMConfig;
  },
  onStep: (step: { node: string; log: any }) => void
): Promise<AnalyzeResponse> {
  const res = await fetch('/api/analyze/stream', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });

  if (!res.ok || !res.body) {
    const errText = await res.text();
    throw new Error(errText || `HTTP ${res.status}`);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  let finalResult: AnalyzeResponse | null = null;

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    const events = buffer.split('\n\n');
    buffer = events.pop() || '';

    for (const evt of events) {
      const lines = evt.split('\n');
      let eventName = 'message';
      let dataLine = '';
      for (const l of lines) {
        if (l.startsWith('event:')) eventName = l.slice(6).trim();
        if (l.startsWith('data:')) dataLine += l.slice(5).trim();
      }
      if (!dataLine) continue;
      const parsed = JSON.parse(dataLine);
      if (eventName === 'step') {
        onStep(parsed);
      } else if (eventName === 'result') {
        finalResult = parsed as AnalyzeResponse;
      } else if (eventName === 'error') {
        throw new Error(parsed.detail || 'Pipeline execution failed');
      }
    }
  }

  if (!finalResult) {
    throw new Error('Stream ended without final analysis result');
  }
  return finalResult;
}
