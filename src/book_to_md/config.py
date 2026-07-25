from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


class ConfigError(ValueError):
    """Raised when CLI or environment configuration is invalid."""


@dataclass(frozen=True)
class Settings:
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "deepseek-ocr"
    output_dir: Path = Path("book_processing")
    dpi: int = 200
    retries: int = 2
    timeout: float = 120.0

    @classmethod
    def from_environment(cls, env_file: Path | None = None) -> Settings:
        load_dotenv(env_file)
        return cls(
            ollama_base_url=os.getenv("OLLAMA_BASE_URL", cls.ollama_base_url).rstrip("/"),
            ollama_model=os.getenv("OLLAMA_MODEL", cls.ollama_model),
            output_dir=Path(os.getenv("BOOK_TO_MD_OUTPUT_DIR", str(cls.output_dir))),
            dpi=_positive_int("BOOK_TO_MD_DPI", os.getenv("BOOK_TO_MD_DPI", str(cls.dpi))),
            retries=_non_negative_int("BOOK_TO_MD_RETRIES", os.getenv("BOOK_TO_MD_RETRIES", str(cls.retries))),
            timeout=_positive_float("BOOK_TO_MD_TIMEOUT", os.getenv("BOOK_TO_MD_TIMEOUT", str(cls.timeout))),
        )

    def with_overrides(self, **overrides: object) -> Settings:
        values = {
            "ollama_base_url": _override(overrides, "ollama_base_url", self.ollama_base_url),
            "ollama_model": _override(overrides, "ollama_model", self.ollama_model),
            "output_dir": _override(overrides, "output_dir", self.output_dir),
            "dpi": _override(overrides, "dpi", self.dpi),
            "retries": _override(overrides, "retries", self.retries),
            "timeout": _override(overrides, "timeout", self.timeout),
        }
        if isinstance(values["output_dir"], str):
            values["output_dir"] = Path(values["output_dir"])
        values["ollama_base_url"] = str(values["ollama_base_url"]).rstrip("/")
        values["ollama_model"] = str(values["ollama_model"])
        values["dpi"] = _positive_int("dpi", values["dpi"])
        values["retries"] = _non_negative_int("retries", values["retries"])
        values["timeout"] = _positive_float("timeout", values["timeout"])
        if not values["ollama_model"]:
            raise ConfigError("ollama model cannot be empty")
        return Settings(**values)


def _override(overrides: dict[str, object], name: str, default: object) -> object:
    value = overrides.get(name)
    return default if value is None else value


def _positive_int(name: str, value: object) -> int:
    try:
        result = int(value)
    except (TypeError, ValueError) as exc:
        raise ConfigError(f"{name} must be an integer") from exc
    if result <= 0:
        raise ConfigError(f"{name} must be greater than zero")
    return result


def _non_negative_int(name: str, value: object) -> int:
    result = _positive_int(name, int(value) + 1) - 1 if str(value).lstrip("-").isdigit() else None
    if result is None:
        raise ConfigError(f"{name} must be an integer")
    if result < 0:
        raise ConfigError(f"{name} cannot be negative")
    return result


def _positive_float(name: str, value: object) -> float:
    try:
        result = float(value)
    except (TypeError, ValueError) as exc:
        raise ConfigError(f"{name} must be a number") from exc
    if result <= 0:
        raise ConfigError(f"{name} must be greater than zero")
    return result
