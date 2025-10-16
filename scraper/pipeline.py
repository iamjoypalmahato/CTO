from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Iterable, List, Optional

from .adapters import BaseAdapter
from .deduplication import ListingDeduplicator
from .http_client import HTTPClient
from .models import Listing


@dataclass
class PipelineResult:
    listings: List[Listing] = field(default_factory=list)


class ScrapingPipeline:
    """Coordinate adapters, HTTP client and deduplication."""

    def __init__(
        self,
        adapter: BaseAdapter,
        *,
        client: Optional[HTTPClient] = None,
        deduplicator: Optional[ListingDeduplicator] = None,
        logger: Optional[logging.Logger] = None,
    ) -> None:
        self.adapter = adapter
        self.client = client or HTTPClient(respect_robots=False)
        self.deduplicator = deduplicator or ListingDeduplicator()
        self.logger = logger or logging.getLogger(self.__class__.__name__)

    # ------------------------------------------------------------------
    def run(
        self,
        *,
        start_token: Any | None = None,
        max_pages: Optional[int] = None,
    ) -> PipelineResult:
        page_token = start_token
        accumulated: List[Listing] = []
        page_index = 0

        while True:
            self.logger.debug("Fetching page %s with token %r", page_index, page_token)
            response = self.adapter.fetch(self.client, page_token)

            suffix = f"page-{page_index}"
            self.adapter.save_snapshot(response, suffix=suffix)

            listings = list(self._parse_listings(response))
            for listing in listings:
                if self.deduplicator.check_and_add(listing):
                    accumulated.append(listing)
                else:
                    self.logger.debug("Duplicate listing skipped: %s", listing.url or listing.id)

            page_index += 1
            if max_pages is not None and page_index >= max_pages:
                break

            next_token = self.adapter.get_next_page_token(response, page_token)
            if not next_token:
                break
            page_token = next_token

        self.logger.info("Pipeline completed with %s listings", len(accumulated))
        return PipelineResult(listings=accumulated)

    # ------------------------------------------------------------------
    def _parse_listings(self, response: Any) -> Iterable[Listing]:
        for listing in self.adapter.parse_listings(response):
            if not isinstance(listing, Listing):  # pragma: no cover - defensive
                raise TypeError("Adapter returned non-Listing instance")
            yield listing
