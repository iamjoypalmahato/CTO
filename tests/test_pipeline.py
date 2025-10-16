from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, List, Optional

from listing_normalization.models import Listing, Location, RoleSummary
from scraper.adapters import BaseAdapter
from scraper.http_client import HTTPClient
from scraper.pipeline import PipelineResult, ScrapingPipeline


def make_listing(
    *,
    listing_id: str,
    title: str,
    company_name: str,
    description: str,
    job_url: str,
    location_raw: str = "Remote",
) -> Listing:
    return Listing(
        listing_id=listing_id,
        title=title,
        company_name=company_name,
        description=description,
        role_summary=RoleSummary(normalized_title=title),
        location=Location(raw=location_raw),
        job_url=job_url,
    )


@dataclass
class MockResponse:
    text: str
    page_index: int

    @property
    def content(self) -> bytes:
        return self.text.encode("utf-8")


class MockAdapter(BaseAdapter):
    def __init__(self, pages: List[dict[str, Any]]) -> None:
        super().__init__(debug=False)
        self.pages = pages

    def fetch(self, client: HTTPClient, page_token: Optional[int] = None):
        index = page_token if page_token is not None else 0
        payload = self.pages[index]
        return MockResponse(payload["html"], index)

    def parse_listings(self, response: MockResponse) -> Iterable[Listing]:
        return self.pages[response.page_index]["listings"]

    def get_next_page_token(self, response: MockResponse, previous_token: Optional[int] = None):
        return self.pages[response.page_index]["next_token"]


def test_pipeline_collects_listings_and_deduplicates():
    listing_one = make_listing(
        listing_id="job-1",
        title="Software Engineer",
        company_name="Acme",
        description="Build backend services in Python.",
        job_url="https://example.com/jobs/1",
    )
    listing_two = make_listing(
        listing_id="job-2",
        title="Data Scientist",
        company_name="Acme",
        description="Analyze data and build predictive models.",
        job_url="https://example.com/jobs/2",
    )
    duplicate_listing = make_listing(
        listing_id="job-3",
        title="Software Engineer",
        company_name="Acme",
        description="Build backend services in Python.",
        job_url="https://example.com/jobs/3",
    )
    listing_three = make_listing(
        listing_id="job-4",
        title="DevOps Engineer",
        company_name="Acme",
        description="Manage CI/CD pipelines and infrastructure.",
        job_url="https://example.com/jobs/4",
    )

    pages = [
        {
            "html": "<html><body>page1</body></html>",
            "listings": [listing_one, listing_two],
            "next_token": 1,
        },
        {
            "html": "<html><body>page2</body></html>",
            "listings": [duplicate_listing, listing_three],
            "next_token": None,
        },
    ]

    adapter = MockAdapter(pages)
    pipeline = ScrapingPipeline(adapter=adapter)

    result = pipeline.run()
    assert isinstance(result, PipelineResult)
    assert [listing.listing_id for listing in result.listings] == [
        "job-1",
        "job-2",
        "job-4",
    ]


def test_pipeline_respects_max_pages():
    listing_one = make_listing(
        listing_id="job-10",
        title="Site Reliability Engineer",
        company_name="Beta",
        description="Ensure system reliability and scalability.",
        job_url="https://example.com/jobs/10",
    )
    listing_two = make_listing(
        listing_id="job-11",
        title="Product Manager",
        company_name="Beta",
        description="Define product requirements and roadmap.",
        job_url="https://example.com/jobs/11",
    )

    pages = [
        {
            "html": "<html><body>page1</body></html>",
            "listings": [listing_one],
            "next_token": 1,
        },
        {
            "html": "<html><body>page2</body></html>",
            "listings": [listing_two],
            "next_token": None,
        },
    ]

    adapter = MockAdapter(pages)
    pipeline = ScrapingPipeline(adapter=adapter)

    result = pipeline.run(max_pages=1)
    assert [listing.listing_id for listing in result.listings] == ["job-10"]
