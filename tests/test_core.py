from __future__ import annotations

import json
from pathlib import Path

import fitz
import pytest

from book_to_md.config import ConfigError, Settings
from book_to_md.markdown_builder import normalize_markdown
from book_to_md.ocr_engine import FakeOCREngine
from book_to_md.pipeline import Pipeline, PipelineError


def make_pdf(path: Path, pages: int = 1) -> None:
    document = fitz.open()
    for number in range(pages):
        page = document.new_page(width=200, height=300)
        page.insert_text((20, 40), f"Page {number + 1} top")
        page.insert_text((20, 260), f"Page {number + 1} bottom")
    document.save(path)
    document.close()


def test_pipeline_creates_ordered_resumable_artifacts(tmp_path: Path) -> None:
    pdf = tmp_path / "sample.pdf"
    make_pdf(pdf, pages=2)
    engine = FakeOCREngine("# Extracted")

    output = Pipeline(pdf, tmp_path / "runs", 72, engine).run()

    assert output.read_text(encoding="utf-8") == "# Extracted\n\n# Extracted\n\n# Extracted\n\n# Extracted\n"
    assert [path.name for path in engine.calls] == [
        "page_0001_top.png", "page_0001_bottom.png",
        "page_0002_top.png", "page_0002_bottom.png",
    ]
    manifest = json.loads((tmp_path / "runs" / "sample" / "manifest.json").read_text(encoding="utf-8"))
    assert all(item["status"] == "completed" for item in manifest["artifacts"])
    assert (tmp_path / "runs" / "sample" / "ocr" / "raw" / "page_0001_top.txt").is_file()


def test_resume_skips_completed_artifacts(tmp_path: Path) -> None:
    pdf = tmp_path / "sample.pdf"
    make_pdf(pdf)
    first_engine = FakeOCREngine("# First")
    Pipeline(pdf, tmp_path / "runs", 72, first_engine).run()

    second_engine = FakeOCREngine("# Second")
    Pipeline(pdf, tmp_path / "runs", 72, second_engine, resume=True).run()

    assert second_engine.calls == []


def test_pipeline_processes_only_selected_pages(tmp_path: Path) -> None:
    pdf = tmp_path / "sample.pdf"
    make_pdf(pdf, pages=4)
    engine = FakeOCREngine("# Extracted")

    output = Pipeline(pdf, tmp_path / "runs", 72, engine, page_range=(2, 3)).run()

    assert output.read_text(encoding="utf-8") == "# Extracted\n\n# Extracted\n\n# Extracted\n\n# Extracted\n"
    assert [path.name for path in engine.calls] == [
        "page_0002_top.png", "page_0002_bottom.png",
        "page_0003_top.png", "page_0003_bottom.png",
    ]
    manifest = json.loads((tmp_path / "runs" / "sample" / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["page_range"] == [2, 3]
    assert [item["page_number"] for item in manifest["artifacts"]] == [2, 2, 3, 3]


def test_pipeline_rejects_page_range_outside_pdf(tmp_path: Path) -> None:
    pdf = tmp_path / "sample.pdf"
    make_pdf(pdf, pages=2)

    with pytest.raises(PipelineError, match="page range"):
        Pipeline(pdf, tmp_path / "runs", 72, FakeOCREngine("# Extracted"), page_range=(2, 3)).run()


def test_resume_requires_the_same_page_range(tmp_path: Path) -> None:
    pdf = tmp_path / "sample.pdf"
    make_pdf(pdf, pages=3)
    Pipeline(pdf, tmp_path / "runs", 72, FakeOCREngine("# First"), page_range=(1, 2)).run()

    with pytest.raises(PipelineError, match="does not match"):
        Pipeline(pdf, tmp_path / "runs", 72, FakeOCREngine("# Second"), resume=True, page_range=(2, 3)).run()

    second_engine = FakeOCREngine("# Second")
    Pipeline(pdf, tmp_path / "runs", 72, second_engine, resume=True, page_range=(1, 2)).run()
    assert second_engine.calls == []


def test_normalize_markdown_collapses_blank_lines() -> None:
    assert normalize_markdown("  title  \n\n\nbody\n\n") == "  title\n\nbody\n"


def test_invalid_configuration_is_rejected() -> None:
    try:
        Settings().with_overrides(dpi=0)
    except ConfigError as error:
        assert "greater than zero" in str(error)
    else:
        raise AssertionError("expected ConfigError")
