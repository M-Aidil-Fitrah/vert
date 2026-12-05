import pytest


@pytest.fixture
def xdg(tmp_path, monkeypatch):
    """Point XDG config/cache dirs at a temporary location."""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    return tmp_path
