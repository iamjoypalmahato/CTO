from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, List, Optional

from scraper.adapters import BaseAdapter
from scraper.http_client import HTTPClient
from scraper.models import Listing
from scraper.pipeline import PipelineResult, ScrapingPipeline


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
    listing_one = Listing(
        title="Software Engineer",
        company="Acme",
        location="Remote",
        description="Build backend services in Python.",
        url="https://example.com/jobs/1",
    )
    listing_two = Listing(
        title="Data Scientist",
        company="Acme",
        location="Remote",
        description="Analyze data and build predictive models.",
        url="https://example.com/jobs/2",
    )
    duplicate_listing = Listing(
        title="Software Engineer",
        company="Acme",
        location="Remote",
        description="Build backend services in Python.",
        url="https://example.com/jobs/3",
    )
    listing_three = Listing(
        title="DevOps Engineer",
        company="Acme",
        location="Remote",
        description="Manage CI/CD pipelines and infrastructure.",
        url="https://example.com/jobs/4",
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
    assert [listing.url for listing in result.listings] == [
        "https://example.com/jobs/1",
        "https://example.com/jobs/2",
        "https://example.com/jobs/4",
    ]


def test_pipeline_respects_max_pages():
    listing_one = Listing(
        title="Site Reliability Engineer",
        company="Beta",
        location="Remote",
        description="Ensure system reliability and scalability.",
        url="https://example.com/jobs/10",
    )
    listing_two = Listing(
        title="Product Manager",
        company="Beta",
        location="Remote",
        description="Define product requirements and roadmap.",
        url="https://example.com/jobs/11",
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
    assert [listing.url for listing in result.listings] == ["https://example.com/jobs/10"]
