from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .config import ConfigError, Settings
from .models import PageRange
from .ocr_engine import OllamaOCREngine
from .pipeline import Pipeline, PipelineError


def parse_page_range(value: str) -> PageRange:
    try:
        start_text, end_text = value.split("-", maxsplit=1)
        start_page = int(start_text)
        end_page = int(end_text)
    except (ValueError, AttributeError) as error:
        raise argparse.ArgumentTypeError("pages must use START-END format") from error
    if start_page < 1 or end_page < start_page:
        raise argparse.ArgumentTypeError("pages must be a valid 1-based range")
    return start_page, end_page


def parse_positive_int(value: str) -> int:
    try:
        result = int(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("value must be an integer") from error
    if result < 1:
        raise argparse.ArgumentTypeError("value must be greater than zero")
    return result


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="book-to-md",
        description="Convert a PDF book into Markdown with local Ollama OCR.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "examples:\n"
            "  book-to-md book.pdf\n"
            "  book-to-md book.pdf --pages 10-20 --img-per-page 4\n"
            "  book-to-md book.pdf --resume --retry-failed\n\n"
            "environment:\n"
            "  OLLAMA_MODEL       vision-capable Ollama model name\n"
            "  OLLAMA_BASE_URL    Ollama API URL\n"
            "  BOOK_TO_MD_OUTPUT_DIR  root directory for book workspaces\n"
            "  BOOK_TO_MD_DPI     rendering DPI\n"
            "  BOOK_TO_MD_RETRIES OCR retry count\n"
            "  BOOK_TO_MD_TIMEOUT  OCR request timeout in seconds"
        ),
    )
    parser.add_argument("pdf", type=Path, help="source PDF file")
    parser.add_argument("--model", dest="ollama_model", help="Ollama model name")
    parser.add_argument("--ollama-url", dest="ollama_base_url", help="Ollama base URL")
    parser.add_argument("--dpi", type=int, help="rendering DPI")
    parser.add_argument("--output-dir", type=Path, help="root directory for per-book workspaces")
    parser.add_argument("--retries", type=int, help="OCR retry count")
    parser.add_argument("--timeout", type=float, help="OCR request timeout in seconds")
    parser.add_argument("--pages", type=parse_page_range, metavar="START-END", help="inclusive 1-based page range to process")
    parser.add_argument(
        "--img-per-page",
        type=parse_positive_int,
        default=2,
        metavar="COUNT",
        help="number of equal top-to-bottom image segments per page (default: 2)",
    )
    parser.add_argument("--resume", action="store_true", help="resume an existing book workspace")
    parser.add_argument("--retry-failed", action="store_true", help="retry artifacts marked as failed")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        settings = Settings.from_environment().with_overrides(
            ollama_model=args.ollama_model if args.ollama_model is not None else None,
            ollama_base_url=args.ollama_base_url if args.ollama_base_url is not None else None,
            output_dir=args.output_dir if args.output_dir is not None else None,
            dpi=args.dpi if args.dpi is not None else None,
            retries=args.retries if args.retries is not None else None,
            timeout=args.timeout if args.timeout is not None else None,
        )
        if not args.pdf.is_file():
            raise ConfigError(f"PDF not found: {args.pdf}")
        if args.pdf.suffix.lower() != ".pdf":
            raise ConfigError("input must be a PDF file")
        engine = OllamaOCREngine(settings.ollama_base_url, settings.ollama_model, settings.timeout, settings.retries)
        print(f"Book to MD | {args.pdf.name} | model: {settings.ollama_model}")
        pipeline = Pipeline(
            args.pdf,
            settings.output_dir,
            settings.dpi,
            engine,
            args.resume,
            args.retry_failed,
            args.pages,
            args.img_per_page,
        )
        output_path = pipeline.run(lambda current, total, name: print(f"[{current}/{total}] {name}"))
        print(f"Completed: {output_path}")
        return 0
    except (ConfigError, PipelineError, FileNotFoundError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
