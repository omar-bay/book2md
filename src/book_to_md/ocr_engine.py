from __future__ import annotations

import base64
import time
from pathlib import Path
from typing import Protocol

import httpx


DEFAULT_PROMPT = (
    "Extract all visible text from this book page segment in reading order. "
    "Support English and Arabic. Return only clean Markdown text, with no commentary, "
    "code fences, or explanation. Preserve headings, paragraphs, lists, and footnotes "
    "when they are visually clear. Do not invent missing text."
)


class OCREngine(Protocol):
    def extract(self, image_path: Path, prompt: str) -> str: ...


class OllamaError(RuntimeError):
    pass


class OllamaOCREngine:
    def __init__(self, base_url: str, model: str, timeout: float, retries: int) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout
        self.retries = retries

    def extract(self, image_path: Path, prompt: str = DEFAULT_PROMPT) -> str:
        image = base64.b64encode(image_path.read_bytes()).decode("ascii")
        payload = {"model": self.model, "prompt": prompt, "images": [image], "stream": False}
        last_error: Exception | None = None
        for attempt in range(self.retries + 1):
            try:
                response = httpx.post(f"{self.base_url}/api/generate", json=payload, timeout=self.timeout)
                response.raise_for_status()
                data = response.json()
                result = data.get("response")
                if not isinstance(result, str) or not result.strip():
                    raise OllamaError("Ollama returned an empty OCR response")
                return result
            except (httpx.HTTPError, ValueError, OllamaError) as error:
                last_error = error
                if attempt < self.retries:
                    time.sleep(min(2 ** attempt, 8))
        raise OllamaError(f"OCR failed after {self.retries + 1} attempts: {last_error}") from last_error


class FakeOCREngine:
    def __init__(self, response: str = "# Test page") -> None:
        self.response = response
        self.calls: list[Path] = []

    def extract(self, image_path: Path, prompt: str = DEFAULT_PROMPT) -> str:
        self.calls.append(image_path)
        return self.response
