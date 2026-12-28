import base64
import binascii
import hashlib
import secrets

import pyotp
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password, make_password
from django.db import transaction


def _cipher():
    key = hashlib.sha256((settings.MFA_ENCRYPTION_KEY + "|zimedu-mfa-encryption-v1").encode("utf-8")).digest()
    return AESGCM(key)


def encrypt_totp_secret(secret):
    nonce = secrets.token_bytes(12)
    encrypted = _cipher().encrypt(nonce, secret.encode("utf-8"), b"zimedu-user-totp")
    return base64.urlsafe_b64encode(nonce + encrypted).decode("ascii")


def decrypt_totp_secret(value):
    if not value:
        raise ValueError("No authenticator secret is configured.")
    raw = base64.urlsafe_b64decode(value.encode("ascii"))
    return _cipher().decrypt(raw[:12], raw[12:], b"zimedu-user-totp").decode("utf-8")


def generate_recovery_codes(count=10):
    codes = [secrets.token_hex(5).upper() for _ in range(count)]
    return codes, [make_password(code) for code in codes]


def verify_recovery_code(user, candidate):
    if not isinstance(candidate, str) or not candidate:
        return False
    User = get_user_model()
    with transaction.atomic():
        locked_user = User.objects.select_for_update().get(pk=user.pk)
        hashes = list(locked_user.mfa_recovery_codes or [])
        for index, encoded in enumerate(hashes):
            if check_password(candidate.strip().upper(), encoded):
                hashes.pop(index)
                locked_user.mfa_recovery_codes = hashes
                locked_user.save(update_fields=["mfa_recovery_codes"])
                user.mfa_recovery_codes = hashes
                return True
    return False


def verify_totp(user, code):
    if not isinstance(code, str) or not code.isdigit() or len(code) != 6:
        return False
    try:
        secret = decrypt_totp_secret(user.mfa_secret_encrypted)
    except (ValueError, TypeError, binascii.Error, InvalidTag):
        return False
    return pyotp.TOTP(secret).verify(code, valid_window=1)
