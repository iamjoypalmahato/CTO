from __future__ import annotations

import re

from datetime import date, datetime
from typing import Dict, Iterable, List, Optional, Tuple

import dateparser

from .models import (
    Compensation,
    EmploymentType,
    Location,
    PayPeriod,
    Region,
    SeniorityLevel,
    WorkArrangement,
)


ROLE_TAXONOMY: Dict[str, str] = {
    "software engineer": "Software Engineer",
    "software developer": "Software Engineer",
    "backend engineer": "Backend Engineer",
    "backend developer": "Backend Engineer",
    "frontend engineer": "Frontend Engineer",
    "frontend developer": "Frontend Engineer",
    "full stack engineer": "Full Stack Engineer",
    "data scientist": "Data Scientist",
    "data analyst": "Data Analyst",
    "machine learning engineer": "Machine Learning Engineer",
    "product manager": "Product Manager",
    "project manager": "Project Manager",
    "product designer": "Product Designer",
    "ux designer": "Product Designer",
    "ui designer": "Product Designer",
    "devops engineer": "DevOps Engineer",
    "site reliability engineer": "Site Reliability Engineer",
    "qa engineer": "QA Engineer",
    "quality assurance engineer": "QA Engineer",
    "systems engineer": "Systems Engineer",
    "security engineer": "Security Engineer",
}

SENIORITY_MARKERS = {
    "intern": SeniorityLevel.INTERN,
    "internship": SeniorityLevel.INTERN,
    "junior": SeniorityLevel.JUNIOR,
    "jr": SeniorityLevel.JUNIOR,
    "associate": SeniorityLevel.JUNIOR,
    "mid": SeniorityLevel.MID,
    "midlevel": SeniorityLevel.MID,
    "mid-level": SeniorityLevel.MID,
    "staff": SeniorityLevel.LEAD,
    "lead": SeniorityLevel.LEAD,
    "principal": SeniorityLevel.PRINCIPAL,
    "senior": SeniorityLevel.SENIOR,
    "sr": SeniorityLevel.SENIOR,
    "director": SeniorityLevel.DIRECTOR,
    "head": SeniorityLevel.DIRECTOR,
    "vp": SeniorityLevel.EXECUTIVE,
    "vice president": SeniorityLevel.EXECUTIVE,
    "chief": SeniorityLevel.EXECUTIVE,
    "cto": SeniorityLevel.EXECUTIVE,
    "ceo": SeniorityLevel.EXECUTIVE,
}

REMOTE_KEYWORDS = [
    "remote",
    "work from home",
    "distributed team",
    "telecommute",
    "fully remote",
]

ONSITE_KEYWORDS = [
    "on-site",
    "onsite",
    "office-based",
]

HYBRID_KEYWORDS = [
    "hybrid",
    "flexible location",
    "partially remote",
]

PAY_PERIOD_KEYWORDS: Dict[PayPeriod, Tuple[str, ...]] = {
    PayPeriod.YEARLY: ("per year", "per annum", "annually", "a year", "yr"),
    PayPeriod.MONTHLY: ("per month", "monthly"),
    PayPeriod.WEEKLY: ("per week", "weekly"),
    PayPeriod.BIWEEKLY: ("bi-weekly", "biweekly"),
    PayPeriod.DAILY: ("per day", "daily"),
    PayPeriod.HOURLY: ("per hour", "hourly", "hr", "per hr"),
}

CURRENCY_SYMBOLS: Dict[str, str] = {
    "$": "USD",
    "£": "GBP",
    "€": "EUR",
    "¥": "JPY",
    "₽": "RUB",
    "₹": "INR",
    "C$": "CAD",
    "A$": "AUD",
}

PAY_TYPE_ALIASES = {
    "annum": PayPeriod.YEARLY,
    "salary": PayPeriod.YEARLY,
    "annual": PayPeriod.YEARLY,
    "monthly": PayPeriod.MONTHLY,
    "day": PayPeriod.DAILY,
    "hour": PayPeriod.HOURLY,
    "hr": PayPeriod.HOURLY,
}

US_STATES = {
    "AL",
    "AK",
    "AZ",
    "AR",
    "CA",
    "CO",
    "CT",
    "DE",
    "FL",
    "GA",
    "HI",
    "ID",
    "IL",
    "IN",
    "IA",
    "KS",
    "KY",
    "LA",
    "ME",
    "MD",
    "MA",
    "MI",
    "MN",
    "MS",
    "MO",
    "MT",
    "NE",
    "NV",
    "NH",
    "NJ",
    "NM",
    "NY",
    "NC",
    "ND",
    "OH",
    "OK",
    "OR",
    "PA",
    "RI",
    "SC",
    "SD",
    "TN",
    "TX",
    "UT",
    "VT",
    "VA",
    "WA",
    "WV",
    "WI",
    "WY",
}

CANADIAN_PROVINCES = {
    "AB",
    "BC",
    "MB",
    "NB",
    "NL",
    "NS",
    "NT",
    "NU",
    "ON",
    "PE",
    "QC",
    "SK",
    "YT",
}

COUNTRY_ALIASES: Dict[str, str] = {
    "USA": "United States",
    "US": "United States",
    "UNITED STATES": "United States",
    "UNITED STATES OF AMERICA": "United States",
    "U.S.": "United States",
    "UK": "United Kingdom",
    "U.K.": "United Kingdom",
    "BRITAIN": "United Kingdom",
    "ENGLAND": "United Kingdom",
    "SCOTLAND": "United Kingdom",
    "WALES": "United Kingdom",
    "UAE": "United Arab Emirates",
    "KOREA": "South Korea",
    "REPUBLIC OF KOREA": "South Korea",
    "S. KOREA": "South Korea",
}

REGION_BY_COUNTRY: Dict[str, Region] = {
    "United States": Region.NORTH_AMERICA,
    "Canada": Region.NORTH_AMERICA,
    "Mexico": Region.NORTH_AMERICA,
    "Brazil": Region.SOUTH_AMERICA,
    "Argentina": Region.SOUTH_AMERICA,
    "United Kingdom": Region.EUROPE,
    "Germany": Region.EUROPE,
    "France": Region.EUROPE,
    "Spain": Region.EUROPE,
    "Italy": Region.EUROPE,
    "Netherlands": Region.EUROPE,
    "Ireland": Region.EUROPE,
    "Sweden": Region.EUROPE,
    "Norway": Region.EUROPE,
    "Denmark": Region.EUROPE,
    "Poland": Region.EUROPE,
    "Portugal": Region.EUROPE,
    "Switzerland": Region.EUROPE,
    "India": Region.ASIA,
    "China": Region.ASIA,
    "Japan": Region.ASIA,
    "Singapore": Region.ASIA,
    "Australia": Region.OCEANIA,
    "New Zealand": Region.OCEANIA,
    "South Africa": Region.AFRICA,
    "Nigeria": Region.AFRICA,
    "Egypt": Region.AFRICA,
    "United Arab Emirates": Region.MIDDLE_EAST,
    "Israel": Region.MIDDLE_EAST,
    "Saudi Arabia": Region.MIDDLE_EAST,
}

BENEFIT_SYNONYMS: Dict[str, Tuple[str, ...]] = {
    "health insurance": ("health insurance", "medical", "healthcare", "medical insurance"),
    "dental insurance": ("dental",),
    "vision insurance": ("vision",),
    "retirement plan": ("401k", "retirement", "pension"),
    "paid time off": (
        "pto",
        "paid time off",
        "vacation",
        "holiday",
        "vacation days",
        "unlimited pto",
    ),
    "parental leave": ("parental", "maternity", "paternity"),
    "bonus": ("bonus", "annual bonus", "performance bonus"),
    "equity": ("stock", "equity", "stock options"),
    "wellness stipend": ("wellness", "gym"),
}

TAG_SYNONYMS: Dict[str, str] = {
    "frontend": "front-end",
    "front end": "front-end",
    "front-end": "front-end",
    "back-end": "back-end",
    "backend": "back-end",
    "machine learning": "machine-learning",
    "ml": "machine-learning",
    "ai": "artificial-intelligence",
    "artificial intelligence": "artificial-intelligence",
    "devops": "devops",
    "data science": "data-science",
}

SKILL_KEYWORDS = {
    "python",
    "javascript",
    "java",
    "go",
    "sql",
    "c++",
    "communication",
    "leadership",
    "project management",
    "data analysis",
    "machine learning",
}

TOOL_KEYWORDS = {
    "aws",
    "gcp",
    "azure",
    "docker",
    "kubernetes",
    "jira",
    "figma",
    "salesforce",
    "tableau",
}

RESPONSIBILITY_SECTION_PATTERN = re.compile(
    r"\b(responsibilit(?:y|ies)|you will|responsible for)\b", re.IGNORECASE
)
DAILY_TASK_SECTION_PATTERN = re.compile(
    r"\b(daily|day[- ]to[- ]day|typical day|daily tasks)\b", re.IGNORECASE
)
BULLET_PATTERN = re.compile(r"^[\-\*\u2022]\s*")

SALARY_AMOUNT_PATTERN = re.compile(
    r"(?P<currency>[A-Za-z]{3}|[$€£¥₹]|C\$|A\$)?\s*"
    r"(?P<amount>\d{1,3}(?:[\.,]\d{3})*(?:[\.,]\d+)?|\d+(?:\.\d+)?)"
    r"\s*(?P<suffix>[kKmM]?)"
)


def normalize_role_title(title: str) -> str:
    if not title or not title.strip():
        raise ValueError("title cannot be empty")
    cleaned = title.strip()
    simplified = _simplify_role_title(cleaned)
    canonical = ROLE_TAXONOMY.get(simplified)
    if canonical:
        return canonical

    base_key = _strip_seniority_terms(simplified)
    canonical = ROLE_TAXONOMY.get(base_key)
    return canonical or cleaned.title()


def infer_seniority(text: str) -> Optional[SeniorityLevel]:
    if not text:
        return None
    lowered = text.lower()
    for marker, level in SENIORITY_MARKERS.items():
        if re.search(rf"\b{re.escape(marker)}\b", lowered):
            return level
    return None


def parse_salary(raw: str, default_currency: str = "USD") -> Optional[Compensation]:
    if not raw or not raw.strip():
        return None

    matches = list(SALARY_AMOUNT_PATTERN.finditer(raw))
    if not matches:
        return None

    amounts: List[float] = []
    currency: Optional[str] = None
    for match in matches:
        currency_symbol = match.group("currency") or ""
        amount_text = match.group("amount")
        suffix = match.group("suffix") or ""

        normalized_amount = float(amount_text.replace(",", "").replace(" ", ""))
        if suffix.lower() == "k":
            normalized_amount *= 1_000
        elif suffix.lower() == "m":
            normalized_amount *= 1_000_000

        amounts.append(normalized_amount)
        if currency is None and currency_symbol:
            currency = _resolve_currency(currency_symbol)

    pay_period = _detect_pay_period(raw)
    currency = currency or default_currency.upper()
    amounts.sort()

    text_lower = raw.lower()
    if len(amounts) == 1:
        amount = amounts[0]
        if any(keyword in text_lower for keyword in ("up to", "maximum", "cap")):
            return Compensation(currency=currency, amount_min=None, amount_max=amount, pay_period=pay_period)
        if any(keyword in text_lower for keyword in ("starting", "minimum", "from")):
            return Compensation(currency=currency, amount_min=amount, amount_max=None, pay_period=pay_period)
        return Compensation(
            currency=currency,
            amount_min=amount,
            amount_max=amount,
            pay_period=pay_period,
        )

    return Compensation(
        currency=currency,
        amount_min=amounts[0],
        amount_max=amounts[-1],
        pay_period=pay_period,
    )


def _detect_pay_period(raw: str) -> PayPeriod:
    lowered = raw.lower()
    for period, keywords in PAY_PERIOD_KEYWORDS.items():
        for keyword in keywords:
            if keyword in lowered:
                return period
    for alias, period in PAY_TYPE_ALIASES.items():
        if alias in lowered:
            return period
    return PayPeriod.YEARLY


def _resolve_currency(symbol_or_code: str) -> str:
    text = symbol_or_code.upper()
    if text in CURRENCY_SYMBOLS.values():
        return text
    if text in CURRENCY_SYMBOLS:
        return CURRENCY_SYMBOLS[text]
    return text


def _simplify_role_title(title: str) -> str:
    lowered = title.lower()
    lowered = re.sub(r"[^a-z0-9\s]", " ", lowered)
    lowered = re.sub(r"\s+", " ", lowered).strip()
    return lowered


def _strip_seniority_terms(title: str) -> str:
    words = [word for word in title.split() if word not in SENIORITY_MARKERS]
    return " ".join(words).strip()


def normalize_work_type(text: str) -> Optional[WorkArrangement]:
    if not text:
        return None
    lowered = text.lower()
    if any(keyword in lowered for keyword in HYBRID_KEYWORDS):
        return WorkArrangement.HYBRID
    if any(keyword in lowered for keyword in REMOTE_KEYWORDS):
        return WorkArrangement.REMOTE
    if any(keyword in lowered for keyword in ONSITE_KEYWORDS):
        return WorkArrangement.ONSITE
    return None


def normalize_employment_type(text: str) -> Optional[EmploymentType]:
    if not text:
        return None
    lowered = text.lower()
    if "full" in lowered and "time" in lowered:
        return EmploymentType.FULL_TIME
    if "part" in lowered and "time" in lowered:
        return EmploymentType.PART_TIME
    if "contract" in lowered or "consultant" in lowered:
        return EmploymentType.CONTRACT
    if "intern" in lowered:
        return EmploymentType.INTERN
    if "temporary" in lowered or "temp" in lowered:
        return EmploymentType.TEMPORARY
    if "freelance" in lowered:
        return EmploymentType.FREELANCE
    return None


def parse_location(raw: str) -> Location:
    if not raw or not raw.strip():
        return Location(raw=raw)

    parts = [part.strip() for part in re.split(r"[,/|]", raw) if part.strip()]
    city: Optional[str] = None
    state: Optional[str] = None
    country: Optional[str] = None

    for part in parts:
        upper = part.upper()
        if upper in US_STATES or upper in CANADIAN_PROVINCES:
            state = upper
            continue
        resolved_country = COUNTRY_ALIASES.get(upper, part)
        if resolved_country in REGION_BY_COUNTRY:
            country = resolved_country
            continue
        if not city:
            city = part

    if not country and parts:
        potential_country = parts[-1]
        resolved_country = COUNTRY_ALIASES.get(potential_country.upper(), potential_country)
        if resolved_country in REGION_BY_COUNTRY:
            country = resolved_country
        elif state and state in CANADIAN_PROVINCES:
            country = "Canada"
        elif state and state in US_STATES:
            country = "United States"

    region = REGION_BY_COUNTRY.get(country) if country else None

    return Location(raw=raw, city=city, state=state, country=country, region=region)


def infer_remote(description: Optional[str] = None, location_text: Optional[str] = None) -> Optional[bool]:
    combined_parts = [part.lower() for part in (description, location_text) if part]
    if not combined_parts:
        return None
    text = " ".join(combined_parts)
    if any(keyword in text for keyword in HYBRID_KEYWORDS):
        return None
    if any(keyword in text for keyword in REMOTE_KEYWORDS):
        return True
    if any(keyword in text for keyword in ONSITE_KEYWORDS):
        return False
    return None


def parse_benefits(raw: Optional[Iterable[str] | str]) -> List[str]:
    if not raw:
        return []
    if isinstance(raw, str):
        candidates = re.split(r"[\n;,]", raw)
    else:
        candidates = list(raw)

    normalized: List[str] = []
    for candidate in candidates:
        item = candidate.strip().lower()
        if not item:
            continue
        matched = False
        for canonical, synonyms in BENEFIT_SYNONYMS.items():
            if any(term in item for term in synonyms):
                if canonical not in normalized:
                    normalized.append(canonical)
                matched = True
                break
        if not matched:
            normalized_name = candidate.strip().lower()
            if normalized_name and normalized_name not in normalized:
                normalized.append(normalized_name)
    return normalized


def standardize_tags(raw: Optional[Iterable[str] | str]) -> List[str]:
    if not raw:
        return []
    if isinstance(raw, str):
        tokens = re.split(r"[\n,]", raw)
    else:
        tokens = list(raw)

    normalized: List[str] = []
    for token in tokens:
        clean = token.strip().lower()
        if not clean:
            continue
        clean = clean.replace("/", " ")
        canonical = TAG_SYNONYMS.get(clean)
        if not canonical:
            canonical = clean.replace(" ", "-")
        if canonical not in normalized:
            normalized.append(canonical)
    return normalized


def extract_skills_and_tools(text: str) -> Tuple[List[str], List[str]]:
    if not text:
        return ([], [])
    lowered = text.lower()
    skills: List[str] = []
    tools: List[str] = []
    for keyword in SKILL_KEYWORDS:
        if re.search(rf"\b{re.escape(keyword)}\b", lowered):
            skills.append(keyword)
    for keyword in TOOL_KEYWORDS:
        if re.search(rf"\b{re.escape(keyword)}\b", lowered):
            tools.append(keyword)
    return (skills, tools)


def segment_text(description: str) -> Dict[str, List[str]]:
    segments = {"responsibilities": [], "daily_tasks": []}
    if not description:
        return segments

    current_section = "responsibilities"
    for line in description.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if RESPONSIBILITY_SECTION_PATTERN.search(stripped):
            current_section = "responsibilities"
            continue
        if DAILY_TASK_SECTION_PATTERN.search(stripped):
            current_section = "daily_tasks"
            continue
        if BULLET_PATTERN.match(stripped):
            item = BULLET_PATTERN.sub("", stripped).strip()
        else:
            item = stripped
        if len(item.split()) < 2:
            continue
        if item not in segments[current_section]:
            segments[current_section].append(item)
    return segments


def normalize_date(value: date | datetime | str) -> datetime:
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day)
    if isinstance(value, str):
        parsed = dateparser.parse(value, settings={"RETURN_AS_TIMEZONE_AWARE": False})
        if parsed:
            return parsed
        raise ValueError(f"unable to parse date string: {value}")
    raise TypeError("value must be a date, datetime, or string")
