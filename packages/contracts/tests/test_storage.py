import pytest

from multivers_contracts import storage
from multivers_contracts.storage import LocalClient, get_bytes, make_client, put_bytes, repo_root, storage_dir


@pytest.fixture
def client(tmp_path):
    c = LocalClient(tmp_path)
    c.make_bucket("multivers")
    return c


def test_roundtrip_pastreaza_datele_si_tipul(client):
    put_bytes(client, "multivers", "tracks/trk_1/master.wav", b"RIFF1234", "audio/wav")
    assert get_bytes(client, "multivers", "tracks/trk_1/master.wav") == b"RIFF1234"
    assert client.stat_object("multivers", "tracks/trk_1/master.wav").content_type == "audio/wav"


def test_suprascrierea_inlocuieste_fisierul(client):
    put_bytes(client, "multivers", "tracks/trk_1/variants/sped_up.wav", b"vechi")
    put_bytes(client, "multivers", "tracks/trk_1/variants/sped_up.wav", b"nou")
    assert get_bytes(client, "multivers", "tracks/trk_1/variants/sped_up.wav") == b"nou"
    assert not list(client.root.rglob("*.tmp"))


def test_lipsa_ridica_eroare(client):
    with pytest.raises(FileNotFoundError):
        get_bytes(client, "multivers", "tracks/nu_exista.wav")


@pytest.mark.parametrize("key", ["../afara.wav", "tracks/../../afara.wav", "/etc/passwd", "tracks//x.wav",
                                 "tracks\\x.wav", "C:/x.wav", "", "tracks/x.wav.meta.json", "tracks/x.wav.tmp"])
def test_cheile_periculoase_sunt_refuzate(client, key):
    with pytest.raises(ValueError):
        put_bytes(client, "multivers", key, b"x")
    assert not (client.root.parent / "afara.wav").exists()


def test_bucket_invalid_e_refuzat(client):
    with pytest.raises(ValueError):
        put_bytes(client, "../alt", "tracks/x.wav", b"x")


def test_metadata_de_criptare_e_citita(client, monkeypatch):
    class Plic:
        @staticmethod
        def encrypt_bytes(data):
            return b"enc:" + data

        @staticmethod
        def decrypt_bytes(data):
            assert data.startswith(b"enc:")
            return data[4:]

    monkeypatch.setattr(storage, "_envelope", Plic)
    put_bytes(client, "multivers", "tracks/trk_1/master.wav", b"audio")
    assert (client.root / "multivers/tracks/trk_1/master.wav").read_bytes() == b"enc:audio"
    assert get_bytes(client, "multivers", "tracks/trk_1/master.wav") == b"audio"


def test_make_client_local_implicit(tmp_path, monkeypatch):
    (tmp_path / "AGENTS.md").write_text("x")
    (tmp_path / "apps/api").mkdir(parents=True)
    monkeypatch.chdir(tmp_path / "apps/api")
    monkeypatch.delenv("MULTIVERS_STORAGE", raising=False)
    monkeypatch.delenv("MULTIVERS_STORAGE_DIR", raising=False)
    c = make_client()
    assert isinstance(c, LocalClient)
    assert repo_root() == tmp_path.resolve()
    assert c.root == (tmp_path / "data/obiecte").resolve()
    assert storage_dir("./alt") == tmp_path.resolve() / "alt"


def test_make_client_refuza_tip_necunoscut():
    with pytest.raises(ValueError):
        make_client(backend="ftp")


def test_repo_root_din_afara_repo_ului(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)  # un worker pornit din alt folder găsește tot rădăcina repo-ului
    assert (repo_root() / "AGENTS.md").is_file()
