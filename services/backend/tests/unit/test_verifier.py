# services/backend/tests/unit/test_verifier.py
import hashlib
import hmac

from backend.webhook.verifier import verify_whatsapp_signature


def _make_signature(payload: bytes, secret: str) -> str:
    digest = hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def test_valid_signature_passes():
    payload = b'{"test": "data"}'
    secret = "my-secret"
    sig = _make_signature(payload, secret)
    assert verify_whatsapp_signature(payload, sig, secret) is True


def test_tampered_payload_fails():
    secret = "my-secret"
    sig = _make_signature(b'{"test": "data"}', secret)
    assert verify_whatsapp_signature(b'{"test": "tampered"}', sig, secret) is False


def test_wrong_secret_fails():
    payload = b'{"test": "data"}'
    sig = _make_signature(payload, "real-secret")
    assert verify_whatsapp_signature(payload, sig, "wrong-secret") is False


def test_missing_sha256_prefix_fails():
    payload = b'{"test": "data"}'
    assert verify_whatsapp_signature(payload, "invalidsignature", "secret") is False
