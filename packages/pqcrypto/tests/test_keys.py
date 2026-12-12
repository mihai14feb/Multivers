import sys

import pytest

from multivers_pqcrypto import envelope, keys


def test_created_on_first_use(master_key_path):
    assert not master_key_path.exists()
    key = keys.master_key()
    assert master_key_path.is_file()
    assert keys.from_bytes(master_key_path.read_bytes()).key_id == key.key_id


@pytest.mark.skipif(sys.platform == "win32", reason="permisiunile POSIX")
def test_file_is_private(master_key_path):
    keys.master_key()
    assert master_key_path.stat().st_mode & 0o077 == 0


def test_same_key_across_loads(master_key_path):
    blob = envelope.encrypt_bytes(b"date")
    keys._cached.cache_clear()
    assert envelope.decrypt_bytes(blob) == b"date"
    assert keys.load_or_create(master_key_path).key_id == keys.master_key().key_id


def test_existing_key_is_never_overwritten(master_key_path):
    first = keys.master_key()
    assert keys.save(keys.generate(), master_key_path) is False
    assert keys.load_or_create(master_key_path).key_id == first.key_id


def test_serialization_roundtrip():
    key = keys.generate()
    back = keys.from_bytes(keys.to_bytes(key))
    assert back.key_id == key.key_id
    assert back.mldsa_seed == key.mldsa_seed


@pytest.mark.parametrize("raw", [b"", b"nu e json", b'{"format": "altceva"}', b'{"format": "multivers-master-key/1", "x25519": "AA=="}'])
def test_corrupt_key_file_fails(master_key_path, raw):
    master_key_path.parent.mkdir(parents=True)
    master_key_path.write_bytes(raw)
    with pytest.raises(ValueError, match="stricat"):
        keys.master_key()


def test_relative_path_resolves_from_repo_root(monkeypatch, tmp_path):
    repo = tmp_path / "repo"
    (repo / "apps" / "api").mkdir(parents=True)
    (repo / "AGENTS.md").write_text("")
    monkeypatch.chdir(repo / "apps" / "api")
    monkeypatch.setenv(keys.ENV, "./data/keys/multivers_master_key")
    assert keys.key_path() == repo.resolve() / "data" / "keys" / "multivers_master_key"


def test_default_path(monkeypatch):
    monkeypatch.delenv(keys.ENV)
    assert keys.key_path() == keys.repo_root() / "data" / "keys" / "multivers_master_key"


def test_absolute_path_kept(tmp_path):
    assert keys.key_path(tmp_path / "k") == tmp_path / "k"
