# Book to MD

Book to MD is a local Python CLI that converts PDF books into Markdown using page images and an Ollama-hosted vision OCR model. It keeps every rendered image, raw OCR response, Markdown fragment, and manifest entry so interrupted runs can resume.

## Requirements

- Python 3.11+
- Ollama running locally
- A vision-capable OCR model available in Ollama, configured through `OLLAMA_MODEL`

Install dependencies in a Linux virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[test]"
```

Or use Conda:

```bash
conda create --name py-book2md python=3.12.8
conda activate py-book2md
python -m pip install -e ".[test]"
```

Copy `.env.example` to `.env`, then adjust the model name if needed:

```bash
cp .env.example .env
ollama pull deepseek-ocr
```

## Usage

Show the command manual at any time:

```bash
book-to-md --help
```

The installed `book-to-md` command is the preferred Linux entry point. The same help and conversion commands are available through the module and the repository script:

```bash
python3 -m book_to_md --help
python3 main.py --help
```

Convert a PDF book:

```bash
book-to-md input/book.pdf
```

To process only a page range, use 1-based inclusive page numbers. The range must be within the PDF and have a start page no greater than its end page:

```bash
book-to-md input/book.pdf --pages 10-20
```

Pages are split into two equal horizontal image segments by default. To use four segments for smaller text, for example:

```bash
book-to-md input/book.pdf --pages 10-20 --img-per-page 4
```

`--img-per-page` must be a positive integer. Segments are processed from top to bottom.

The final Markdown includes an HTML comment after each original PDF page, such as `<!-- Page 10 -->`. These markers preserve the source page number without adding visible text when the Markdown is rendered.

The CLI also accepts overrides:

```bash
book-to-md input/book.pdf --model deepseek-ocr --dpi 200 --pages 10-20 --resume
```

Resume an existing workspace and retry failed OCR artifacts:

```bash
book-to-md input/book.pdf --resume --retry-failed
```

Configuration can be supplied through `.env` or shell variables. The available variables are `OLLAMA_MODEL`, `OLLAMA_BASE_URL`, `BOOK_TO_MD_OUTPUT_DIR`, `BOOK_TO_MD_DPI`, `BOOK_TO_MD_RETRIES`, and `BOOK_TO_MD_TIMEOUT`.

Each book gets a workspace under `book_processing/<book-name>/`:

```text
images/                 rendered page image segments in top-to-bottom order
ocr/raw/                raw Ollama responses
ocr/markdown/           Markdown response for each image segment
manifest.json           selected range, completion, attempt, and failure state
<book-name>.md          final assembled Markdown
```

`--resume` loads the existing manifest and skips completed artifacts. A resumed run must use the same page range and `--img-per-page` value as the existing manifest. Failed artifacts require `--retry-failed` before they are attempted again. The final Markdown is written only after every selected image segment is complete.

## Development

Run the tests without Ollama:

```bash
python -m pytest
```

The default split uses equal horizontal bands and asks the model for Markdown directly. Two-column layouts and advanced structural repair are intentionally left for later iterations; the original images and raw responses make those improvements possible without rerunning earlier stages.
