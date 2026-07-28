from __future__ import annotations

import os
from pathlib import Path

import fitz
from PIL import Image

from .models import Artifact, Manifest, PageRange


def book_workspace(output_root: Path, pdf_path: Path) -> Path:
    return output_root / pdf_path.stem


def render_book(pdf_path: Path, workspace: Path, dpi: int, page_range: PageRange | None = None) -> Manifest:
    if not pdf_path.is_file():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")
    images_dir = workspace / "images"
    images_dir.mkdir(parents=True, exist_ok=True)
    document = fitz.open(pdf_path)
    try:
        total_pages = len(document)
        _validate_page_range(page_range, total_pages)
        start_page, end_page = page_range or (1, total_pages)
        manifest = Manifest(str(pdf_path.resolve()), pdf_path.stem, total_pages, page_range=page_range)
        for page_number in range(start_page, end_page + 1):
            page = document[page_number - 1]
            pixmap = page.get_pixmap(matrix=fitz.Matrix(dpi / 72, dpi / 72), alpha=False)
            with Image.frombytes("RGB", [pixmap.width, pixmap.height], pixmap.samples) as image:
                midpoint = image.height // 2
                save_half(image.crop((0, 0, image.width, midpoint)), images_dir / f"page_{page_number:04d}_top.png")
                save_half(image.crop((0, midpoint, image.width, image.height)), images_dir / f"page_{page_number:04d}_bottom.png")
            manifest.artifacts.extend(_artifacts_for_page(page_number, workspace))
        return manifest
    finally:
        document.close()


def _validate_page_range(page_range: PageRange | None, total_pages: int) -> None:
    if page_range is None:
        return
    start_page, end_page = page_range
    if start_page < 1 or end_page < start_page or end_page > total_pages:
        raise ValueError(f"page range must be between 1 and {total_pages}, with a valid start and end")


def _artifacts_for_page(page_number: int, workspace: Path) -> list[Artifact]:
    result = []
    for half in ("top", "bottom"):
        name = f"page_{page_number:04d}_{half}"
        result.append(Artifact(
            name=name,
            page_number=page_number,
            half=half,
            image_path=str(workspace / "images" / f"{name}.png"),
            raw_path=str(workspace / "ocr" / "raw" / f"{name}.txt"),
            markdown_path=str(workspace / "ocr" / "markdown" / f"{name}.md"),
        ))
    return result


def save_half(image: Image.Image, path: Path) -> None:
    temporary = path.with_suffix(".tmp.png")
    image.save(temporary, format="PNG")
    os.replace(temporary, path)
