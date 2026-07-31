from __future__ import annotations

import os
from pathlib import Path
from typing import Callable

from .manifest import ManifestStore
from .markdown_builder import build_markdown
from .models import ArtifactStatus, PageRange
from .ocr_engine import DEFAULT_PROMPT, OCREngine
from .pdf_processor import book_workspace, render_book


class PipelineError(RuntimeError):
    pass


ProgressCallback = Callable[[int, int, str], None]


class Pipeline:
    def __init__(
        self,
        pdf_path: Path,
        output_root: Path,
        dpi: int,
        engine: OCREngine,
        resume: bool = False,
        retry_failed: bool = False,
        page_range: PageRange | None = None,
        images_per_page: int = 2,
    ) -> None:
        self.pdf_path = pdf_path.resolve()
        self.output_root = output_root.resolve()
        self.dpi = dpi
        self.engine = engine
        self.resume = resume
        self.retry_failed = retry_failed
        self.page_range = page_range
        self.images_per_page = images_per_page

    def run(self, progress: ProgressCallback | None = None) -> Path:
        if not isinstance(self.images_per_page, int) or self.images_per_page < 1:
            raise PipelineError("images_per_page must be greater than zero")
        workspace = book_workspace(self.output_root, self.pdf_path)
        manifest_path = workspace / "manifest.json"
        store = ManifestStore(manifest_path)
        if self.resume and manifest_path.is_file():
            manifest = store.load()
            if manifest.page_range != self.page_range:
                raise PipelineError("requested page range does not match the existing manifest")
            if manifest.images_per_page != self.images_per_page:
                raise PipelineError("requested images-per-page value does not match the existing manifest")
        else:
            try:
                manifest = render_book(
                    self.pdf_path,
                    workspace,
                    self.dpi,
                    self.page_range,
                    self.images_per_page,
                )
            except ValueError as error:
                raise PipelineError(str(error)) from error
            store.save(manifest)
        total = len(manifest.artifacts)
        for index, artifact in enumerate(manifest.artifacts, start=1):
            if artifact.status == ArtifactStatus.COMPLETED and Path(artifact.raw_path).is_file() and Path(artifact.markdown_path).is_file():
                continue
            if artifact.status == ArtifactStatus.FAILED and not self.retry_failed:
                raise PipelineError(f"Artifact previously failed: {artifact.name}; use --retry-failed")
            try:
                store.mark_processing(manifest, artifact)
                raw = self.engine.extract(Path(artifact.image_path), DEFAULT_PROMPT)
                _write_text(Path(artifact.raw_path), raw)
                _write_text(Path(artifact.markdown_path), raw)
                store.mark_completed(manifest, artifact)
                if progress:
                    progress(index, total, artifact.name)
            except Exception as error:
                store.mark_failed(manifest, artifact, error)
                raise PipelineError(f"OCR failed for {artifact.name}: {error}") from error
        if any(artifact.status != ArtifactStatus.COMPLETED for artifact in manifest.artifacts):
            raise PipelineError("Processing is incomplete")
        return build_markdown(manifest, workspace / f"{manifest.book_name}.md")


def _write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(content, encoding="utf-8")
    os.replace(temporary, path)
