from __future__ import annotations

import importlib.util
import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path

HAVE_API = all(importlib.util.find_spec(name) for name in ("fastapi", "httpx", "multipart"))


@unittest.skipUnless(HAVE_API, "pinned speculative API dependencies are not installed")
class ApiContractTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "api.sqlite"
        os.environ["MEP_API_DB_PATH"] = str(self.db)
        self.artifact_root = Path(self.tmp.name) / "artifacts"
        os.environ["MEP_ARTIFACT_ROOT"] = str(self.artifact_root)
        os.environ["MEP_API_CORS_ORIGINS"] = "http://127.0.0.1:5173"

        from services.api import dependencies
        dependencies.get_config.cache_clear()
        dependencies.get_store.cache_clear()
        dependencies.get_artifact_index.cache_clear()
        self.store = dependencies.get_store()

        from fastapi.testclient import TestClient
        from services.api.app import create_app

        self.client = TestClient(create_app())
        self.headers = {"X-Tenant-Id": "tenant-a"}

    def tearDown(self):
        self.tmp.cleanup()

    def test_project_revision_conflict_and_cross_tenant_hiding(self):
        created = self.client.post(
            "/projects",
            headers=self.headers,
            json={"name": "Office", "stage": "DESIGN"},
        )
        self.assertEqual(created.status_code, 201)
        project = created.json()

        get = self.client.get(f"/projects/{project['project_id']}", headers=self.headers)
        self.assertEqual(get.status_code, 200)
        self.assertEqual(get.json()["revision_id"], project["revision_id"])

        hidden = self.client.get(
            f"/projects/{project['project_id']}",
            headers={"X-Tenant-Id": "tenant-b"},
        )
        self.assertEqual(hidden.status_code, 404)

        stale = self.client.post(
            f"/projects/{project['project_id']}/revisions",
            headers=self.headers,
            json={"expected_parent_revision_id": "rev_stale"},
        )
        self.assertEqual(stale.status_code, 409)
        self.assertEqual(stale.json()["detail"]["code"], "REVISION_CONFLICT")

    def test_import_requires_idempotency_and_reuses_job(self):
        project = self.client.post(
            "/projects",
            headers=self.headers,
            json={"name": "Office", "stage": "DESIGN"},
        ).json()
        url = f"/projects/{project['project_id']}/imports"

        missing_key = self.client.post(
            url,
            headers=self.headers,
            files={"file": ("sample.dxf", b"0\nEOF\n", "application/dxf")},
        )
        self.assertEqual(missing_key.status_code, 400)

        headers = {**self.headers, "Idempotency-Key": "upload-0001"}
        first = self.client.post(
            url,
            headers=headers,
            files={"file": ("sample.dxf", b"0\nEOF\n", "application/dxf")},
        )
        second = self.client.post(
            url,
            headers=headers,
            files={"file": ("sample.dxf", b"0\nEOF\n", "application/dxf")},
        )
        self.assertEqual(first.status_code, 202)
        self.assertEqual(second.status_code, 202)
        self.assertEqual(first.json()["job_id"], second.json()["job_id"])

        jobs = self.client.get(
            f"/projects/{project['project_id']}/jobs",
            headers=self.headers,
        )
        self.assertEqual(len(jobs.json()), 1)

    def test_failed_job_can_retry_through_api_without_new_identity(self):
        project = self.client.post(
            "/projects",
            headers=self.headers,
            json={"name": "Retry Office", "stage": "DESIGN"},
        ).json()
        created = self.store.enqueue_job("tenant-a", project["project_id"], "input-audit", "retry-0001")
        from datetime import datetime, timezone
        claimed = self.store.claim_job(created.job_id, "worker-a", datetime.now(timezone.utc))
        self.store.fail_job(claimed.job_id, "worker-a", "TRANSIENT_IO")

        response = self.client.post(
            f"/projects/{project['project_id']}/jobs/{created.job_id}/retry",
            headers=self.headers,
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["job_id"], created.job_id)
        self.assertEqual(payload["status"], "QUEUED")
        self.assertEqual(payload["attempt_count"], 1)
        self.assertEqual(payload["max_attempts"], 3)

    def test_artifacts_are_tenant_scoped_hash_verified_and_downloadable(self):
        project = self.client.post(
            "/projects",
            headers=self.headers,
            json={"name": "Artifact Office", "stage": "DESIGN"},
        ).json()
        package_root = self.artifact_root / "tenant-a" / project["project_id"] / "pkg-1"
        package_root.mkdir(parents=True)
        payload = b"DRAFT OUTPUT\n"
        artifact_path = package_root / "draft-output.txt"
        artifact_path.write_bytes(payload)
        digest = "sha256:" + hashlib.sha256(payload).hexdigest()
        manifest = {
            "package_id": "pkg-1",
            "project_id": project["project_id"],
            "revision_id": project["revision_id"],
            "snapshot_id": "snap-1",
            "artifacts": [
                {
                    "artifact_id": "artifact-1",
                    "file_format": "TXT",
                    "relative_path": "draft-output.txt",
                    "sha256": digest,
                    "size_bytes": len(payload),
                    "draft": True,
                }
            ],
        }
        (package_root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

        listed = self.client.get(
            f"/projects/{project['project_id']}/artifacts",
            headers=self.headers,
        )
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(listed.json()[0]["artifact_id"], "artifact-1")
        self.assertTrue(listed.json()[0]["draft"])

        hidden = self.client.get(
            f"/projects/{project['project_id']}/artifacts",
            headers={"X-Tenant-Id": "tenant-b"},
        )
        self.assertEqual(hidden.status_code, 404)

        downloaded = self.client.get(
            f"/projects/{project['project_id']}/artifacts/artifact-1/download",
            headers=self.headers,
        )
        self.assertEqual(downloaded.status_code, 200)
        self.assertEqual(downloaded.content, payload)

        artifact_path.write_bytes(b"TAMPERED")
        tampered = self.client.get(
            f"/projects/{project['project_id']}/artifacts",
            headers=self.headers,
        )
        self.assertEqual(tampered.status_code, 409)
        self.assertEqual(tampered.json()["detail"]["code"], "ARTIFACT_INDEX_INVALID")

    def test_upload_limit_is_explicit(self):
        os.environ["MEP_API_MAX_UPLOAD_BYTES"] = "4"
        from services.api import dependencies
        dependencies.get_config.cache_clear()
        dependencies.get_store.cache_clear()
        dependencies.get_artifact_index.cache_clear()
        from fastapi.testclient import TestClient
        from services.api.app import create_app

        limited = TestClient(create_app())
        project = limited.post(
            "/projects",
            headers=self.headers,
            json={"name": "Tiny", "stage": "CONCEPT"},
        ).json()
        response = limited.post(
            f"/projects/{project['project_id']}/imports",
            headers={**self.headers, "Idempotency-Key": "upload-0002"},
            files={"file": ("too-big.dxf", b"12345", "application/dxf")},
        )
        self.assertEqual(response.status_code, 413)
        self.assertEqual(response.json()["detail"]["code"], "UPLOAD_TOO_LARGE")


if __name__ == "__main__":
    unittest.main()
