from __future__ import annotations

import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from services.api.persistence import Store


class PlatformCoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "platform.sqlite"
        self.store = Store(self.db)
        self.store.create_project("tenant-a", "project-1", "Demo", "CONCEPT")

    def tearDown(self):
        self.tmp.cleanup()

    def test_project_survives_store_restart(self):
        again = Store(self.db)
        self.assertEqual(again.get_project("tenant-a", "project-1").name, "Demo")

    def test_cross_tenant_exact_id_is_not_visible(self):
        self.assertIsNone(self.store.get_project("tenant-b", "project-1"))
        with self.assertRaises(LookupError):
            self.store.enqueue_job("tenant-b", "project-1", "import", "idem-0001")

    def test_project_and_outbox_are_written_together(self):
        events = self.store.pending_outbox("tenant-a", "project-1")
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["event_type"], "ProjectCreated.v1")
        self.assertEqual(events[0]["payload"]["project_id"], "project-1")

    def test_job_idempotency_reuses_existing_record(self):
        a = self.store.enqueue_job("tenant-a", "project-1", "import", "idem-0001")
        b = self.store.enqueue_job("tenant-a", "project-1", "import", "idem-0001")
        self.assertEqual(a.job_id, b.job_id)

    def test_live_lease_blocks_second_worker_but_expired_lease_can_reconcile(self):
        job = self.store.enqueue_job("tenant-a", "project-1", "import", "idem-0002")
        t0 = datetime(2026, 10, 5, 12, 0, tzinfo=timezone.utc)
        claimed = self.store.claim_job(job.job_id, "worker-a", t0, lease_seconds=60)
        self.assertEqual(claimed.lease_owner, "worker-a")
        with self.assertRaisesRegex(RuntimeError, "JOB_LEASE_HELD"):
            self.store.claim_job(job.job_id, "worker-b", t0 + timedelta(seconds=30), lease_seconds=60)
        reclaimed = self.store.claim_job(job.job_id, "worker-b", t0 + timedelta(seconds=61), lease_seconds=60)
        self.assertEqual(reclaimed.lease_owner, "worker-b")

    def test_cancel_is_idempotent_and_clears_lease(self):
        job = self.store.enqueue_job("tenant-a", "project-1", "import", "idem-0003")
        t0 = datetime(2026, 10, 5, 12, 0, tzinfo=timezone.utc)
        self.store.claim_job(job.job_id, "worker-a", t0)
        a = self.store.cancel_job("tenant-a", "project-1", job.job_id)
        b = self.store.cancel_job("tenant-a", "project-1", job.job_id)
        self.assertEqual(a.status, "CANCELLED")
        self.assertEqual(b.status, "CANCELLED")
        self.assertIsNone(b.lease_owner)

    def test_revision_scope_and_parent_rule(self):
        self.store.create_revision("tenant-a", "project-1", "rev-1", 1)
        with self.assertRaises(ValueError):
            self.store.create_revision("tenant-a", "project-1", "rev-2", 2)
        with self.assertRaises(LookupError):
            self.store.create_revision("tenant-b", "project-1", "rev-x", 1)


if __name__ == "__main__":
    unittest.main()
