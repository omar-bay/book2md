from __future__ import annotations

import json
import os
from pathlib import Path

from .models import Artifact, ArtifactStatus, Manifest


class ManifestStore:
    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self) -> Manifest:
        return Manifest.from_dict(json.loads(self.path.read_text(encoding="utf-8")))

    def save(self, manifest: Manifest) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps(manifest.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(temporary, self.path)

    def mark_processing(self, manifest: Manifest, artifact: Artifact) -> None:
        artifact.status = ArtifactStatus.PROCESSING
        artifact.attempts += 1
        artifact.error = None
        self.save(manifest)

    def mark_completed(self, manifest: Manifest, artifact: Artifact) -> None:
        artifact.status = ArtifactStatus.COMPLETED
        artifact.error = None
        self.save(manifest)

    def mark_failed(self, manifest: Manifest, artifact: Artifact, error: Exception) -> None:
        artifact.status = ArtifactStatus.FAILED
        artifact.error = str(error)
        self.save(manifest)
