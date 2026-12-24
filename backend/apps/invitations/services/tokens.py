import hashlib
import secrets


def generate_invitation_token():
    """Generate a cryptographically secure invitation token."""
    return secrets.token_urlsafe(32)


def hash_invitation_token(token):
    """Return the SHA-256 hash of the invitation token."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
