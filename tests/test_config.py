from scraper.config import SOURCE_REGISTRY, get_enabled_sources


def test_cryptojobslist_enabled_by_default(monkeypatch):
    monkeypatch.delenv("SCRAPER_ENABLE_CRYPTOJOBSLIST", raising=False)
    settings = SOURCE_REGISTRY["cryptojobslist"]
    assert settings.is_enabled() is True
    assert settings.adapter.__name__ == "CryptoJobsListAdapter"


def test_cryptojobslist_can_be_disabled(monkeypatch):
    settings = SOURCE_REGISTRY["cryptojobslist"]
    monkeypatch.setenv("SCRAPER_ENABLE_CRYPTOJOBSLIST", "0")
    assert settings.is_enabled() is False
    enabled = get_enabled_sources()
    assert "cryptojobslist" not in enabled
