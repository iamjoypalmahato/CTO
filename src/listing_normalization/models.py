from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Iterable, List, Optional

from pydantic import BaseModel, Field, root_validator, validator


class PayPeriod(str, Enum):
    HOURLY = "hourly"
    DAILY = "daily"
    WEEKLY = "weekly"
    BIWEEKLY = "biweekly"
    MONTHLY = "monthly"
    YEARLY = "yearly"


class WorkArrangement(str, Enum):
    ONSITE = "onsite"
    REMOTE = "remote"
    HYBRID = "hybrid"


class EmploymentType(str, Enum):
    FULL_TIME = "full_time"
    PART_TIME = "part_time"
    CONTRACT = "contract"
    INTERN = "intern"
    TEMPORARY = "temporary"
    FREELANCE = "freelance"


class SeniorityLevel(str, Enum):
    INTERN = "intern"
    JUNIOR = "junior"
    MID = "mid"
    SENIOR = "senior"
    LEAD = "lead"
    PRINCIPAL = "principal"
    DIRECTOR = "director"
    EXECUTIVE = "executive"


class Region(str, Enum):
    NORTH_AMERICA = "north_america"
    SOUTH_AMERICA = "south_america"
    EUROPE = "europe"
    AFRICA = "africa"
    ASIA = "asia"
    OCEANIA = "oceania"
    MIDDLE_EAST = "middle_east"


class TimestampedModel(BaseModel):
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    @validator("updated_at")
    def validate_updated_at(cls, value: datetime, values: dict) -> datetime:
        created_at: Optional[datetime] = values.get("created_at")
        if created_at and value < created_at:
            raise ValueError("updated_at cannot be earlier than created_at")
        return value

    class Config:
        allow_mutation = False


class Compensation(BaseModel):
    currency: str = Field(..., min_length=3, max_length=3)
    amount_min: Optional[float] = Field(None, ge=0)
    amount_max: Optional[float] = Field(None, ge=0)
    pay_period: PayPeriod = PayPeriod.YEARLY
    includes_equity: bool = False

    @validator("currency", pre=True)
    def normalize_currency(cls, value: str) -> str:
        if not value:
            raise ValueError("currency is required")
        return value.upper()

    @root_validator
    def validate_amounts(cls, values: dict) -> dict:
        amount_min = values.get("amount_min")
        amount_max = values.get("amount_max")
        if amount_min is None and amount_max is None:
            raise ValueError("at least one of amount_min or amount_max is required")
        if amount_min is not None and amount_max is not None and amount_min > amount_max:
            raise ValueError("amount_min cannot be greater than amount_max")
        return values


class Location(BaseModel):
    raw: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    country: Optional[str] = None
    region: Optional[Region] = None

    class Config:
        allow_mutation = False


class RoleSummary(TimestampedModel):
    normalized_title: str
    normalized_seniority: Optional[SeniorityLevel] = None
    employment_type: Optional[EmploymentType] = None
    work_arrangement: Optional[WorkArrangement] = None
    tags: List[str] = Field(default_factory=list)
    benefits: List[str] = Field(default_factory=list)
    responsibilities: List[str] = Field(default_factory=list)
    daily_tasks: List[str] = Field(default_factory=list)
    skills: List[str] = Field(default_factory=list)
    tools: List[str] = Field(default_factory=list)

    @validator(
        "tags",
        "benefits",
        "responsibilities",
        "daily_tasks",
        "skills",
        "tools",
        pre=True,
    )
    def default_list(cls, value: Optional[Iterable[str]]) -> List[str]:
        if value is None:
            return []
        if isinstance(value, str):
            value = [value]
        seen: List[str] = []
        for item in value:
            cleaned = item.strip()
            if cleaned and cleaned not in seen:
                seen.append(cleaned)
        return seen

    @validator("normalized_title")
    def validate_title(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("normalized_title cannot be empty")
        return value.strip()


class Listing(TimestampedModel):
    listing_id: str
    title: str
    company_name: str
    description: str
    role_summary: RoleSummary
    compensation: Optional[Compensation] = None
    location: Optional[Location] = None
    remote: Optional[bool] = None
    posted_at: Optional[datetime] = None
    source: Optional[str] = None
    job_url: Optional[str] = None

    @validator("listing_id", "title", "company_name", "description")
    def required_text(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("field cannot be blank")
        return value.strip()

    @validator("posted_at", pre=True)
    def ensure_datetime(cls, value: Optional[datetime]) -> Optional[datetime]:
        if value is None:
            return value
        if isinstance(value, datetime):
            return value
        raise TypeError("posted_at must be a datetime instance")

    @validator("job_url", pre=True)
    def normalize_job_url(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        if not isinstance(value, str):
            raise TypeError("job_url must be a string")
        return value.strip()

    def key_fields(self) -> str:
        parts = [
            self.company_name,
            self.role_summary.normalized_title if self.role_summary else "",
            self.title,
            self.location.raw if self.location else "",
            self.description,
        ]
        normalized_parts = [" ".join(part.split()) for part in parts if part]
        return " ".join(normalized_parts).lower()

    class Config:
        allow_mutation = False
