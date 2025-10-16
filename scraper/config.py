from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any, Dict, Mapping, Type

from .adapters import BaseAdapter, CryptoJobsListAdapter


def _env_flag(name: str, default: bool = True) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    normalized = value.strip().lower()
    return normalized in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class SourceSettings:
    adapter: Type[BaseAdapter]
    default_enabled: bool = True
    env_var: str | None = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def is_enabled(self) -> bool:
        if not self.env_var:
            return self.default_enabled
        return _env_flag(self.env_var, self.default_enabled)


SOURCE_REGISTRY: Mapping[str, SourceSettings] = {
    "cryptojobslist": SourceSettings(
        adapter=CryptoJobsListAdapter,
        default_enabled=True,
        env_var="SCRAPER_ENABLE_CRYPTOJOBSLIST",
        metadata={"base_url": CryptoJobsListAdapter.BASE_URL},
    )
}


def get_enabled_sources() -> Dict[str, SourceSettings]:
    return {name: settings for name, settings in SOURCE_REGISTRY.items() if settings.is_enabled()}


__all__ = ["SourceSettings", "SOURCE_REGISTRY", "get_enabled_sources"]
