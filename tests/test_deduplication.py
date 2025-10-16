from listing_normalization.models import Listing, Location, RoleSummary
from scraper.deduplication import ListingDeduplicator


def make_listing(**overrides):
    base = dict(
        listing_id="job-1",
        title="Software Engineer",
        company_name="Acme Corp",
        description="Build robust systems with Python and Django.",
        role_summary=RoleSummary(normalized_title="Software Engineer"),
        location=Location(raw="Remote"),
        job_url="https://example.com/jobs/1",
    )
    base.update(overrides)
    return Listing(**base)


def test_deduplicator_blocks_exact_duplicates():
    dedupe = ListingDeduplicator()

    original = make_listing()
    assert dedupe.check_and_add(original) is True

    duplicate = make_listing(job_url="https://example.com/jobs/2")
    assert dedupe.check_and_add(duplicate) is False


def test_deduplicator_detects_near_duplicates_via_fuzzy_matching():
    dedupe = ListingDeduplicator(similarity_threshold=85)

    original = make_listing(
        description="Design APIs, build features, and collaborate with engineering teams.",
        listing_id="job-3",
        job_url="https://example.com/jobs/3",
    )
    assert dedupe.check_and_add(original) is True

    similar = make_listing(
        description="Collaborate with engineering teams to design APIs and build features.",
        listing_id="job-4",
        job_url="https://example.com/jobs/4",
    )
    assert dedupe.check_and_add(similar) is False


def test_seen_listings_returns_all_unique_entries():
    dedupe = ListingDeduplicator()

    first = make_listing(listing_id="job-5", job_url="https://example.com/jobs/5")
    second = make_listing(
        title="Data Scientist",
        role_summary=RoleSummary(normalized_title="Data Scientist"),
        description="Analyze data sets and develop predictive models.",
        listing_id="job-6",
        job_url="https://example.com/jobs/6",
    )

    assert dedupe.check_and_add(first) is True
    assert dedupe.check_and_add(second) is True

    seen = list(dedupe.seen_listings)
    assert seen == [first, second]
