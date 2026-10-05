"""Test-only HTTP adapter for the speculative browser integration slice.

Never deploy this server. It exists only under tests/e2e so the T-004 UI can be
exercised against real T-003 durable state before a production API contract is implemented.
"""
from __future__ import annotations

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from services.api.persistence import Store


class DemoState:
    def __init__(self, db_path: str | Path):
        self.store = Store(db_path)
        if self.store.get_project("tenant-demo", "project-demo") is None:
            self.store.create_project("tenant-demo", "project-demo", "Demo Office", "DESIGN")
            self.store.create_revision("tenant-demo", "project-demo", "rev-001", 1)
            self.store.enqueue_job("tenant-demo", "project-demo", "input-audit", "seed-job-0001")

    def jobs(self) -> list[dict[str, object]]:
        # Test-only read through the store's scoped API: known seeded IDs are surfaced by listing
        # the SQLite file directly nowhere in this adapter. Until T-003 has a list_jobs method,
        # expose the one deterministic seeded job through its idempotent enqueue path.
        job = self.store.enqueue_job("tenant-demo", "project-demo", "input-audit", "seed-job-0001")
        return [{
            "job_id": job.job_id,
            "kind": job.kind,
            "status": job.status,
            "progress_percent": 0,
            "message": "Synthetic input audit queued",
        }]


class Handler(BaseHTTPRequestHandler):
    state: DemoState

    def _json(self, status: int, payload: object) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Idempotency-Key")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Idempotency-Key")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/health":
            return self._json(200, {"status": "ok", "mode": "TEST_ONLY"})
        if path == "/projects/project-demo":
            project = self.state.store.get_project("tenant-demo", "project-demo")
            assert project is not None
            return self._json(200, {
                "project_id": project.project_id,
                "name": project.name,
                "stage": project.stage,
                "revision_id": "rev-001",
            })
        if path == "/projects/project-demo/baseline":
            return self._json(200, {
                "baseline_set_id": "baseline-demo-001",
                "status": "DRAFT",
                "non_regulatory_demo": True,
            })
        if path == "/projects/project-demo/jobs":
            return self._json(200, self.state.jobs())
        if path == "/projects/project-demo/review":
            return self._json(200, [])
        return self._json(404, {"code": "NOT_FOUND", "message": "test endpoint not found"})

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        if path == "/projects/project-demo/imports":
            length = int(self.headers.get("Content-Length", "0"))
            if length:
                self.rfile.read(length)
            job = self.state.store.enqueue_job(
                "tenant-demo", "project-demo", "input-audit", "browser-upload-demo-0001"
            )
            return self._json(202, {
                "job_id": job.job_id,
                "kind": job.kind,
                "status": job.status,
                "progress_percent": 0,
                "message": "Synthetic browser upload accepted by test adapter",
            })
        if path.startswith("/projects/project-demo/jobs/") and path.endswith("/cancel"):
            job_id = path.split("/")[-2]
            try:
                job = self.state.store.cancel_job("tenant-demo", "project-demo", job_id)
            except LookupError:
                return self._json(404, {"code": "JOB_NOT_FOUND", "message": "job not found"})
            return self._json(200, {
                "job_id": job.job_id,
                "kind": job.kind,
                "status": job.status,
                "progress_percent": 0,
                "message": "Cancelled by browser test",
            })
        return self._json(404, {"code": "NOT_FOUND", "message": "test endpoint not found"})

    def log_message(self, format: str, *args: object) -> None:
        return


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--db", default="/tmp/mep-spec-e2e.sqlite")
    args = parser.parse_args()
    Handler.state = DemoState(args.db)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"TEST_ONLY API http://127.0.0.1:{args.port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
