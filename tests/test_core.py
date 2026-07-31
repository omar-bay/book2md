from __future__ import annotations

import json
from pathlib import Path

import fitz
import pytest
from PIL import Image

from book_to_md.cli import build_parser
from book_to_md.config import ConfigError, Settings
from book_to_md.markdown_builder import normalize_markdown
from book_to_md.models import Manifest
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

    assert output.read_text(encoding="utf-8") == (
        "# Extracted\n\n# Extracted\n\n<!-- Page 1 -->\n\n"
        "# Extracted\n\n# Extracted\n\n<!-- Page 2 -->\n"
    )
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

    assert output.read_text(encoding="utf-8") == (
        "# Extracted\n\n# Extracted\n\n<!-- Page 2 -->\n\n"
        "# Extracted\n\n# Extracted\n\n<!-- Page 3 -->\n"
    )
    assert [path.name for path in engine.calls] == [
        "page_0002_top.png", "page_0002_bottom.png",
        "page_0003_top.png", "page_0003_bottom.png",
    ]
    manifest = json.loads((tmp_path / "runs" / "sample" / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["page_range"] == [2, 3]
    assert [item["page_number"] for item in manifest["artifacts"]] == [2, 2, 3, 3]


def test_cli_img_per_page_defaults_and_parses() -> None:
    parser = build_parser()

    assert parser.parse_args(["book.pdf"]).img_per_page == 2
    assert parser.parse_args(["book.pdf", "--img-per-page", "4"]).img_per_page == 4

    with pytest.raises(SystemExit):
        parser.parse_args(["book.pdf", "--img-per-page", "0"])


def test_cli_help_is_available_without_a_pdf(capsys: pytest.CaptureFixture[str]) -> None:
    parser = build_parser()

    with pytest.raises(SystemExit) as error:
        parser.parse_args(["--help"])

    assert error.value.code == 0
    help_text = capsys.readouterr().out
    assert "usage: book-to-md" in help_text
    assert "--pages START-END" in help_text
    assert "--resume --retry-failed" in help_text
    assert "BOOK_TO_MD_OUTPUT_DIR" in help_text


def test_pipeline_splits_pages_into_configured_segments(tmp_path: Path) -> None:
    pdf = tmp_path / "sample.pdf"
    make_pdf(pdf)
    engine = FakeOCREngine("# Extracted")

    output = Pipeline(pdf, tmp_path / "runs", 72, engine, images_per_page=4).run()

    assert [path.name for path in engine.calls] == [
        "page_0001_part_01.png",
        "page_0001_part_02.png",
        "page_0001_part_03.png",
        "page_0001_part_04.png",
    ]
    image_paths = [tmp_path / "runs" / "sample" / "images" / path.name for path in engine.calls]
    with Image.open(image_paths[0]) as first_image:
        assert first_image.size == (200, 75)
    heights = []
    for path in image_paths:
        with Image.open(path) as image:
            heights.append(image.height)
    assert heights == [75, 75, 75, 75]
    manifest = json.loads((tmp_path / "runs" / "sample" / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["images_per_page"] == 4
    assert [item["segment_index"] for item in manifest["artifacts"]] == [0, 1, 2, 3]
    assert output.read_text(encoding="utf-8").endswith("<!-- Page 1 -->\n")


def test_resume_requires_the_same_images_per_page(tmp_path: Path) -> None:
    pdf = tmp_path / "sample.pdf"
    make_pdf(pdf)
    Pipeline(pdf, tmp_path / "runs", 72, FakeOCREngine("# First"), images_per_page=4).run()

    with pytest.raises(PipelineError, match="images-per-page"):
        Pipeline(pdf, tmp_path / "runs", 72, FakeOCREngine("# Second"), resume=True, images_per_page=2).run()

    second_engine = FakeOCREngine("# Second")
    Pipeline(pdf, tmp_path / "runs", 72, second_engine, resume=True, images_per_page=4).run()
    assert second_engine.calls == []


def test_legacy_manifest_defaults_to_two_images_per_page() -> None:
    manifest = Manifest.from_dict({
        "source_pdf": "sample.pdf",
        "book_name": "sample",
        "total_pages": 1,
        "artifacts": [],
    })

    assert manifest.images_per_page == 2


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
