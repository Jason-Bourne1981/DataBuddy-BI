"""Unit test for app.config.Settings — Sprint 1 Task 1.1."""
from app.config import Settings


def test_settings_loads_from_env(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://test:test@localhost/test")
    s = Settings()
    assert s.database_url == "postgresql://test:test@localhost/test"


def test_settings_has_defaults(monkeypatch):
    # Strip env vars that other tests may have set, to verify real defaults
    for key in ("DATABASE_URL", "DORIS_HOST", "DORIS_PORT", "DORIS_DATABASE", "CLAUDE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    s = Settings(_env_file=None)
    assert s.doris_port == 9030
    assert s.doris_database == "databuddy_demo"
