from datetime import timedelta

import pytest
import requests

from listing_normalization.currency import CurrencyConversionError, CurrencyConverter


class DummyResponse:
    def __init__(self, payload: dict, status_code: int = 200) -> None:
        self.payload = payload
        self.status_code = status_code

    def json(self) -> dict:
        return self.payload

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise requests.HTTPError(f"status: {self.status_code}")


class QueueSession:
    def __init__(self, responses: list[DummyResponse]) -> None:
        self._responses = responses
        self.calls = 0

    def get(self, *args, **kwargs) -> DummyResponse:
        self.calls += 1
        if not self._responses:
            raise requests.RequestException("No more responses")
        return self._responses.pop(0)


def test_currency_converter_uses_cache():
    payload = {"rates": {"EUR": 0.9, "GBP": 0.8}}
    session = QueueSession([DummyResponse(payload)])
    converter = CurrencyConverter(session=session, ttl=timedelta(hours=6))

    usd_to_eur = converter.convert(100, "USD", "EUR")
    eur_to_gbp = converter.convert(100, "EUR", "GBP")
    eur_to_usd = converter.convert(100, "EUR", "USD")
    usd_to_gbp = converter.convert(1, "USD", "GBP")

    assert pytest.approx(usd_to_eur, rel=1e-6) == 90
    assert pytest.approx(eur_to_gbp, rel=1e-6) == pytest.approx(eur_to_usd * usd_to_gbp, rel=1e-6)
    assert session.calls == 1


def test_currency_converter_fallback_rates():
    session = QueueSession([])
    converter = CurrencyConverter(
        session=session,
        fallback_rates={"USD": {"EUR": 0.85, "GBP": 0.75}},
        ttl=timedelta(minutes=1),
    )
    assert pytest.approx(converter.convert(100, "USD", "EUR"), rel=1e-6) == 85


def test_currency_converter_raises_without_fallback():
    session = QueueSession([])
    converter = CurrencyConverter(session=session, ttl=timedelta(minutes=1))
    with pytest.raises(CurrencyConversionError):
        converter.convert(10, "USD", "EUR")


def test_currency_converter_same_currency():
    payload = {"rates": {"EUR": 0.9}}
    session = QueueSession([DummyResponse(payload)])
    converter = CurrencyConverter(session=session)
    assert converter.convert(50, "USD", "USD") == 50
