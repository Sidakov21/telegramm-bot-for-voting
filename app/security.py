import hashlib
import hmac


def hash_voter_id(telegram_id: int, secret: str) -> str:
    digest = hmac.new(
        secret.encode("utf-8"),
        str(telegram_id).encode("utf-8"),
        hashlib.sha256,
    )
    return digest.hexdigest()
