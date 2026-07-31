# Book to MD

Book to MD is a local Python CLI that converts PDF books into Markdown using page images and an Ollama-hosted vision OCR model. It keeps every rendered image, raw OCR response, Markdown fragment, and manifest entry so interrupted runs can resume.

## Requirements

- Python 3.11+
- Ollama running locally
- A vision-capable OCR model available in Ollama, configured through `OLLAMA_MODEL`

Install dependencies in a virtual environment:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[test]"
```
OR
```
conda create --name py-book2md python=3.12.8
conda activate py-book2md
python -m pip install -e ".[test]"
```

Copy `.env.example` to `.env`, then adjust the model name if needed. For example:

```powershell
ollama pull deepseek-ocr
```

## Usage

```powershell
python main.py "input\book.pdf"
```

To process only a page range, use 1-based inclusive page numbers:

```powershell
python main.py "input\book.pdf" --pages 10-20
```

The range must be within the PDF and have a start page no greater than its end page.

Pages are split into two equal horizontal image segments by default. To use four segments for smaller text, for example:

```powershell
python main.py "input\book.pdf" --pages 10-20 --img-per-page 4
```

`--img-per-page` must be a positive integer. Segments are processed from top to bottom.

The final Markdown includes an HTML comment after each original PDF page, such as `<!-- Page 10 -->`. These markers preserve the source page number without adding visible text when the Markdown is rendered.

The CLI also accepts overrides:

```powershell
python main.py "input\book.pdf" --model deepseek-ocr --dpi 200 --pages 10-20 --resume
```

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

```powershell
python -m pytest
```

The default split uses equal horizontal bands and asks the model for Markdown directly. Two-column layouts and advanced structural repair are intentionally left for later iterations; the original images and raw responses make those improvements possible without rerunning earlier stages.
