from __future__ import annotations

import hashlib
from typing import Dict, Iterable, List, Tuple

from rapidfuzz import fuzz

from .models import Listing


class ListingDeduplicator:
    """Detect duplicate or near-duplicate listings within a scraping run."""

    def __init__(self, *, similarity_threshold: int = 90) -> None:
        self.similarity_threshold = similarity_threshold
        self._hashes: Dict[str, Listing] = {}
        self._signatures: List[Tuple[str, Listing]] = []
        self._seen_listings: List[Listing] = []

    # ------------------------------------------------------------------
    def check_and_add(self, listing: Listing) -> bool:
        """Return True and store listing if it is new, else False."""

        if self.is_duplicate(listing):
            return False
        self.add(listing)
        return True

    def is_duplicate(self, listing: Listing) -> bool:
        signature = self._signature(listing)
        digest = self._digest(signature)

        if digest in self._hashes:
            return True

        if not signature:
            return False

        for existing_signature, _ in self._signatures:
            score = fuzz.token_set_ratio(signature, existing_signature)
            if score >= self.similarity_threshold:
                return True
        return False

    def add(self, listing: Listing) -> None:
        signature = self._signature(listing)
        digest = self._digest(signature)
        self._hashes[digest] = listing
        if signature:
            self._signatures.append((signature, listing))
        self._seen_listings.append(listing)

    # ------------------------------------------------------------------
    def _signature(self, listing: Listing) -> str:
        return listing.key_fields()

    @staticmethod
    def _digest(signature: str) -> str:
        normalized = signature.encode("utf-8")
        return hashlib.sha256(normalized).hexdigest()

    # ------------------------------------------------------------------
    @property
    def seen_listings(self) -> Iterable[Listing]:
        return tuple(self._seen_listings)
