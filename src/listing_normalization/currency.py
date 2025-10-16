from __future__ import annotations

from datetime import datetime, timedelta
from typing import Dict, Optional

import requests


class CurrencyConversionError(RuntimeError):
    """Raised when currency conversion cannot be completed."""


class CurrencyConverter:
    api_url = "https://api.exchangerate.host/latest"

    def __init__(
        self,
        base_currency: str = "USD",
        ttl: timedelta = timedelta(hours=12),
        fallback_rates: Optional[Dict[str, Dict[str, float]]] = None,
        session: Optional[requests.sessions.Session] = None,
    ) -> None:
        self.base_currency = base_currency.upper()
        self.ttl = ttl
        self.session = session or requests.Session()
        self.fallback_rates: Dict[str, Dict[str, float]] = {}
        if fallback_rates:
            for base, rates in fallback_rates.items():
                normalized_base = base.upper()
                self.fallback_rates[normalized_base] = {
                    currency.upper(): float(rate) for currency, rate in rates.items()
                }
        self._cache: Dict[str, Dict[str, object]] = {}

    def convert(self, amount: float, from_currency: str, to_currency: str) -> float:
        if amount is None:
            raise CurrencyConversionError("amount cannot be None")
        try:
            value = float(amount)
        except (TypeError, ValueError) as exc:
            raise CurrencyConversionError("amount must be numeric") from exc

        source = from_currency.upper()
        target = to_currency.upper()

        if source == target:
            return value

        rates = self._get_rates(self.base_currency)

        if source == self.base_currency:
            rate = rates.get(target)
            if rate is None:
                raise CurrencyConversionError(f"missing conversion rate for {target}")
            return value * rate

        if target == self.base_currency:
            rate = rates.get(source)
            if rate is None:
                raise CurrencyConversionError(f"missing conversion rate for {source}")
            if rate == 0:
                raise CurrencyConversionError("conversion rate cannot be zero")
            return value / rate

        amount_in_base = self.convert(value, source, self.base_currency)
        return self.convert(amount_in_base, self.base_currency, target)

    def _get_rates(self, base_currency: str) -> Dict[str, float]:
        base_currency = base_currency.upper()
        cached = self._cache.get(base_currency)
        now = datetime.utcnow()
        if cached:
            expires_at = cached.get("expires_at")
            if isinstance(expires_at, datetime) and expires_at > now:
                rates = cached.get("rates")
                if isinstance(rates, dict):
                    return rates

        try:
            response = self.session.get(
                self.api_url, params={"base": base_currency}, timeout=10
            )
            response.raise_for_status()
            payload = response.json()
            rates = payload.get("rates")
            if not isinstance(rates, dict) or not rates:
                raise CurrencyConversionError("malformed response from exchangerate.host")
            normalized_rates = {
                currency.upper(): float(rate) for currency, rate in rates.items()
            }
            self._cache[base_currency] = {
                "rates": normalized_rates,
                "expires_at": now + self.ttl,
            }
            return normalized_rates
        except (requests.RequestException, ValueError) as exc:
            fallback = self._fallback(base_currency)
            if fallback is not None:
                self._cache[base_currency] = {
                    "rates": fallback,
                    "expires_at": now + self.ttl,
                    "fallback": True,
                }
                return fallback
            raise CurrencyConversionError("unable to fetch currency rates") from exc

    def _fallback(self, base_currency: str) -> Optional[Dict[str, float]]:
        base_currency = base_currency.upper()
        direct = self.fallback_rates.get(base_currency)
        if direct:
            return direct
        return None
