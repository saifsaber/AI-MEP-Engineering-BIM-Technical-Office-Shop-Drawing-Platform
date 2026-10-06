BEGIN IMMEDIATE;

CREATE TABLE IF NOT EXISTS projects (
  project_id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  name TEXT NOT NULL,
  stage TEXT NOT NULL,
  jurisdiction_profile_id TEXT,
  baseline_set_id TEXT,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_projects_tenant ON projects(tenant_id, project_id);

CREATE TABLE IF NOT EXISTS revisions (
  revision_id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL,
  number INTEGER NOT NULL,
  parent_revision_id TEXT,
  status TEXT NOT NULL,
  snapshot_hash TEXT,
  approval_refs_json TEXT NOT NULL,
  created_at TEXT NOT NULL,
  UNIQUE(project_id, number),
  FOREIGN KEY(project_id) REFERENCES projects(project_id)
);

CREATE TABLE IF NOT EXISTS jobs (
  job_id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  kind TEXT NOT NULL,
  status TEXT NOT NULL,
  idempotency_key TEXT NOT NULL,
  input_hash TEXT NOT NULL,
  engine_version TEXT NOT NULL,
  attempt INTEGER NOT NULL,
  actor_id TEXT NOT NULL,
  lease_owner TEXT,
  lease_expires_at TEXT,
  artifact_ids_json TEXT NOT NULL,
  max_attempts INTEGER NOT NULL DEFAULT 3,
  last_error TEXT,
  UNIQUE(tenant_id, project_id, kind, idempotency_key),
  FOREIGN KEY(project_id) REFERENCES projects(project_id)
);
CREATE INDEX IF NOT EXISTS idx_jobs_scope ON jobs(tenant_id, project_id, job_id);

CREATE TABLE IF NOT EXISTS outbox (
  event_id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  event_type TEXT NOT NULL,
  payload_json TEXT NOT NULL,
  delivered INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL
);
