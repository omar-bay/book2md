from __future__ import annotations

import os
from pathlib import Path

import fitz
from PIL import Image

from .models import Artifact, Manifest, PageRange


def book_workspace(output_root: Path, pdf_path: Path) -> Path:
    return output_root / pdf_path.stem


def render_book(
    pdf_path: Path,
    workspace: Path,
    dpi: int,
    page_range: PageRange | None = None,
    images_per_page: int = 2,
) -> Manifest:
    if not pdf_path.is_file():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")
    if not isinstance(images_per_page, int) or images_per_page < 1:
        raise ValueError("images_per_page must be greater than zero")
    images_dir = workspace / "images"
    images_dir.mkdir(parents=True, exist_ok=True)
    document = fitz.open(pdf_path)
    try:
        total_pages = len(document)
        _validate_page_range(page_range, total_pages)
        start_page, end_page = page_range or (1, total_pages)
        manifest = Manifest(
            str(pdf_path.resolve()),
            pdf_path.stem,
            total_pages,
            page_range=page_range,
            images_per_page=images_per_page,
        )
        for page_number in range(start_page, end_page + 1):
            page = document[page_number - 1]
            pixmap = page.get_pixmap(matrix=fitz.Matrix(dpi / 72, dpi / 72), alpha=False)
            with Image.frombytes("RGB", [pixmap.width, pixmap.height], pixmap.samples) as image:
                if images_per_page > image.height:
                    raise ValueError("images_per_page cannot exceed the rendered page height")
                segment_names = _segment_names(images_per_page)
                for segment_index, segment_name in enumerate(segment_names):
                    top = image.height * segment_index // images_per_page
                    bottom = image.height * (segment_index + 1) // images_per_page
                    save_half(
                        image.crop((0, top, image.width, bottom)),
                        images_dir / f"page_{page_number:04d}_{segment_name}.png",
                    )
            manifest.artifacts.extend(_artifacts_for_page(page_number, workspace, images_per_page))
        return manifest
    finally:
        document.close()


def _validate_page_range(page_range: PageRange | None, total_pages: int) -> None:
    if page_range is None:
        return
    start_page, end_page = page_range
    if start_page < 1 or end_page < start_page or end_page > total_pages:
        raise ValueError(f"page range must be between 1 and {total_pages}, with a valid start and end")


def _artifacts_for_page(page_number: int, workspace: Path, images_per_page: int) -> list[Artifact]:
    result = []
    for segment_index, segment_name in enumerate(_segment_names(images_per_page)):
        name = f"page_{page_number:04d}_{segment_name}"
        result.append(Artifact(
            name=name,
            page_number=page_number,
            half=segment_name,
            image_path=str(workspace / "images" / f"{name}.png"),
            raw_path=str(workspace / "ocr" / "raw" / f"{name}.txt"),
            markdown_path=str(workspace / "ocr" / "markdown" / f"{name}.md"),
            segment_index=segment_index,
        ))
    return result


def _segment_names(images_per_page: int) -> tuple[str, ...]:
    if images_per_page == 2:
        return ("top", "bottom")
    return tuple(f"part_{index:02d}" for index in range(1, images_per_page + 1))


def save_half(image: Image.Image, path: Path) -> None:
    temporary = path.with_suffix(".tmp.png")
    image.save(temporary, format="PNG")
    os.replace(temporary, path)
