from __future__ import annotations

import string

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

_hasher = PasswordHasher()


def validate_password_policy(password: str) -> None:
    """Parolanın en az 10 karakter ve karmaşıklık kurallarına uyduğunu doğrular."""
    if len(password) < 10:
        raise ValueError("Parola en az 10 karakter uzunluğunda olmalıdır.")
    if len(password) > 128:
        raise ValueError("Parola en fazla 128 karakter olabilir.")
    if not any(ch.isupper() for ch in password):
        raise ValueError("Parola en az bir büyük harf içermelidir.")
    if not any(ch.islower() for ch in password):
        raise ValueError("Parola en az bir küçük harf içermelidir.")
    if not any(ch.isdigit() for ch in password):
        raise ValueError("Parola en az bir rakam içermelidir.")
    if not any(ch in string.punctuation or not ch.isalnum() for ch in password):
        raise ValueError("Parola en az bir özel karakter içermelidir.")


def hash_password(password: str) -> str:
    validate_password_policy(password)
    return _hasher.hash(password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    try:
        return _hasher.verify(password_hash, plain_password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def needs_rehash(password_hash: str) -> bool:
    return _hasher.check_needs_rehash(password_hash)
