from datetime import datetime, timedelta

import pytest
from pydantic import ValidationError

from listing_normalization.models import (
    Compensation,
    Listing,
    PayPeriod,
    RoleSummary,
)


def make_role_summary() -> RoleSummary:
    now = datetime(2024, 1, 1, 12, 0, 0)
    return RoleSummary(
        normalized_title="Software Engineer",
        created_at=now,
        updated_at=now,
    )


def test_compensation_normalizes_currency():
    comp = Compensation(currency="usd", amount_min=100_000, amount_max=150_000, pay_period=PayPeriod.YEARLY)
    assert comp.currency == "USD"
    assert comp.amount_min == 100_000
    assert comp.amount_max == 150_000
    assert comp.pay_period is PayPeriod.YEARLY


def test_compensation_requires_valid_range():
    with pytest.raises(ValidationError):
        Compensation(currency="USD", amount_min=150_000, amount_max=120_000, pay_period=PayPeriod.YEARLY)


def test_compensation_requires_one_amount():
    with pytest.raises(ValidationError):
        Compensation(currency="USD", amount_min=None, amount_max=None, pay_period=PayPeriod.YEARLY)


def test_listing_timestamp_validation():
    now = datetime(2024, 1, 1)
    with pytest.raises(ValidationError):
        Listing(
            listing_id="1",
            title="Software Engineer",
            company_name="Acme Corp",
            description="Build great features",
            role_summary=make_role_summary(),
            created_at=now,
            updated_at=now - timedelta(days=1),
        )


def test_listing_strips_text_fields():
    listing = Listing(
        listing_id=" 123 ",
        title=" Software Engineer ",
        company_name=" Acme Corp ",
        description=" Build things ",
        role_summary=make_role_summary(),
    )
    assert listing.listing_id == "123"
    assert listing.title == "Software Engineer"
    assert listing.company_name == "Acme Corp"
    assert listing.description == "Build things"


def test_role_summary_deduplicates_list_fields():
    now = datetime(2024, 1, 1)
    summary = RoleSummary(
        normalized_title="Product Manager",
        tags=["product", "product"],
        benefits=["health insurance", "health insurance"],
        responsibilities=["Own roadmap", "Own roadmap"],
        created_at=now,
        updated_at=now,
    )
    assert summary.tags == ["product"]
    assert summary.benefits == ["health insurance"]
    assert summary.responsibilities == ["Own roadmap"]


def test_listing_key_fields_normalizes_content():
    listing = Listing(
        listing_id="123",
        title=" Senior Backend Engineer ",
        company_name="  Blockchain Labs ",
        description="Build decentralized infrastructure across teams.",
        role_summary=RoleSummary(normalized_title="Backend Engineer"),
    )
    key = listing.key_fields()
    assert "blockchain labs" in key
    assert "backend engineer" in key
    assert key == key.lower()
