from __future__ import annotations

import json
import logging
from abc import ABC, abstractmethod
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable, Optional

from .http_client import HTTPClient
from .models import Listing


class BaseAdapter(ABC):
    """Base class for site-specific scraping adapters."""

    def __init__(
        self,
        *,
        logger: Optional[logging.Logger] = None,
        debug: bool = False,
        snapshot_dir: str | Path = "snapshots",
    ) -> None:
        self.logger = logger or logging.getLogger(self.__class__.__name__)
        self.debug = debug
        self.snapshot_dir = Path(snapshot_dir)
        if self.debug:
            self.snapshot_dir.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    # Required adapter hooks
    # ------------------------------------------------------------------
    @abstractmethod
    def fetch(self, client: HTTPClient, page_token: Any | None = None) -> Any:
        """Fetch raw data for a page or resource."""

    @abstractmethod
    def parse_listings(self, response: Any) -> Iterable[Listing]:
        """Parse listings from a previously fetched response."""

    def get_next_page_token(
        self,
        response: Any,
        previous_token: Any | None = None,
    ) -> Any | None:
        """Return token for next page if pagination is available."""

        return None

    # ------------------------------------------------------------------
    # Snapshot utilities
    # ------------------------------------------------------------------
    def save_snapshot(
        self,
        response: Any,
        *,
        suffix: str = "",
    ) -> Optional[Path]:
        """Store raw response content when debugging."""

        if not self.debug:
            return None

        suffix = f"-{suffix}" if suffix else ""
        timestamp = datetime.utcnow().strftime("%Y%m%dT%H%M%S%fZ")
        filename = (
            self.snapshot_dir
            / f"{self.__class__.__name__.lower()}-{timestamp}{suffix}.html"
        )
        content = self._extract_bytes(response)
        filename.write_bytes(content)
        self.logger.debug("Snapshot saved to %s", filename)
        self.on_save_snapshot(response, filename=filename)
        return filename

    def on_save_snapshot(self, response: Any, *, filename: Path) -> None:
        """Optional hook invoked after a snapshot is persisted."""

    # ------------------------------------------------------------------
    @staticmethod
    def _extract_bytes(response: Any) -> bytes:
        if response is None:
            return b""
        if isinstance(response, (bytes, bytearray)):
            return bytes(response)
        if isinstance(response, str):
            return response.encode("utf-8")
        if hasattr(response, "content"):
            content = getattr(response, "content")
            if isinstance(content, (bytes, bytearray)):
                return bytes(content)
        if hasattr(response, "text"):
            text = getattr(response, "text")
            if isinstance(text, str):
                return text.encode("utf-8")
        try:
            return json.dumps(response).encode("utf-8")
        except Exception:  # pragma: no cover - defensive
            return repr(response).encode("utf-8")


__all__ = ["BaseAdapter"]
