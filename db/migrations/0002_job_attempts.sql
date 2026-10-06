BEGIN IMMEDIATE;

CREATE INDEX IF NOT EXISTS idx_jobs_claim
ON jobs(status, lease_expires_at, project_id);
