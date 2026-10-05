"""Speculative local persistence kernel for T-003.

Standard-library SQLite is used only to prove persistence/isolation/idempotency semantics
without choosing production hosting. A later T-003 implementation may wrap/port this to the
approved SQLAlchemy/PostgreSQL stack while preserving these invariants.
"""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4


@dataclass(frozen=True)
class ProjectRow:
    project_id: str
    tenant_id: str
    name: str
    stage: str


@dataclass(frozen=True)
class RevisionRow:
    revision_id: str
    tenant_id: str
    project_id: str
    number: int
    parent_revision_id: str | None


@dataclass(frozen=True)
class JobRow:
    job_id: str
    tenant_id: str
    project_id: str
    kind: str
    status: str
    idempotency_key: str
    lease_owner: str | None
    lease_expires_at: str | None
    attempt_count: int
    max_attempts: int
    last_error: str | None


class Store:
    def __init__(self, db_path: str | Path):
        self.db_path = str(db_path)
        self._init()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def _init(self) -> None:
        migration_dir = Path(__file__).resolve().parents[2] / "db" / "migrations"
        migrations = sorted(migration_dir.glob("*.sql"))
        if not migrations:
            raise RuntimeError(f"no database migrations found in {migration_dir}")

        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS schema_migrations ("
                "migration_id TEXT PRIMARY KEY, applied_at TEXT NOT NULL)"
            )
            applied = {
                row["migration_id"]
                for row in conn.execute("SELECT migration_id FROM schema_migrations").fetchall()
            }
            for migration in migrations:
                if migration.name in applied:
                    continue
                script = migration.read_text(encoding="utf-8")
                try:
                    conn.executescript(script)
                    conn.execute(
                        "INSERT INTO schema_migrations(migration_id, applied_at) VALUES (?, ?)",
                        (migration.name, datetime.now(timezone.utc).isoformat()),
                    )
                    conn.commit()
                except Exception:
                    conn.rollback()
                    raise
        finally:
            conn.close()

    @contextmanager
    def transaction(self):
        c = self._connect()
        try:
            c.execute("BEGIN IMMEDIATE")
            yield c
            c.execute("COMMIT")
        except Exception:
            c.execute("ROLLBACK")
            raise
        finally:
            c.close()

    def create_project(self, tenant_id: str, project_id: str, name: str, stage: str) -> ProjectRow:
        if not tenant_id or not project_id or not name or not stage:
            raise ValueError("tenant/project/name/stage are required")
        event_id = f"evt_{uuid4().hex}"
        with self.transaction() as c:
            c.execute("INSERT INTO projects(project_id, tenant_id, name, stage) VALUES (?, ?, ?, ?)",
                      (project_id, tenant_id, name, stage))
            c.execute("INSERT INTO outbox(event_id, tenant_id, project_id, event_type, payload_json) VALUES (?, ?, ?, ?, ?)",
                      (event_id, tenant_id, project_id, "ProjectCreated.v1",
                       json.dumps({"project_id": project_id, "stage": stage}, sort_keys=True)))
        return ProjectRow(project_id, tenant_id, name, stage)

    def create_project_with_revision(
        self,
        tenant_id: str,
        project_id: str,
        name: str,
        stage: str,
        revision_id: str,
    ) -> tuple[ProjectRow, RevisionRow]:
        if not tenant_id or not project_id or not name or not stage or not revision_id:
            raise ValueError("tenant/project/name/stage/revision are required")
        event_id = f"evt_{uuid4().hex}"
        with self.transaction() as c:
            c.execute(
                "INSERT INTO projects(project_id, tenant_id, name, stage) VALUES (?, ?, ?, ?)",
                (project_id, tenant_id, name, stage),
            )
            c.execute(
                "INSERT INTO revisions(revision_id, tenant_id, project_id, number, parent_revision_id) VALUES (?, ?, ?, 1, NULL)",
                (revision_id, tenant_id, project_id),
            )
            c.execute(
                "INSERT INTO outbox(event_id, tenant_id, project_id, event_type, payload_json) VALUES (?, ?, ?, ?, ?)",
                (
                    event_id,
                    tenant_id,
                    project_id,
                    "ProjectCreated.v1",
                    json.dumps(
                        {"project_id": project_id, "revision_id": revision_id, "stage": stage},
                        sort_keys=True,
                    ),
                ),
            )
        return (
            ProjectRow(project_id, tenant_id, name, stage),
            RevisionRow(revision_id, tenant_id, project_id, 1, None),
        )

    def get_project(self, tenant_id: str, project_id: str) -> ProjectRow | None:
        with self._connect() as c:
            row = c.execute("SELECT project_id, tenant_id, name, stage FROM projects WHERE tenant_id=? AND project_id=?",
                            (tenant_id, project_id)).fetchone()
        return ProjectRow(**dict(row)) if row else None

    def latest_revision(self, tenant_id: str, project_id: str) -> RevisionRow | None:
        with self._connect() as c:
            row = c.execute(
                "SELECT revision_id, tenant_id, project_id, number, parent_revision_id "
                "FROM revisions WHERE tenant_id=? AND project_id=? ORDER BY number DESC LIMIT 1",
                (tenant_id, project_id),
            ).fetchone()
        return RevisionRow(**dict(row)) if row else None

    def create_revision(self, tenant_id: str, project_id: str, revision_id: str, number: int,
                        parent_revision_id: str | None = None) -> None:
        with self.transaction() as c:
            exists = c.execute("SELECT 1 FROM projects WHERE tenant_id=? AND project_id=?", (tenant_id, project_id)).fetchone()
            if not exists:
                raise LookupError("project not visible in tenant scope")
            if number > 1 and not parent_revision_id:
                raise ValueError("revision after the first requires parent_revision_id")
            c.execute("INSERT INTO revisions(revision_id, tenant_id, project_id, number, parent_revision_id) VALUES (?, ?, ?, ?, ?)",
                      (revision_id, tenant_id, project_id, number, parent_revision_id))

    def enqueue_job(self, tenant_id: str, project_id: str, kind: str, idempotency_key: str) -> JobRow:
        if len(idempotency_key) < 8:
            raise ValueError("idempotency_key must be at least 8 characters")
        job_id = f"job_{uuid4().hex}"
        with self.transaction() as c:
            exists = c.execute("SELECT 1 FROM projects WHERE tenant_id=? AND project_id=?", (tenant_id, project_id)).fetchone()
            if not exists:
                raise LookupError("project not visible in tenant scope")
            try:
                c.execute("INSERT INTO jobs(job_id, tenant_id, project_id, kind, status, idempotency_key) VALUES (?, ?, ?, ?, 'QUEUED', ?)",
                          (job_id, tenant_id, project_id, kind, idempotency_key))
            except sqlite3.IntegrityError:
                row = c.execute("SELECT * FROM jobs WHERE tenant_id=? AND project_id=? AND kind=? AND idempotency_key=?",
                                (tenant_id, project_id, kind, idempotency_key)).fetchone()
                return _job(row)
            row = c.execute("SELECT * FROM jobs WHERE job_id=?", (job_id,)).fetchone()
        return _job(row)

    def get_job(self, tenant_id: str, project_id: str, job_id: str) -> JobRow | None:
        with self._connect() as c:
            row = c.execute("SELECT * FROM jobs WHERE tenant_id=? AND project_id=? AND job_id=?",
                            (tenant_id, project_id, job_id)).fetchone()
        return _job(row) if row else None

    def list_jobs(self, tenant_id: str, project_id: str) -> list[JobRow]:
        with self._connect() as c:
            exists = c.execute(
                "SELECT 1 FROM projects WHERE tenant_id=? AND project_id=?",
                (tenant_id, project_id),
            ).fetchone()
            if not exists:
                raise LookupError("project not visible in tenant scope")
            rows = c.execute(
                "SELECT * FROM jobs WHERE tenant_id=? AND project_id=? ORDER BY job_id",
                (tenant_id, project_id),
            ).fetchall()
        return [_job(row) for row in rows]

    def claim_job(self, job_id: str, owner: str, now: datetime, lease_seconds: int = 60) -> JobRow:
        if now.tzinfo is None:
            raise ValueError("now must be timezone-aware")
        expires = (now.astimezone(timezone.utc) + timedelta(seconds=lease_seconds)).isoformat()
        now_s = now.astimezone(timezone.utc).isoformat()
        with self.transaction() as c:
            row = c.execute("SELECT * FROM jobs WHERE job_id=?", (job_id,)).fetchone()
            if not row:
                raise LookupError("job not found")
            if row["status"] == "CANCELLED":
                raise RuntimeError("job cancelled")
            if row["status"] == "SUCCEEDED":
                raise RuntimeError("job already succeeded")
            if row["attempt_count"] >= row["max_attempts"] and row["status"] != "RUNNING":
                c.execute(
                    "UPDATE jobs SET status='BLOCKED', lease_owner=NULL, lease_expires_at=NULL WHERE job_id=?",
                    (job_id,),
                )
                raise RuntimeError("JOB_ATTEMPTS_EXHAUSTED")
            live_lease = row["lease_owner"] and row["lease_expires_at"] and row["lease_expires_at"] > now_s
            if live_lease and row["lease_owner"] != owner:
                raise RuntimeError("JOB_LEASE_HELD")
            increment = 0 if row["status"] == "RUNNING" and row["lease_owner"] == owner else 1
            c.execute(
                "UPDATE jobs SET status='RUNNING', lease_owner=?, lease_expires_at=?, "
                "attempt_count=attempt_count+?, last_error=NULL WHERE job_id=?",
                (owner, expires, increment, job_id),
            )
            row = c.execute("SELECT * FROM jobs WHERE job_id=?", (job_id,)).fetchone()
        return _job(row)

    def fail_job(self, job_id: str, owner: str, error_code: str) -> JobRow:
        if not error_code:
            raise ValueError("error_code is required")
        with self.transaction() as c:
            row = c.execute("SELECT * FROM jobs WHERE job_id=?", (job_id,)).fetchone()
            if not row:
                raise LookupError("job not found")
            if row["status"] != "RUNNING" or row["lease_owner"] != owner:
                raise RuntimeError("JOB_NOT_OWNED")
            c.execute(
                "UPDATE jobs SET status='FAILED', lease_owner=NULL, lease_expires_at=NULL, last_error=? WHERE job_id=?",
                (error_code, job_id),
            )
            row = c.execute("SELECT * FROM jobs WHERE job_id=?", (job_id,)).fetchone()
        return _job(row)

    def retry_job(self, tenant_id: str, project_id: str, job_id: str) -> JobRow:
        with self.transaction() as c:
            row = c.execute(
                "SELECT * FROM jobs WHERE tenant_id=? AND project_id=? AND job_id=?",
                (tenant_id, project_id, job_id),
            ).fetchone()
            if not row:
                raise LookupError("job not visible in tenant/project scope")
            if row["status"] != "FAILED":
                raise RuntimeError("JOB_NOT_RETRYABLE")
            if row["attempt_count"] >= row["max_attempts"]:
                c.execute(
                    "UPDATE jobs SET status='BLOCKED', lease_owner=NULL, lease_expires_at=NULL WHERE job_id=?",
                    (job_id,),
                )
                row = c.execute("SELECT * FROM jobs WHERE job_id=?", (job_id,)).fetchone()
                return _job(row)
            c.execute(
                "UPDATE jobs SET status='QUEUED', lease_owner=NULL, lease_expires_at=NULL WHERE job_id=?",
                (job_id,),
            )
            row = c.execute("SELECT * FROM jobs WHERE job_id=?", (job_id,)).fetchone()
        return _job(row)

    def complete_job(self, job_id: str, owner: str) -> JobRow:
        with self.transaction() as c:
            row = c.execute("SELECT * FROM jobs WHERE job_id=?", (job_id,)).fetchone()
            if not row:
                raise LookupError("job not found")
            if row["status"] != "RUNNING" or row["lease_owner"] != owner:
                raise RuntimeError("JOB_NOT_OWNED")
            c.execute(
                "UPDATE jobs SET status='SUCCEEDED', lease_owner=NULL, lease_expires_at=NULL, last_error=NULL WHERE job_id=?",
                (job_id,),
            )
            row = c.execute("SELECT * FROM jobs WHERE job_id=?", (job_id,)).fetchone()
        return _job(row)

    def cancel_job(self, tenant_id: str, project_id: str, job_id: str) -> JobRow:
        with self.transaction() as c:
            row = c.execute("SELECT * FROM jobs WHERE tenant_id=? AND project_id=? AND job_id=?",
                            (tenant_id, project_id, job_id)).fetchone()
            if not row:
                raise LookupError("job not visible in tenant/project scope")
            if row["status"] != "CANCELLED":
                c.execute("UPDATE jobs SET status='CANCELLED', lease_owner=NULL, lease_expires_at=NULL WHERE job_id=?", (job_id,))
            row = c.execute("SELECT * FROM jobs WHERE job_id=?", (job_id,)).fetchone()
        return _job(row)

    def pending_outbox(self, tenant_id: str, project_id: str) -> list[dict[str, object]]:
        with self._connect() as c:
            rows = c.execute("SELECT event_id,event_type,payload_json FROM outbox WHERE tenant_id=? AND project_id=? AND delivered=0 ORDER BY event_id",
                             (tenant_id, project_id)).fetchall()
        return [{"event_id": r["event_id"], "event_type": r["event_type"], "payload": json.loads(r["payload_json"])} for r in rows]


def _job(row: sqlite3.Row) -> JobRow:
    return JobRow(
        job_id=row["job_id"],
        tenant_id=row["tenant_id"],
        project_id=row["project_id"],
        kind=row["kind"],
        status=row["status"],
        idempotency_key=row["idempotency_key"],
        lease_owner=row["lease_owner"],
        lease_expires_at=row["lease_expires_at"],
        attempt_count=row["attempt_count"],
        max_attempts=row["max_attempts"],
        last_error=row["last_error"],
    )
