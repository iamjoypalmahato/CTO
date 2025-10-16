from datetime import datetime

import pytest

from listing_normalization.models import EmploymentType, PayPeriod, Region, SeniorityLevel, WorkArrangement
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


def test_normalize_role_title_maps_synonyms():
    normalized = normalize_role_title("Senior Software Developer")
    assert normalized == "Software Engineer"


def test_normalize_role_title_requires_input():
    with pytest.raises(ValueError):
        normalize_role_title("  ")


def test_infer_seniority_detects_levels():
    assert infer_seniority("We are hiring a principal engineer") is SeniorityLevel.PRINCIPAL
    assert infer_seniority("Senior data scientist") is SeniorityLevel.SENIOR
    assert infer_seniority("Internship opportunity") is SeniorityLevel.INTERN


def test_parse_salary_range():
    comp = parse_salary("$120k - $150k per year")
    assert comp is not None
    assert comp.amount_min == 120_000
    assert comp.amount_max == 150_000
    assert comp.pay_period == PayPeriod.YEARLY
    assert comp.currency == "USD"


def test_parse_salary_single_value_with_suffix():
    comp = parse_salary("Up to £500 per day")
    assert comp is not None
    assert comp.amount_min is None
    assert comp.amount_max == 500
    assert comp.pay_period == PayPeriod.DAILY
    assert comp.currency == "GBP"


def test_normalize_work_and_employment_types():
    assert normalize_work_type("Hybrid schedule") is WorkArrangement.HYBRID
    assert normalize_work_type("Remote friendly") is WorkArrangement.REMOTE
    assert normalize_work_type("On-site role") is WorkArrangement.ONSITE

    assert normalize_employment_type("Full-time position") is EmploymentType.FULL_TIME
    assert normalize_employment_type("Contract role") is EmploymentType.CONTRACT
    assert normalize_employment_type("internship") is EmploymentType.INTERN


def test_parse_location_produces_region():
    location = parse_location("Toronto, ON, Canada")
    assert location.city == "Toronto"
    assert location.state == "ON"
    assert location.country == "Canada"
    assert location.region is Region.NORTH_AMERICA


def test_infer_remote_uses_keywords():
    assert infer_remote("We are a remote-first team", "") is True
    assert infer_remote("", "On-site only") is False
    assert infer_remote("This is a hybrid role", "") is None


def test_parse_benefits_normalizes():
    benefits = parse_benefits("Health insurance, Bonus, Unknown")
    assert benefits == ["health insurance", "bonus", "unknown"]


def test_standardize_tags_unifies_synonyms():
    tags = standardize_tags(["Frontend", "ml", "Data Science", "frontend"])
    assert tags == ["front-end", "machine-learning", "data-science"]


def test_extract_skills_and_tools():
    text = "You should know Python, SQL and work with AWS, Docker and Jira."
    skills, tools = extract_skills_and_tools(text)
    assert "python" in skills
    assert "sql" in skills
    assert "aws" in tools
    assert "docker" in tools
    assert "jira" in tools


def test_segment_text_groups_sections():
    description = """
    Responsibilities:
    - Build new product features
    - Collaborate with design
    Daily tasks:
    • Attend standups
    • Review pull requests
    """
    segments = segment_text(description)
    assert segments["responsibilities"] == [
        "Build new product features",
        "Collaborate with design",
    ]
    assert segments["daily_tasks"] == [
        "Attend standups",
        "Review pull requests",
    ]


def test_normalize_date_from_string():
    normalized = normalize_date("2023-05-01")
    assert isinstance(normalized, datetime)
    assert normalized.year == 2023
    assert normalized.month == 5
    assert normalized.day == 1


def test_normalize_date_rejects_invalid_string():
    with pytest.raises(ValueError):
        normalize_date("not a real date")
