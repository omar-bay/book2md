from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import StrEnum
from typing import Any


PageRange = tuple[int, int]


class ArtifactStatus(StrEnum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class Artifact:
    name: str
    page_number: int
    half: str
    image_path: str
    raw_path: str
    markdown_path: str
    segment_index: int = 0
    status: ArtifactStatus = ArtifactStatus.PENDING
    attempts: int = 0
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self) | {"status": self.status.value}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Artifact:
        values = dict(data)
        values["status"] = ArtifactStatus(values.get("status", "pending"))
        return cls(**values)


@dataclass
class Manifest:
    source_pdf: str
    book_name: str
    total_pages: int
    artifacts: list[Artifact] = field(default_factory=list)
    page_range: PageRange | None = None
    images_per_page: int = 2
    version: int = 2

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": self.version,
            "source_pdf": self.source_pdf,
            "book_name": self.book_name,
            "total_pages": self.total_pages,
            "page_range": list(self.page_range) if self.page_range is not None else None,
            "images_per_page": self.images_per_page,
            "artifacts": [artifact.to_dict() for artifact in self.artifacts],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Manifest:
        return cls(
            source_pdf=data["source_pdf"],
            book_name=data["book_name"],
            total_pages=data["total_pages"],
            artifacts=[Artifact.from_dict(item) for item in data["artifacts"]],
            page_range=tuple(data["page_range"]) if data.get("page_range") is not None else None,
            images_per_page=data.get("images_per_page", 2),
            version=data.get("version", 1),
        )
