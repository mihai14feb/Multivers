import pytest

from multivers_pqcrypto import envelope, keys
from multivers_pqcrypto.envelope import DecryptionError

DATA = b"RIFF" + bytes(range(256)) * 400


def test_roundtrip_with_master_key():
    blob = envelope.encrypt_bytes(DATA)
    assert DATA not in blob
    assert envelope.decrypt_bytes(blob) == DATA


def test_empty_and_memoryview():
    assert envelope.decrypt_bytes(envelope.encrypt_bytes(b"")) == b""
    assert envelope.decrypt_bytes(memoryview(envelope.encrypt_bytes(memoryview(DATA)))) == DATA


def test_each_file_gets_fresh_key_and_nonce():
    a, b = envelope.encrypt_bytes(DATA), envelope.encrypt_bytes(DATA)
    assert a != b
    assert a[:envelope.HEADER] != b[:envelope.HEADER]


def test_overhead_is_fixed():
    assert len(envelope.encrypt_bytes(DATA)) == len(DATA) + envelope.HEADER + 16


def test_wrong_master_key_fails():
    blob = envelope.encrypt_bytes(DATA)
    with pytest.raises(DecryptionError, match="altă cheie"):
        envelope.decrypt_bytes(blob, keys.generate())


def test_wrong_key_with_forged_key_id_fails():
    blob = bytearray(envelope.encrypt_bytes(DATA))
    other = keys.generate()
    blob[len(envelope.MAGIC):len(envelope.MAGIC) + envelope.KEY_ID] = bytes.fromhex(other.key_id)
    with pytest.raises(DecryptionError, match="modificat"):
        envelope.decrypt_bytes(bytes(blob), other)


@pytest.mark.parametrize("where", [5, 13, 600, 1101, 1140, 1170, 1195, envelope.HEADER, envelope.HEADER + 500, -1])
def test_any_flipped_byte_fails(where):
    blob = bytearray(envelope.encrypt_bytes(DATA))
    blob[where] ^= 0x01
    with pytest.raises(DecryptionError):
        envelope.decrypt_bytes(bytes(blob))


def test_truncated_fails():
    blob = envelope.encrypt_bytes(DATA)
    for cut in (blob[:-1], blob[:envelope.HEADER], blob[:10], b""):
        with pytest.raises(DecryptionError):
            envelope.decrypt_bytes(cut)


def test_appended_bytes_fail():
    with pytest.raises(DecryptionError):
        envelope.decrypt_bytes(envelope.encrypt_bytes(DATA) + b"\x00")


def test_plaintext_is_rejected():
    with pytest.raises(DecryptionError, match="Nu e un fișier criptat"):
        envelope.decrypt_bytes(DATA)


def test_swapping_bodies_between_files_fails():
    a, b = envelope.encrypt_bytes(DATA), envelope.encrypt_bytes(DATA)
    with pytest.raises(DecryptionError):
        envelope.decrypt_bytes(a[:envelope.HEADER] + b[envelope.HEADER:])


def test_file_roundtrip(tmp_path):
    src = tmp_path / "master.wav"
    src.write_bytes(DATA)
    enc = envelope.encrypt_file(src)
    assert enc.name == "master.wav.enc"
    assert DATA not in enc.read_bytes()
    src.unlink()
    assert envelope.decrypt_file(enc) == src
    assert src.read_bytes() == DATA
    assert envelope.decrypt_file(enc, tmp_path / "copie.wav").read_bytes() == DATA


def test_tampered_file_fails_and_writes_nothing(tmp_path):
    src = tmp_path / "clip.mp4"
    src.write_bytes(DATA)
    enc = envelope.encrypt_file(src, tmp_path / "clip.bin")
    raw = bytearray(enc.read_bytes())
    raw[-20] ^= 0xFF
    enc.write_bytes(bytes(raw))
    out = tmp_path / "out.mp4"
    with pytest.raises(DecryptionError):
        envelope.decrypt_file(enc, out)
    assert not out.exists()
