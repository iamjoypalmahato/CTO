from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock

from listing_normalization.models import EmploymentType, WorkArrangement
from scraper.adapters import CryptoJobsListAdapter

FIXTURE_DIR = Path(__file__).parent / "fixtures" / "cryptojobslist"


def load_fixture(name: str) -> dict:
    path = FIXTURE_DIR / name
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def test_parse_listings_normalizes_data(tmp_path):
    adapter = CryptoJobsListAdapter(debug=True, snapshot_dir=tmp_path)
    payload = load_fixture("page1.json")

    listings = list(adapter.parse_listings(payload))
    assert len(listings) == 1
    listing = listings[0]

    assert listing.listing_id == "cryptojobslist-senior-solidity-engineer"
    assert listing.company_name == "ChainSafe"
    assert listing.role_summary.normalized_title == "Senior Solidity Engineer"
    assert listing.role_summary.employment_type is EmploymentType.FULL_TIME
    assert listing.role_summary.work_arrangement is WorkArrangement.REMOTE
    assert listing.remote is True

    assert listing.compensation is not None
    assert listing.compensation.currency == "USD"
    assert listing.compensation.amount_min == 120000.0
    assert listing.compensation.amount_max == 160000.0

    assert listing.role_summary.tags == ["solidity", "ethereum"]
    assert listing.role_summary.benefits == ["health insurance", "retirement plan"]
    assert listing.role_summary.skills == ["solidity", "smart contracts"]
    assert listing.role_summary.responsibilities == [
        "Lead smart contract development.",
        "Build DeFi protocols",
        "Review Solidity code",
    ]

    assert listing.location is not None
    assert listing.location.raw == "Remote / Europe"
    assert listing.posted_at == datetime(2025, 10, 1, 12, 0, 0)
    assert listing.job_url == "https://cryptojobslist.com/jobs/senior-solidity-engineer"
    assert listing.source == "cryptojobslist"


def test_parse_second_page_handles_ranges():
    adapter = CryptoJobsListAdapter()
    payload = load_fixture("page2.json")

    listings = list(adapter.parse_listings(payload))
    assert len(listings) == 1
    listing = listings[0]

    assert listing.listing_id == "cryptojobslist-defi-product-manager"
    assert listing.role_summary.employment_type is EmploymentType.CONTRACT
    assert listing.role_summary.work_arrangement is WorkArrangement.HYBRID
    assert listing.remote is None

    assert listing.compensation is not None
    assert listing.compensation.currency == "CAD"
    assert listing.compensation.amount_min == 90000.0
    assert listing.compensation.amount_max == 110000.0

    assert listing.role_summary.tags == ["product", "defi"]
    assert listing.role_summary.benefits == ["health insurance", "paid time off"]
    assert listing.role_summary.responsibilities == ["Define product roadmap"]

    assert listing.posted_at == datetime(2025, 9, 20, 0, 0)


def test_get_next_page_token():
    adapter = CryptoJobsListAdapter()
    first = load_fixture("page1.json")
    second = load_fixture("page2.json")

    assert adapter.get_next_page_token(first) == 2
    assert adapter.get_next_page_token(second) is None


def test_fetch_requests_json(monkeypatch):
    adapter = CryptoJobsListAdapter()
    mock_response = Mock()
    mock_response.json.return_value = {"jobs": [], "meta": {}}
    client = Mock()
    client.get.return_value = mock_response

    data = adapter.fetch(client, page_token=3)

    client.get.assert_called_once()
    called_url = client.get.call_args.args[0]
    assert adapter.feed_url in called_url
    params = client.get.call_args.kwargs["params"]
    assert params["page"] == 3
    assert client.get.call_args.kwargs["headers"]["Accept"] == adapter.ACCEPT_HEADER
    assert data["meta"]["page"] == 3


def test_parse_listings_logs_skipped_non_english(caplog):
    adapter = CryptoJobsListAdapter()
    payload = load_fixture("page1.json")

    caplog.set_level("INFO")
    list(adapter.parse_listings(payload))
    assert "non-English listing" in caplog.text
