from __future__ import annotations

import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from mep_contracts.core import JobStatus, RevisionStatus
from services.api.persistence import Store

H1 = "sha256:" + "1" * 64
H2 = "sha256:" + "2" * 64
T0 = datetime(2026, 10, 6, 6, 0, tzinfo=timezone.utc)


class PlatformCoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "platform.sqlite"
        self.store = Store(self.db)
        self.project, self.rev1 = self.store.create_project_with_revision(
            tenant_id="tenant-a",
            project_id="project-1",
            name="Demo",
            stage="CONCEPT",
            revision_id="rev-1",
            actor_id="actor-a",
            created_at=T0,
        )

    def tearDown(self):
        self.tmp.cleanup()

    def enqueue(self, key: str, input_hash: str = H1):
        return self.store.enqueue_job(
            tenant_id="tenant-a",
            project_id="project-1",
            kind="input-audit",
            idempotency_key=key,
            input_hash=input_hash,
            engine_version="input-audit/0.1.0-spec",
            actor_id="actor-a",
        )

    def test_project_and_revision_survive_restart_as_canonical_contracts(self):
        again = Store(self.db)
        project = again.get_project("tenant-a", "project-1")
        revision = again.latest_revision("tenant-a", "project-1")
        self.assertEqual(project, self.project)
        self.assertEqual(revision, self.rev1)
        self.assertEqual(revision.status, RevisionStatus.DRAFT)

    def test_cross_tenant_exact_id_is_not_visible(self):
        self.assertIsNone(self.store.get_project("tenant-b", "project-1"))
        with self.assertRaisesRegex(LookupError, "PROJECT_NOT_FOUND"):
            self.store.enqueue_job(
                tenant_id="tenant-b",
                project_id="project-1",
                kind="input-audit",
                idempotency_key="idem-0001",
                input_hash=H1,
                engine_version="input-audit/0.1.0-spec",
                actor_id="actor-b",
            )

    def test_project_revision_and_outbox_are_written_together(self):
        events = self.store.pending_outbox("tenant-a", "project-1")
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["event_type"], "ProjectCreated.v1")
        payload = events[0]["payload"]
        self.assertEqual(payload["project"]["project_id"], "project-1")
        self.assertEqual(payload["revision"]["revision_id"], "rev-1")
        self.assertEqual(payload["actor_id"], "actor-a")

    def test_job_idempotency_reuses_same_input_but_rejects_different_input(self):
        a = self.enqueue("idem-0001", H1)
        b = self.enqueue("idem-0001", H1)
        self.assertEqual(a.job.job_id, b.job.job_id)
        with self.assertRaisesRegex(RuntimeError, "IDEMPOTENCY_CONFLICT"):
            self.enqueue("idem-0001", H2)

    def test_live_lease_blocks_second_worker_and_expiry_becomes_outcome_unknown(self):
        job = self.enqueue("idem-0002")
        claimed = self.store.claim_job(job.job.job_id, "worker-a", T0, lease_seconds=60)
        self.assertEqual(claimed.job.status, JobStatus.RUNNING)
        self.assertEqual(claimed.job.lease_owner, "worker-a")

        with self.assertRaisesRegex(RuntimeError, "JOB_LEASE_HELD"):
            self.store.claim_job(job.job.job_id, "worker-b", T0 + timedelta(seconds=30), lease_seconds=60)

        reconciled = self.store.reconcile_expired_leases(T0 + timedelta(seconds=61))
        self.assertEqual(len(reconciled), 1)
        self.assertEqual(reconciled[0].job.status, JobStatus.OUTCOME_UNKNOWN)
        self.assertEqual(reconciled[0].last_error, "LEASE_EXPIRED_RECONCILIATION_REQUIRED")

        with self.assertRaisesRegex(RuntimeError, "JOB_RECONCILIATION_REQUIRED"):
            self.store.claim_job(job.job.job_id, "worker-b", T0 + timedelta(seconds=62), lease_seconds=60)

    def test_cancel_is_idempotent_and_clears_lease(self):
        job = self.enqueue("idem-0003")
        self.store.claim_job(job.job.job_id, "worker-a", T0)
        a = self.store.cancel_job("tenant-a", "project-1", job.job.job_id)
        b = self.store.cancel_job("tenant-a", "project-1", job.job.job_id)
        self.assertEqual(a.job.status, JobStatus.CANCELLED)
        self.assertEqual(b.job.status, JobStatus.CANCELLED)
        self.assertIsNone(b.job.lease_owner)

    def test_fail_retry_and_attempt_cap_survive_restart_without_new_identity(self):
        record = self.enqueue("idem-0004")
        job_id = record.job.job_id

        first = self.store.claim_job(job_id, "worker-a", T0)
        self.assertEqual(first.job.attempt, 1)
        failed = self.store.fail_job(job_id, "worker-a", "TRANSIENT_IO")
        self.assertEqual(failed.job.status, JobStatus.FAILED)
        self.assertEqual(failed.last_error, "TRANSIENT_IO")

        restarted = Store(self.db)
        retry = restarted.retry_job("tenant-a", "project-1", job_id)
        self.assertEqual(retry.job.job_id, job_id)
        self.assertEqual(retry.job.status, JobStatus.QUEUED)
        self.assertEqual(retry.job.attempt, 2)

        restarted.claim_job(job_id, "worker-b", T0 + timedelta(minutes=1))
        restarted.fail_job(job_id, "worker-b", "TRANSIENT_IO")
        third = restarted.retry_job("tenant-a", "project-1", job_id)
        self.assertEqual(third.job.attempt, 3)

        restarted.claim_job(job_id, "worker-c", T0 + timedelta(minutes=2))
        restarted.fail_job(job_id, "worker-c", "TRANSIENT_IO")
        with self.assertRaisesRegex(RuntimeError, "JOB_ATTEMPTS_EXHAUSTED"):
            restarted.retry_job("tenant-a", "project-1", job_id)

    def test_revision_optimistic_concurrency(self):
        rev2 = self.store.create_revision(
            tenant_id="tenant-a",
            project_id="project-1",
            revision_id="rev-2",
            expected_parent_revision_id="rev-1",
            actor_id="actor-a",
            created_at=T0 + timedelta(minutes=1),
        )
        self.assertEqual(rev2.number, 2)
        self.assertEqual(rev2.parent_revision_id, "rev-1")

        with self.assertRaisesRegex(RuntimeError, "REVISION_CONFLICT"):
            self.store.create_revision(
                tenant_id="tenant-a",
                project_id="project-1",
                revision_id="rev-3",
                expected_parent_revision_id="rev-1",
                actor_id="actor-a",
                created_at=T0 + timedelta(minutes=2),
            )

    def test_migrations_are_versioned_and_idempotent(self):
        Store(self.db)
        with self.store._connect() as connection:
            rows = connection.execute(
                "SELECT migration_id FROM schema_migrations ORDER BY migration_id"
            ).fetchall()
        self.assertEqual(
            [row["migration_id"] for row in rows],
            [
                "0001_speculative_core.sql",
                "0002_job_attempts.sql",
                "0003_workflow_trace.sql",
            ],
        )


if __name__ == "__main__":
    unittest.main()
