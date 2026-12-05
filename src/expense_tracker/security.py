import secrets
from pathlib import Path

from pwdlib import PasswordHash
from pwdlib.exceptions import UnknownHashError

password_hash = PasswordHash.recommended()


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    try:
        return password_hash.verify(password, hashed)
    except UnknownHashError:  # e.g. the demo user's "not-set"
        return False


def load_secret_key(path: Path = Path(".secret_key")) -> str:
    """Return the key that signs session cookies, creating it on first run."""
    if not path.exists():
        path.write_text(secrets.token_hex(32))
    return path.read_text().strip()
