BEGIN IMMEDIATE;

CREATE TABLE IF NOT EXISTS workflow_runs (
  run_id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  workflow_id TEXT NOT NULL,
  workflow_version TEXT NOT NULL,
  status TEXT NOT NULL,
  started_at TEXT NOT NULL,
  FOREIGN KEY(project_id) REFERENCES projects(project_id)
);

CREATE TABLE IF NOT EXISTS trace_records (
  trace_seq INTEGER PRIMARY KEY AUTOINCREMENT,
  trace_id TEXT NOT NULL UNIQUE,
  tenant_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  run_id TEXT NOT NULL,
  step_id TEXT NOT NULL,
  attempt INTEGER NOT NULL,
  execution_class TEXT NOT NULL,
  ai_invoked INTEGER NOT NULL,
  input_refs_json TEXT NOT NULL,
  evidence_refs_json TEXT NOT NULL,
  outcome TEXT NOT NULL,
  correction_of TEXT,
  created_at TEXT NOT NULL,
  FOREIGN KEY(run_id) REFERENCES workflow_runs(run_id)
);

CREATE TABLE IF NOT EXISTS decision_ledger (
  decision_seq INTEGER PRIMARY KEY AUTOINCREMENT,
  decision_id TEXT NOT NULL UNIQUE,
  tenant_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  run_id TEXT NOT NULL,
  step_id TEXT NOT NULL,
  object_id TEXT NOT NULL,
  intent_ref TEXT,
  rule_ref TEXT,
  calculation_run_ref TEXT,
  decision TEXT NOT NULL,
  evidence_refs_json TEXT NOT NULL,
  created_at TEXT NOT NULL,
  FOREIGN KEY(run_id) REFERENCES workflow_runs(run_id)
);

CREATE INDEX IF NOT EXISTS idx_trace_project_run ON trace_records(tenant_id, project_id, run_id, trace_seq);
CREATE INDEX IF NOT EXISTS idx_decision_object ON decision_ledger(tenant_id, project_id, object_id, decision_seq);
