BEGIN IMMEDIATE;

CREATE TABLE IF NOT EXISTS ai_budget_policies (
  budget_id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  max_invocations INTEGER NOT NULL,
  max_input_tokens INTEGER NOT NULL,
  max_output_tokens INTEGER NOT NULL,
  max_cost_microusd INTEGER,
  created_at TEXT NOT NULL,
  FOREIGN KEY(project_id) REFERENCES projects(project_id)
);

CREATE TABLE IF NOT EXISTS ai_reservations (
  reservation_id TEXT PRIMARY KEY,
  invocation_id TEXT NOT NULL UNIQUE,
  budget_id TEXT NOT NULL,
  tenant_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  reserved_input_tokens INTEGER NOT NULL,
  reserved_output_tokens INTEGER NOT NULL,
  reserved_cost_microusd INTEGER,
  status TEXT NOT NULL,
  created_at TEXT NOT NULL,
  FOREIGN KEY(budget_id) REFERENCES ai_budget_policies(budget_id),
  FOREIGN KEY(project_id) REFERENCES projects(project_id)
);

CREATE TABLE IF NOT EXISTS ai_usage (
  usage_id TEXT PRIMARY KEY,
  invocation_id TEXT NOT NULL UNIQUE,
  reservation_id TEXT NOT NULL UNIQUE,
  budget_id TEXT NOT NULL,
  tenant_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  provider_ref TEXT NOT NULL,
  model_ref TEXT NOT NULL,
  input_tokens INTEGER NOT NULL,
  output_tokens INTEGER NOT NULL,
  cost_microusd INTEGER,
  outcome TEXT NOT NULL,
  created_at TEXT NOT NULL,
  FOREIGN KEY(reservation_id) REFERENCES ai_reservations(reservation_id),
  FOREIGN KEY(budget_id) REFERENCES ai_budget_policies(budget_id),
  FOREIGN KEY(project_id) REFERENCES projects(project_id)
);

CREATE INDEX IF NOT EXISTS idx_ai_budget_scope ON ai_budget_policies(tenant_id, project_id, budget_id);
CREATE INDEX IF NOT EXISTS idx_ai_reservation_scope ON ai_reservations(tenant_id, project_id, budget_id, status);
CREATE INDEX IF NOT EXISTS idx_ai_usage_scope ON ai_usage(tenant_id, project_id, budget_id);
