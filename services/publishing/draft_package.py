"""Build three draft artifacts from one immutable snapshot."""
from __future__ import annotations

from pathlib import Path

from mep_contracts.stages import FileFormat

from engines.quantities.draft_schedule import write_xlsx
from engines.sheets.draft_dxf import write_dxf
from engines.sheets.draft_pdf import write_pdf
from services.publishing.model import DraftPackageManifest, DraftSnapshot, record_artifact


def build_draft_package(
    snapshot: DraftSnapshot,
    output_dir: str | Path,
    package_id: str,
) -> DraftPackageManifest:
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)

    dxf = root / "draft-plan.dxf"
    pdf = root / "draft-summary.pdf"
    xlsx = root / "draft-schedule.xlsx"

    write_dxf(snapshot, dxf)
    write_pdf(snapshot, pdf)
    write_xlsx(snapshot, xlsx)

    artifacts = (
        record_artifact(
            artifact_id=f"{package_id}-dxf",
            kind="draft-plan",
            file_format=FileFormat.DXF,
            file_path=dxf,
            relative_path=dxf.name,
            snapshot=snapshot,
        ),
        record_artifact(
            artifact_id=f"{package_id}-pdf",
            kind="draft-summary",
            file_format=FileFormat.PDF,
            file_path=pdf,
            relative_path=pdf.name,
            snapshot=snapshot,
        ),
        record_artifact(
            artifact_id=f"{package_id}-xlsx",
            kind="draft-schedule",
            file_format=FileFormat.XLSX,
            file_path=xlsx,
            relative_path=xlsx.name,
            snapshot=snapshot,
        ),
    )

    manifest = DraftPackageManifest(
        package_id=package_id,
        project_id=snapshot.project_id,
        revision_id=snapshot.revision_id,
        snapshot_id=snapshot.snapshot_id,
        snapshot_hash=snapshot.digest(),
        object_count=snapshot.object_count,
        artifacts=artifacts,
    )
    manifest.write_json(root / "manifest.json")
    return manifest
