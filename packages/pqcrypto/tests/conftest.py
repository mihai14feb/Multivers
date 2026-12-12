import pytest

from multivers_pqcrypto import keys


@pytest.fixture(autouse=True)
def master_key_path(tmp_path, monkeypatch):
    path = tmp_path / "keys" / "multivers_master_key"
    monkeypatch.setenv(keys.ENV, str(path))
    keys._cached.cache_clear()
    yield path
    keys._cached.cache_clear()
