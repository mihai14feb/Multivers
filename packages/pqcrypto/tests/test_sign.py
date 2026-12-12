import json

import pytest

from multivers_pqcrypto import keys, sign

APPROVAL = json.dumps({"token": "tok_1", "track_id": "trk_1", "items": [{"variant_id": "var_1", "decision": "approved"}],
                       "submitted_at": "2026-12-13T10:00:00+00:00"}, sort_keys=True, separators=(",", ":")).encode()
MANIFEST = json.dumps({"id": "rel_1", "items": [{"variant_id": "var_1", "sha256": "ab" * 32}]}, sort_keys=True).encode()


@pytest.mark.parametrize("message", [APPROVAL, MANIFEST, b""])
def test_sign_and_verify(message):
    signature, key_id = sign.sign(message)
    assert len(signature) == 3309
    assert key_id.startswith("mldsa65:")
    assert sign.verify(message, signature, key_id)


def test_key_id_is_stable_across_loads():
    _, a = sign.sign(APPROVAL)
    keys._cached.cache_clear()
    signature, b = sign.sign(APPROVAL)
    assert a == b
    assert sign.verify(APPROVAL, signature, a)


def test_modified_message_fails():
    signature, key_id = sign.sign(APPROVAL)
    assert not sign.verify(APPROVAL.replace(b"approved", b"rejected"), signature, key_id)
    assert not sign.verify(APPROVAL.replace(b"2026-12-13", b"2026-12-14"), signature, key_id)


@pytest.mark.parametrize("where", [0, 1000, 3308])
def test_modified_signature_fails(where):
    signature, key_id = sign.sign(MANIFEST)
    bad = bytearray(signature)
    bad[where] ^= 0x01
    assert not sign.verify(MANIFEST, bytes(bad), key_id)


def test_truncated_or_empty_signature_fails():
    signature, key_id = sign.sign(MANIFEST)
    assert not sign.verify(MANIFEST, signature[:-1], key_id)
    assert not sign.verify(MANIFEST, b"", key_id)


def test_wrong_key_fails():
    signature, key_id = sign.sign(APPROVAL)
    other = keys.generate()
    assert not sign.verify(APPROVAL, signature, key_id, other)
    assert not sign.verify(APPROVAL, signature, sign.key_id_of(sign.public_key(other)), other)


def test_unknown_key_id_fails():
    signature, _ = sign.sign(APPROVAL)
    assert not sign.verify(APPROVAL, signature, "mldsa65:0000000000000000")


def test_verify_with_exported_public_key():
    signature, key_id = sign.sign(MANIFEST)
    public = sign.public_key()
    keys._cached.cache_clear()
    assert sign.verify(MANIFEST, signature, key_id, keys.generate(), public)


def test_signatures_differ_between_keys():
    a, ka = sign.sign(APPROVAL)
    b, kb = sign.sign(APPROVAL, keys.generate())
    assert ka != kb and a != b
