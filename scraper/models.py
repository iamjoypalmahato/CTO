from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, Optional


@dataclass(slots=True)
class Listing:
    """Structured representation of a scraped job listing."""

    title: str
    company: str
    location: str
    description: str
    url: Optional[str] = None
    id: Optional[str] = None
    posted_at: Optional[datetime] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def key_fields(self) -> str:
        """Return canonical string of key fields for deduplication."""

        parts = [self.company, self.title, self.location, self.description]
        normalized = " ".join(part.strip() for part in parts if part)
        return " ".join(normalized.split()).lower()
