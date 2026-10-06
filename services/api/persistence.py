"""Local durable persistence kernel for T-003.

This SQLite implementation is a semantic/local-development slice while D-03 is open.
The public/domain values are the canonical T-002 contracts; SQLite rows are only storage.
Production may move to SQLAlchemy/PostgreSQL without changing these invariants.
"""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

from mep_contracts.core import Job, JobStatus, Project, Revision, RevisionStatus


@dataclass(frozen=True)
class JobRecord:
    job: Job
    max_attempts: int
    last_error: str | None = None

    @property
    def retryable(self) -> bool:
        return self.job.status is JobStatus.FAILED and self.job.attempt < self.max_attempts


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
                try:
                    conn.executescript(migration.read_text(encoding="utf-8"))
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
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            yield conn
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    def create_project_with_revision(
        self,
        *,
        tenant_id: str,
        project_id: str,
        name: str,
        stage: str,
        revision_id: str,
        actor_id: str,
        created_at: datetime | None = None,
    ) -> tuple[Project, Revision]:
        now = created_at or datetime.now(timezone.utc)
        project = Project(
            project_id=project_id,
            tenant_id=tenant_id,
            name=name,
            stage=stage,
            created_at=now,
        )
        revision = Revision(
            revision_id=revision_id,
            project_id=project_id,
            number=1,
            status=RevisionStatus.DRAFT,
            created_at=now,
        )
        event_id = f"evt_{uuid4().hex}"
        with self.transaction() as conn:
            conn.execute(
                "INSERT INTO projects(project_id,tenant_id,name,stage,jurisdiction_profile_id,"
                "baseline_set_id,created_at) VALUES (?,?,?,?,?,?,?)",
                (
                    project.project_id,
                    project.tenant_id,
                    project.name,
                    project.stage.value,
                    project.jurisdiction_profile_id,
                    project.baseline_set_id,
                    project.created_at.isoformat(),
                ),
            )
            conn.execute(
                "INSERT INTO revisions(revision_id,project_id,number,parent_revision_id,status,snapshot_hash,"
                "approval_refs_json,created_at) VALUES (?,?,?,?,?,?,?,?)",
                (
                    revision.revision_id,
                    revision.project_id,
                    revision.number,
                    revision.parent_revision_id,
                    revision.status.value,
                    revision.snapshot_hash,
                    json.dumps(revision.approval_refs),
                    revision.created_at.isoformat(),
                ),
            )
            conn.execute(
                "INSERT INTO outbox(event_id,tenant_id,project_id,event_type,payload_json,created_at)"
                " VALUES (?,?,?,?,?,?)",
                (
                    event_id,
                    tenant_id,
                    project_id,
                    "ProjectCreated.v1",
                    json.dumps(
                        {
                            "actor_id": actor_id,
                            "project": project.model_dump(mode="json"),
                            "revision": revision.model_dump(mode="json"),
                        },
                        sort_keys=True,
                    ),
                    now.isoformat(),
                ),
            )
        return project, revision

    def get_project(self, tenant_id: str, project_id: str) -> Project | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT project_id,tenant_id,name,stage,jurisdiction_profile_id,baseline_set_id,created_at "
                "FROM projects WHERE tenant_id=? AND project_id=?",
                (tenant_id, project_id),
            ).fetchone()
        return _project(row) if row else None

    def latest_revision(self, tenant_id: str, project_id: str) -> Revision | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT r.revision_id,r.project_id,r.number,r.parent_revision_id,r.status,r.snapshot_hash,"
                "r.approval_refs_json,r.created_at FROM revisions r "
                "JOIN projects p ON p.project_id=r.project_id "
                "WHERE p.tenant_id=? AND r.project_id=? ORDER BY r.number DESC LIMIT 1",
                (tenant_id, project_id),
            ).fetchone()
        return _revision(row) if row else None

    def create_revision(
        self,
        *,
        tenant_id: str,
        project_id: str,
        revision_id: str,
        expected_parent_revision_id: str,
        actor_id: str,
        created_at: datetime | None = None,
    ) -> Revision:
        now = created_at or datetime.now(timezone.utc)
        with self.transaction() as conn:
            row = conn.execute(
                "SELECT r.revision_id,r.number FROM revisions r "
                "JOIN projects p ON p.project_id=r.project_id "
                "WHERE p.tenant_id=? AND r.project_id=? ORDER BY r.number DESC LIMIT 1",
                (tenant_id, project_id),
            ).fetchone()
            if not row:
                raise LookupError("PROJECT_NOT_FOUND")
            if row["revision_id"] != expected_parent_revision_id:
                raise RuntimeError("REVISION_CONFLICT")

            revision = Revision(
                revision_id=revision_id,
                project_id=project_id,
                number=row["number"] + 1,
                parent_revision_id=row["revision_id"],
                status=RevisionStatus.DRAFT,
                created_at=now,
            )
            conn.execute(
                "INSERT INTO revisions(revision_id,project_id,number,parent_revision_id,status,snapshot_hash,"
                "approval_refs_json,created_at) VALUES (?,?,?,?,?,?,?,?)",
                (
                    revision.revision_id,
                    revision.project_id,
                    revision.number,
                    revision.parent_revision_id,
                    revision.status.value,
                    revision.snapshot_hash,
                    json.dumps(revision.approval_refs),
                    revision.created_at.isoformat(),
                ),
            )
            conn.execute(
                "INSERT INTO outbox(event_id,tenant_id,project_id,event_type,payload_json,created_at)"
                " VALUES (?,?,?,?,?,?)",
                (
                    f"evt_{uuid4().hex}",
                    tenant_id,
                    project_id,
                    "RevisionCreated.v1",
                    json.dumps(
                        {
                            "actor_id": actor_id,
                            "revision": revision.model_dump(mode="json"),
                        },
                        sort_keys=True,
                    ),
                    now.isoformat(),
                ),
            )
        return revision

    def enqueue_job(
        self,
        *,
        tenant_id: str,
        project_id: str,
        kind: str,
        idempotency_key: str,
        input_hash: str,
        engine_version: str,
        actor_id: str,
        max_attempts: int = 3,
    ) -> JobRecord:
        if max_attempts < 1:
            raise ValueError("max_attempts must be >= 1")
        if self.get_project(tenant_id, project_id) is None:
            raise LookupError("PROJECT_NOT_FOUND")

        job = Job(
            job_id=f"job_{uuid4().hex}",
            project_id=project_id,
            tenant_id=tenant_id,
            kind=kind,
            status=JobStatus.QUEUED,
            idempotency_key=idempotency_key,
            input_hash=input_hash,
            engine_version=engine_version,
            attempt=1,
            actor_id=actor_id,
        )
        with self.transaction() as conn:
            try:
                conn.execute(
                    "INSERT INTO jobs(job_id,tenant_id,project_id,kind,status,idempotency_key,input_hash,"
                    "engine_version,attempt,actor_id,lease_owner,lease_expires_at,artifact_ids_json,max_attempts,last_error)"
                    " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (
                        job.job_id,
                        job.tenant_id,
                        job.project_id,
                        job.kind,
                        job.status.value,
                        job.idempotency_key,
                        job.input_hash,
                        job.engine_version,
                        job.attempt,
                        job.actor_id,
                        None,
                        None,
                        "[]",
                        max_attempts,
                        None,
                    ),
                )
            except sqlite3.IntegrityError:
                row = conn.execute(
                    "SELECT * FROM jobs WHERE tenant_id=? AND project_id=? AND kind=? AND idempotency_key=?",
                    (tenant_id, project_id, kind, idempotency_key),
                ).fetchone()
                if row is None:
                    raise
                existing = _job_record(row)
                if (
                    existing.job.input_hash != input_hash
                    or existing.job.engine_version != engine_version
                    or existing.job.actor_id != actor_id
                ):
                    raise RuntimeError("IDEMPOTENCY_CONFLICT")
                return existing

            row = conn.execute("SELECT * FROM jobs WHERE job_id=?", (job.job_id,)).fetchone()
        return _job_record(row)

    def get_job(self, tenant_id: str, project_id: str, job_id: str) -> JobRecord | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM jobs WHERE tenant_id=? AND project_id=? AND job_id=?",
                (tenant_id, project_id, job_id),
            ).fetchone()
        return _job_record(row) if row else None

    def list_jobs(self, tenant_id: str, project_id: str) -> list[JobRecord]:
        if self.get_project(tenant_id, project_id) is None:
            raise LookupError("PROJECT_NOT_FOUND")
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM jobs WHERE tenant_id=? AND project_id=? ORDER BY job_id",
                (tenant_id, project_id),
            ).fetchall()
        return [_job_record(row) for row in rows]

    def claim_job(
        self,
        job_id: str,
        owner: str,
        now: datetime,
        lease_seconds: int = 60,
    ) -> JobRecord:
        if now.tzinfo is None:
            raise ValueError("now must be timezone-aware")
        if not owner:
            raise ValueError("owner is required")
        now_utc = now.astimezone(timezone.utc)
        expires = now_utc + timedelta(seconds=lease_seconds)
        with self.transaction() as conn:
            row = conn.execute("SELECT * FROM jobs WHERE job_id=?", (job_id,)).fetchone()
            if not row:
                raise LookupError("JOB_NOT_FOUND")
            record = _job_record(row)
            if record.job.status is JobStatus.CANCELLED:
                raise RuntimeError("JOB_CANCELLED")
            if record.job.status is JobStatus.SUCCEEDED:
                raise RuntimeError("JOB_ALREADY_SUCCEEDED")
            if record.job.status is JobStatus.OUTCOME_UNKNOWN:
                raise RuntimeError("JOB_RECONCILIATION_REQUIRED")

            live_lease = (
                record.job.status is JobStatus.RUNNING
                and record.job.lease_expires_at is not None
                and record.job.lease_expires_at > now_utc
            )
            if live_lease and record.job.lease_owner != owner:
                raise RuntimeError("JOB_LEASE_HELD")

            conn.execute(
                "UPDATE jobs SET status='RUNNING',lease_owner=?,lease_expires_at=?,last_error=NULL WHERE job_id=?",
                (owner, expires.isoformat(), job_id),
            )
            row = conn.execute("SELECT * FROM jobs WHERE job_id=?", (job_id,)).fetchone()
        return _job_record(row)

    def fail_job(self, job_id: str, owner: str, error_code: str) -> JobRecord:
        if not error_code:
            raise ValueError("error_code is required")
        with self.transaction() as conn:
            row = conn.execute("SELECT * FROM jobs WHERE job_id=?", (job_id,)).fetchone()
            if not row:
                raise LookupError("JOB_NOT_FOUND")
            record = _job_record(row)
            if record.job.status is not JobStatus.RUNNING or record.job.lease_owner != owner:
                raise RuntimeError("JOB_NOT_OWNED")
            conn.execute(
                "UPDATE jobs SET status='FAILED',lease_owner=NULL,lease_expires_at=NULL,last_error=? WHERE job_id=?",
                (error_code, job_id),
            )
            row = conn.execute("SELECT * FROM jobs WHERE job_id=?", (job_id,)).fetchone()
        return _job_record(row)

    def retry_job(self, tenant_id: str, project_id: str, job_id: str) -> JobRecord:
        with self.transaction() as conn:
            row = conn.execute(
                "SELECT * FROM jobs WHERE tenant_id=? AND project_id=? AND job_id=?",
                (tenant_id, project_id, job_id),
            ).fetchone()
            if not row:
                raise LookupError("JOB_NOT_FOUND")
            record = _job_record(row)
            if record.job.status is not JobStatus.FAILED:
                raise RuntimeError("JOB_NOT_RETRYABLE")
            if record.job.attempt >= record.max_attempts:
                raise RuntimeError("JOB_ATTEMPTS_EXHAUSTED")
            conn.execute(
                "UPDATE jobs SET status='QUEUED',attempt=attempt+1,lease_owner=NULL,lease_expires_at=NULL "
                "WHERE job_id=?",
                (job_id,),
            )
            row = conn.execute("SELECT * FROM jobs WHERE job_id=?", (job_id,)).fetchone()
        return _job_record(row)

    def complete_job(
        self,
        job_id: str,
        owner: str,
        artifact_ids: tuple[str, ...] = (),
    ) -> JobRecord:
        with self.transaction() as conn:
            row = conn.execute("SELECT * FROM jobs WHERE job_id=?", (job_id,)).fetchone()
            if not row:
                raise LookupError("JOB_NOT_FOUND")
            record = _job_record(row)
            if record.job.status is not JobStatus.RUNNING or record.job.lease_owner != owner:
                raise RuntimeError("JOB_NOT_OWNED")
            conn.execute(
                "UPDATE jobs SET status='SUCCEEDED',lease_owner=NULL,lease_expires_at=NULL,"
                "artifact_ids_json=?,last_error=NULL WHERE job_id=?",
                (json.dumps(list(artifact_ids)), job_id),
            )
            row = conn.execute("SELECT * FROM jobs WHERE job_id=?", (job_id,)).fetchone()
        return _job_record(row)

    def cancel_job(self, tenant_id: str, project_id: str, job_id: str) -> JobRecord:
        with self.transaction() as conn:
            row = conn.execute(
                "SELECT * FROM jobs WHERE tenant_id=? AND project_id=? AND job_id=?",
                (tenant_id, project_id, job_id),
            ).fetchone()
            if not row:
                raise LookupError("JOB_NOT_FOUND")
            record = _job_record(row)
            if record.job.status is JobStatus.CANCELLED:
                return record
            if record.job.status is JobStatus.SUCCEEDED:
                raise RuntimeError("JOB_ALREADY_SUCCEEDED")
            conn.execute(
                "UPDATE jobs SET status='CANCELLED',lease_owner=NULL,lease_expires_at=NULL WHERE job_id=?",
                (job_id,),
            )
            row = conn.execute("SELECT * FROM jobs WHERE job_id=?", (job_id,)).fetchone()
        return _job_record(row)

    def reconcile_expired_leases(self, now: datetime) -> list[JobRecord]:
        """Expired native/worker writes are ambiguous; never retry them blindly."""
        if now.tzinfo is None:
            raise ValueError("now must be timezone-aware")
        now_s = now.astimezone(timezone.utc).isoformat()
        with self.transaction() as conn:
            rows = conn.execute(
                "SELECT job_id FROM jobs WHERE status='RUNNING' AND lease_expires_at IS NOT NULL "
                "AND lease_expires_at<=?",
                (now_s,),
            ).fetchall()
            ids = [row["job_id"] for row in rows]
            for job_id in ids:
                conn.execute(
                    "UPDATE jobs SET status='OUTCOME_UNKNOWN',lease_owner=NULL,lease_expires_at=NULL,"
                    "last_error='LEASE_EXPIRED_RECONCILIATION_REQUIRED' WHERE job_id=?",
                    (job_id,),
                )
            result = [
                _job_record(conn.execute("SELECT * FROM jobs WHERE job_id=?", (job_id,)).fetchone())
                for job_id in ids
            ]
        return result

    def pending_outbox(self, tenant_id: str, project_id: str) -> list[dict[str, object]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT event_id,event_type,payload_json,created_at FROM outbox "
                "WHERE tenant_id=? AND project_id=? AND delivered=0 ORDER BY created_at,event_id",
                (tenant_id, project_id),
            ).fetchall()
        return [
            {
                "event_id": row["event_id"],
                "event_type": row["event_type"],
                "payload": json.loads(row["payload_json"]),
                "created_at": row["created_at"],
            }
            for row in rows
        ]

    def mark_outbox_delivered(self, event_id: str) -> None:
        with self.transaction() as conn:
            updated = conn.execute(
                "UPDATE outbox SET delivered=1 WHERE event_id=? AND delivered=0",
                (event_id,),
            ).rowcount
            if not updated:
                raise LookupError("OUTBOX_EVENT_NOT_PENDING")


def _project(row: sqlite3.Row) -> Project:
    return Project(
        project_id=row["project_id"],
        tenant_id=row["tenant_id"],
        name=row["name"],
        stage=row["stage"],
        jurisdiction_profile_id=row["jurisdiction_profile_id"],
        baseline_set_id=row["baseline_set_id"],
        created_at=row["created_at"],
    )


def _revision(row: sqlite3.Row) -> Revision:
    return Revision(
        revision_id=row["revision_id"],
        project_id=row["project_id"],
        number=row["number"],
        parent_revision_id=row["parent_revision_id"],
        status=row["status"],
        snapshot_hash=row["snapshot_hash"],
        approval_refs=json.loads(row["approval_refs_json"]),
        created_at=row["created_at"],
    )


def _job_record(row: sqlite3.Row) -> JobRecord:
    job = Job(
        job_id=row["job_id"],
        project_id=row["project_id"],
        tenant_id=row["tenant_id"],
        kind=row["kind"],
        status=row["status"],
        idempotency_key=row["idempotency_key"],
        input_hash=row["input_hash"],
        engine_version=row["engine_version"],
        attempt=row["attempt"],
        actor_id=row["actor_id"],
        lease_owner=row["lease_owner"],
        lease_expires_at=row["lease_expires_at"],
        artifact_ids=json.loads(row["artifact_ids_json"]),
    )
    return JobRecord(job=job, max_attempts=row["max_attempts"], last_error=row["last_error"])
