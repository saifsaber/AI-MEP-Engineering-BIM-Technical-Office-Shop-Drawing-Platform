from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

HAVE_API = all(importlib.util.find_spec(name) for name in ("fastapi", "httpx", "multipart"))


@unittest.skipUnless(HAVE_API, "pinned API dependencies are not installed")
class ApiContractTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "api.sqlite"
        self.artifact_root = Path(self.tmp.name) / "artifacts"
        os.environ["MEP_API_DB_PATH"] = str(self.db)
        os.environ["MEP_ARTIFACT_ROOT"] = str(self.artifact_root)
        os.environ["MEP_API_CORS_ORIGINS"] = "http://127.0.0.1:5173"
        os.environ.pop("MEP_API_MAX_UPLOAD_BYTES", None)

        from services.api import dependencies
        dependencies.get_config.cache_clear()
        dependencies.get_store.cache_clear()
        dependencies.get_artifact_index.cache_clear()
        self.store = dependencies.get_store()

        from fastapi.testclient import TestClient
        from services.api.app import create_app

        self.client = TestClient(create_app())
        self.read_headers = {"X-Tenant-Id": "tenant-a"}
        self.write_headers = {
            "X-Tenant-Id": "tenant-a",
            "X-Actor-Id": "actor-a",
        }

    def tearDown(self):
        self.tmp.cleanup()

    def create_project(self, name: str = "Office") -> dict:
        response = self.client.post(
            "/projects",
            headers=self.write_headers,
            json={"name": name, "stage": "DETAILED_DESIGN"},
        )
        self.assertEqual(response.status_code, 201)
        return response.json()

    def test_project_revision_conflict_cross_tenant_hiding_and_uniform_errors(self):
        view = self.create_project()
        project = view["project"]
        head = view["head_revision"]

        fetched = self.client.get(
            f"/projects/{project['project_id']}",
            headers=self.read_headers,
        )
        self.assertEqual(fetched.status_code, 200)
        self.assertEqual(fetched.json()["project"]["project_id"], project["project_id"])
        self.assertEqual(fetched.json()["head_revision"]["revision_id"], head["revision_id"])

        hidden = self.client.get(
            f"/projects/{project['project_id']}",
            headers={"X-Tenant-Id": "tenant-b"},
        )
        self.assertEqual(hidden.status_code, 404)
        self.assertEqual(hidden.json(), {"code": "PROJECT_NOT_FOUND", "message": "project not found", "details": None})

        stale = self.client.post(
            f"/projects/{project['project_id']}/revisions",
            headers=self.write_headers,
            json={"expected_parent_revision_id": "rev_stale"},
        )
        self.assertEqual(stale.status_code, 409)
        self.assertEqual(stale.json()["code"], "REVISION_CONFLICT")

    def test_write_requires_actor_and_unknown_fields_are_rejected(self):
        missing_actor = self.client.post(
            "/projects",
            headers=self.read_headers,
            json={"name": "No Actor", "stage": "DETAILED_DESIGN"},
        )
        self.assertEqual(missing_actor.status_code, 401)
        self.assertEqual(missing_actor.json()["code"], "ACTOR_REQUIRED")

        extra = self.client.post(
            "/projects",
            headers=self.write_headers,
            json={"name": "Extra", "stage": "DETAILED_DESIGN", "is_admin": True},
        )
        self.assertEqual(extra.status_code, 422)
        self.assertEqual(extra.json()["code"], "VALIDATION_ERROR")

    def test_import_idempotency_reuses_same_content_and_rejects_key_reuse_for_different_content(self):
        project_id = self.create_project()["project"]["project_id"]
        url = f"/projects/{project_id}/imports"

        missing_key = self.client.post(
            url,
            headers=self.write_headers,
            files={"file": ("sample.dxf", b"0\nEOF\n", "application/dxf")},
        )
        self.assertEqual(missing_key.status_code, 400)
        self.assertEqual(missing_key.json()["code"], "IDEMPOTENCY_KEY_REQUIRED")

        headers = {**self.write_headers, "Idempotency-Key": "upload-0001"}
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
        self.assertEqual(first.json()["job"]["job_id"], second.json()["job"]["job_id"])
        self.assertEqual(first.json()["job"]["input_hash"], first.json()["sha256"])

        conflict = self.client.post(
            url,
            headers=headers,
            files={"file": ("different.dxf", b"DIFFERENT", "application/dxf")},
        )
        self.assertEqual(conflict.status_code, 409)
        self.assertEqual(conflict.json()["code"], "IDEMPOTENCY_CONFLICT")

        jobs = self.client.get(
            f"/projects/{project_id}/jobs",
            headers=self.read_headers,
        )
        self.assertEqual(jobs.status_code, 200)
        self.assertEqual(len(jobs.json()), 1)

    def test_failed_job_can_retry_without_new_identity(self):
        project_id = self.create_project("Retry Office")["project"]["project_id"]
        record = self.store.enqueue_job(
            tenant_id="tenant-a",
            project_id=project_id,
            kind="input-audit",
            idempotency_key="retry-0001",
            input_hash="sha256:" + "3" * 64,
            engine_version="input-audit/0.1.0-spec",
            actor_id="actor-a",
        )
        claimed = self.store.claim_job(
            record.job.job_id,
            "worker-a",
            datetime.now(timezone.utc),
        )
        self.store.fail_job(claimed.job.job_id, "worker-a", "TRANSIENT_IO")

        response = self.client.post(
            f"/projects/{project_id}/jobs/{record.job.job_id}/retry",
            headers=self.write_headers,
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["job"]["job_id"], record.job.job_id)
        self.assertEqual(payload["job"]["status"], "QUEUED")
        self.assertEqual(payload["job"]["attempt"], 2)
        self.assertFalse(payload["retryable"])

    def test_artifacts_are_canonical_tenant_scoped_hash_verified_and_downloadable(self):
        view = self.create_project("Artifact Office")
        project_id = view["project"]["project_id"]
        revision_id = view["head_revision"]["revision_id"]

        package_root = self.artifact_root / "tenant-a" / project_id / "pkg-1"
        package_root.mkdir(parents=True)
        payload = b"%PDF-1.4\nDRAFT\n"
        artifact_path = package_root / "draft-output.pdf"
        artifact_path.write_bytes(payload)
        digest = "sha256:" + hashlib.sha256(payload).hexdigest()
        manifest = {
            "package_id": "pkg-1",
            "project_id": project_id,
            "revision_id": revision_id,
            "snapshot_id": "snap-1",
            "artifacts": [
                {
                    "artifact_id": "artifact-1",
                    "kind": "draft-summary",
                    "file_format": "PDF",
                    "sha256": digest,
                    "size_bytes": len(payload),
                    "draft": True,
                    "approval_refs": [],
                    "source_object_ids": [],
                    "relative_path": "draft-output.pdf",
                }
            ],
        }
        (package_root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

        listed = self.client.get(
            f"/projects/{project_id}/artifacts",
            headers=self.read_headers,
        )
        self.assertEqual(listed.status_code, 200)
        artifact = listed.json()[0]["artifact"]
        self.assertEqual(artifact["artifact_id"], "artifact-1")
        self.assertTrue(artifact["draft"])
        self.assertEqual(artifact["project_id"], project_id)
        self.assertEqual(artifact["revision_id"], revision_id)

        hidden = self.client.get(
            f"/projects/{project_id}/artifacts",
            headers={"X-Tenant-Id": "tenant-b"},
        )
        self.assertEqual(hidden.status_code, 404)

        downloaded = self.client.get(
            f"/projects/{project_id}/artifacts/artifact-1/download",
            headers=self.read_headers,
        )
        self.assertEqual(downloaded.status_code, 200)
        self.assertEqual(downloaded.content, payload)

        artifact_path.write_bytes(b"TAMPERED")
        tampered = self.client.get(
            f"/projects/{project_id}/artifacts",
            headers=self.read_headers,
        )
        self.assertEqual(tampered.status_code, 409)
        self.assertEqual(tampered.json()["code"], "ARTIFACT_INDEX_INVALID")

    def test_upload_limit_is_explicit(self):
        os.environ["MEP_API_MAX_UPLOAD_BYTES"] = "4"
        from services.api import dependencies
        dependencies.get_config.cache_clear()
        dependencies.get_store.cache_clear()
        dependencies.get_artifact_index.cache_clear()

        from fastapi.testclient import TestClient
        from services.api.app import create_app

        limited = TestClient(create_app())
        created = limited.post(
            "/projects",
            headers=self.write_headers,
            json={"name": "Tiny", "stage": "CONCEPT"},
        ).json()
        project_id = created["project"]["project_id"]
        response = limited.post(
            f"/projects/{project_id}/imports",
            headers={**self.write_headers, "Idempotency-Key": "upload-0002"},
            files={"file": ("too-big.dxf", b"12345", "application/dxf")},
        )
        self.assertEqual(response.status_code, 413)
        self.assertEqual(response.json()["code"], "UPLOAD_TOO_LARGE")


if __name__ == "__main__":
    unittest.main()
