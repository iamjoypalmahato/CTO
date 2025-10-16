from __future__ import annotations

import json
import logging
from abc import ABC, abstractmethod
from datetime import datetime
from html import unescape
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional
from urllib.parse import urljoin

from bs4 import BeautifulSoup
from listing_normalization.models import WorkArrangement
from listing_normalization.normalization import (
    extract_skills_and_tools,
    infer_remote,
    infer_seniority,
    normalize_date,
    normalize_employment_type,
    normalize_role_title,
    normalize_work_type,
    parse_benefits,
    parse_location,
    parse_salary,
    segment_text,
    standardize_tags,
)

from .http_client import HTTPClient
from .models import Compensation, Listing, Location, RoleSummary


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


class CryptoJobsListAdapter(BaseAdapter):
    """Adapter for parsing listings from https://cryptojobslist.com."""

    BASE_URL = "https://cryptojobslist.com"
    FEED_PATH = "/api/jobs"
    ACCEPT_HEADER = "application/json"

    def __init__(
        self,
        *,
        base_url: Optional[str] = None,
        per_page: Optional[int] = 50,
        logger: Optional[logging.Logger] = None,
        debug: bool = False,
        snapshot_dir: str | Path = "snapshots",
    ) -> None:
        super().__init__(logger=logger, debug=debug, snapshot_dir=snapshot_dir)
        self.base_url = (base_url or self.BASE_URL).rstrip("/")
        self.feed_url = urljoin(f"{self.base_url}/", self.FEED_PATH.lstrip("/"))
        self.per_page = per_page

    # ------------------------------------------------------------------
    def fetch(self, client: HTTPClient, page_token: Any | None = None) -> Dict[str, Any]:
        page_number = int(page_token or 1)
        params: Dict[str, Any] = {"page": page_number}
        if self.per_page:
            params["per_page"] = self.per_page

        response = client.get(
            self.feed_url,
            params=params,
            headers={"Accept": self.ACCEPT_HEADER},
        )
        try:
            payload = response.json()
        except ValueError as exc:  # pragma: no cover - defensive
            self.logger.error("Failed to decode JSON from %s: %s", self.feed_url, exc)
            raise
        payload.setdefault("meta", {})["page"] = page_number
        return payload

    # ------------------------------------------------------------------
    def parse_listings(self, response: Dict[str, Any]) -> Iterable[Listing]:
        jobs = response.get("jobs") or []
        for raw_job in jobs:
            language = str(raw_job.get("language") or "en").lower()
            if language and not language.startswith("en"):
                identifier = raw_job.get("id") or raw_job.get("slug")
                self.logger.info("Skipping non-English listing %s (%s)", identifier, language)
                continue
            try:
                yield self._build_listing(raw_job)
            except Exception as exc:  # pragma: no cover - defensive
                identifier = raw_job.get("id") or raw_job.get("slug")
                self.logger.warning(
                    "Failed to normalize listing %s: %s",
                    identifier,
                    exc,
                    exc_info=self.debug,
                )

    # ------------------------------------------------------------------
    def get_next_page_token(
        self,
        response: Dict[str, Any],
        previous_token: Any | None = None,
    ) -> Optional[int]:
        meta = response.get("meta") or {}
        next_page = meta.get("next_page")
        if not next_page:
            return None
        try:
            return int(next_page)
        except (TypeError, ValueError):
            self.logger.debug("Invalid pagination token %r", next_page)
            return None

    # ------------------------------------------------------------------
    def _build_listing(self, raw_job: Dict[str, Any]) -> Listing:
        title = (raw_job.get("title") or "").strip()
        if not title:
            raise ValueError("job title missing")

        company_name = self._extract_company_name(raw_job)
        if not company_name:
            raise ValueError("company name missing")

        description_source = raw_job.get("description_html") or raw_job.get("description") or ""
        description_text = self._clean_description(description_source)
        if not description_text:
            description_text = (raw_job.get("description_text") or "").strip()
        if not description_text:
            raise ValueError("description missing")

        normalized_title = normalize_role_title(title)
        seniority = infer_seniority(" ".join(filter(None, [title, description_text])))

        employment_text = raw_job.get("employment_type") or raw_job.get("job_type") or ""
        employment_type = normalize_employment_type(str(employment_text))

        work_type_text = raw_job.get("work_type") or raw_job.get("work_arrangement") or raw_job.get("location") or ""
        work_arrangement = normalize_work_type(str(work_type_text))

        tags = standardize_tags(raw_job.get("tags") or raw_job.get("categories"))
        benefits = parse_benefits(raw_job.get("benefits"))

        declared_skills = self._coerce_iterable(raw_job.get("skills"))
        extracted_skills, extracted_tools = extract_skills_and_tools(description_text)
        combined_skills = self._merge_unique(declared_skills, extracted_skills)
        combined_tools = self._merge_unique(extracted_tools)

        segments = segment_text(description_text)

        role_summary = RoleSummary(
            normalized_title=normalized_title,
            normalized_seniority=seniority,
            employment_type=employment_type,
            work_arrangement=work_arrangement,
            tags=tags,
            benefits=benefits,
            responsibilities=segments["responsibilities"],
            daily_tasks=segments["daily_tasks"],
            skills=combined_skills,
            tools=combined_tools,
        )

        compensation = self._build_compensation(raw_job)

        location_text = (raw_job.get("location") or "").strip()
        location: Optional[Location] = parse_location(location_text) if location_text else None

        remote_flag = self._infer_remote(raw_job, work_arrangement, description_text, location_text)

        posted_at_raw = raw_job.get("posted_at") or raw_job.get("published_at")
        posted_at = normalize_date(posted_at_raw) if posted_at_raw else None

        slug = raw_job.get("slug")
        identifier = raw_job.get("id") or slug or company_name.replace(" ", "-").lower()
        listing_id = f"cryptojobslist-{identifier}"

        job_url = raw_job.get("url")
        if not job_url and slug:
            job_url = urljoin(f"{self.base_url}/", slug)

        return Listing(
            listing_id=str(listing_id),
            title=title,
            company_name=company_name,
            description=description_text,
            role_summary=role_summary,
            compensation=compensation,
            location=location,
            remote=remote_flag,
            posted_at=posted_at,
            source="cryptojobslist",
            job_url=job_url,
        )

    # ------------------------------------------------------------------
    def _extract_company_name(self, raw_job: Dict[str, Any]) -> str:
        company = raw_job.get("company")
        if isinstance(company, dict):
            name = company.get("name")
            if name:
                return str(name).strip()
        company_name = raw_job.get("company_name") or raw_job.get("company")
        return str(company_name or "").strip()

    def _clean_description(self, source: Any) -> str:
        if not source:
            return ""
        if isinstance(source, str):
            html_text = source
        elif hasattr(source, "text"):
            html_text = str(source.text)
        else:
            html_text = str(source)
        soup = BeautifulSoup(unescape(html_text), "html.parser")
        text = soup.get_text("\n", strip=True)
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        return "\n".join(lines)

    def _coerce_iterable(self, value: Any) -> List[str]:
        if not value:
            return []
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        if isinstance(value, Iterable):
            return [str(item).strip() for item in value if str(item).strip()]
        return []

    def _merge_unique(self, *iterables: Iterable[str]) -> List[str]:
        seen: Dict[str, None] = {}
        for iterable in iterables:
            for item in iterable:
                key = item.strip()
                if key and key.lower() not in seen:
                    seen[key.lower()] = None
        return [item for item in seen]

    def _build_compensation(self, raw_job: Dict[str, Any]) -> Optional[Compensation]:
        salary_texts: List[str] = []
        salary_raw = raw_job.get("salary_text") or raw_job.get("salary")
        if salary_raw:
            salary_texts.append(str(salary_raw))
        salary_min = raw_job.get("salary_min") or raw_job.get("salary_low")
        salary_max = raw_job.get("salary_max") or raw_job.get("salary_high")
        currency = raw_job.get("salary_currency") or raw_job.get("currency")
        if salary_min is not None or salary_max is not None:
            range_parts = [
                str(value)
                for value in (salary_min, salary_max)
                if value is not None
            ]
            range_text = " - ".join(range_parts)
            if currency:
                range_text = f"{currency} {range_text}".strip()
            salary_texts.append(range_text)
        if not salary_texts:
            return None
        combined = " ".join(salary_texts)
        default_currency = str(currency or "USD")
        compensation = parse_salary(combined, default_currency=default_currency)
        if compensation and currency:
            compensation.currency = currency.upper()
        return compensation

    def _infer_remote(
        self,
        raw_job: Dict[str, Any],
        work_arrangement: Optional[WorkArrangement],
        description_text: str,
        location_text: str,
    ) -> Optional[bool]:
        explicit = raw_job.get("is_remote")
        if explicit is None:
            explicit = raw_job.get("remote")
        if explicit is not None:
            return bool(explicit)
        if work_arrangement is WorkArrangement.REMOTE:
            return True
        if work_arrangement is WorkArrangement.ONSITE:
            return False
        return infer_remote(description_text, location_text)

    def on_save_snapshot(self, response: Any, *, filename: Path) -> None:
        # When debugging, persist the structured payload as JSON alongside HTML snapshot.
        if not isinstance(response, dict):
            return
        json_path = filename.with_suffix(".json")
        json_path.write_text(json.dumps(response, indent=2), encoding="utf-8")


__all__ = ["BaseAdapter", "CryptoJobsListAdapter"]
