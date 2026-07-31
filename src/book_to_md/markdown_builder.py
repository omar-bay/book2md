from __future__ import annotations

import os
from pathlib import Path

from .models import Artifact, Manifest


def normalize_markdown(text: str) -> str:
    lines = [line.rstrip() for line in text.replace("\r\n", "\n").split("\n")]
    result: list[str] = []
    blank = False
    for line in lines:
        if not line.strip():
            if not blank and result:
                result.append("")
            blank = True
            continue
        result.append(line)
        blank = False
    return "\n".join(result).strip("\n") + "\n"


def build_markdown(manifest: Manifest, output_path: Path) -> Path:
    parts: list[str] = []
    current_page: int | None = None
    for artifact in sorted(manifest.artifacts, key=_artifact_sort_key):
        if current_page is not None and artifact.page_number != current_page:
            parts.append(f"<!-- Page {current_page} -->")
        current_page = artifact.page_number
        markdown_path = Path(artifact.markdown_path)
        if not markdown_path.is_file():
            raise FileNotFoundError(f"Missing Markdown artifact: {markdown_path}")
        content = markdown_path.read_text(encoding="utf-8").strip()
        if content:
            parts.append(content)
    if current_page is not None:
        parts.append(f"<!-- Page {current_page} -->")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = output_path.with_suffix(".tmp")
    temporary.write_text(normalize_markdown("\n\n".join(parts)), encoding="utf-8")
    os.replace(temporary, output_path)
    return output_path


def _artifact_sort_key(artifact: Artifact) -> tuple[int, int]:
    if artifact.segment_index == 0 and artifact.half in {"top", "bottom"}:
        segment_index = 0 if artifact.half == "top" else 1
    else:
        segment_index = artifact.segment_index
    return artifact.page_number, segment_index
