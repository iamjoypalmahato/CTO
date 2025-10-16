# Web3 Jobs Scraper

This repository contains reusable components for collecting and normalising Web3 job listings. It combines
scraping infrastructure, deduplication, and rich data modelling utilities so that individual sources can be plugged
into a unified pipeline.

## Packages

- **listing_normalization** – Pydantic-based domain models plus utilities for parsing salaries, normalising role
  metadata, locations, and skills. These helpers are shared by every adapter to ensure a consistent downstream shape.
- **scraper** – HTTP client with polite crawling defaults, deduplication helpers, and a composable pipeline that
  coordinates adapters, pagination, and snapshotting.

## CryptoJobsList adapter

The `CryptoJobsListAdapter` fetches structured JSON from `cryptojobslist.com`, handles pagination, and converts each
item into a normalised `Listing`. Notable behaviour:

- Skip non-English roles while logging the skipped identifiers.
- Parse salary ranges, compensation currency, employment type, work arrangement, and remote flags using the
  normalisation utilities.
- Extract skills, tools, tags, benefits, responsibilities, and posted dates from the feed payload and description
  content.
- Persist JSON snapshots when running in debug mode to simplify fixture generation and troubleshooting.

### Enabling the source

Adapter availability is controlled through `scraper.config`. By default CryptoJobsList is enabled, but you can toggle
it with an environment variable:

```bash
export SCRAPER_ENABLE_CRYPTOJOBSLIST=false
```

The helper `scraper.config.get_enabled_sources()` returns the adapters that are currently active, which allows higher
level orchestration to decide which sources to run.

## Running the tests

Install dependencies with your preferred tool (e.g. `pip install -e .[dev]`) and execute the suite:

```bash
pytest
```

The tests cover the normalisation helpers, deduplication logic, pipeline behaviour, configuration toggles, and the
CryptoJobsList adapter using JSON fixtures.
