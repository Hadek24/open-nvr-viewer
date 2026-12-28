"""Secure storage for the optional persistent local login."""

import json
import uuid
import keyring

SESSION_KEYRING_SERVICE = "open-nvr-viewer-session"
SESSION_KEYRING_ACCOUNT = "persistent-login"

class SessionStoreError(Exception):
    """Raised when the operating-system credential store is unavailable."""

def save_persistent_session(user_id, credential_fingerprint):
    """Store an identity reference and credential-version marker in the OS keyring."""
    try:
        uuid.UUID(user_id)
    except (ValueError, TypeError, AttributeError) as error:
        raise ValueError("Invalid user identity for persistent login") from error

    if (
        not isinstance(credential_fingerprint, str)
        or len(credential_fingerprint) != 64
    ):
        raise ValueError("Invalid account verification marker")

    payload = json.dumps(
        {
            "user_id": user_id,
            "credential_fingerprint": credential_fingerprint,
        },
        separators=(",", ":"),
    )

    try:
        keyring.set_password(
            SESSION_KEYRING_SERVICE,
            SESSION_KEYRING_ACCOUNT,
            payload,
        )
    except Exception as error:
        raise SessionStoreError(
            "The operating-system credential store could not save the session."
        ) from error

def load_persistent_session():
    """Return the stored session reference, or None when no session exists."""
    try:
        payload = keyring.get_password(
            SESSION_KEYRING_SERVICE,
            SESSION_KEYRING_ACCOUNT,
        )
    except Exception as error:
        raise SessionStoreError(
            "The operating-system credential store could not be accessed."
        ) from error

    if payload is None:
        return None

    try:
        record = json.loads(payload)
        user_id = record["user_id"]
        credential_fingerprint = record["credential_fingerprint"]
        uuid.UUID(user_id)
        if (
            not isinstance(credential_fingerprint, str)
            or len(credential_fingerprint) != 64
        ):
            raise ValueError
    except (TypeError, ValueError, KeyError, json.JSONDecodeError) as error:
        # A malformed record must never be treated as an authenticated session.
        try:
            clear_persistent_session()
        except SessionStoreError:
            raise
        return None

    return {
        "user_id": user_id,
        "credential_fingerprint": credential_fingerprint,
    }

def clear_persistent_session():
    """Remove and verify removal of the persistent-login record."""

    try:
        existing = keyring.get_password(
            SESSION_KEYRING_SERVICE,
            SESSION_KEYRING_ACCOUNT,
        )

        if existing is not None:
            keyring.delete_password(
                SESSION_KEYRING_SERVICE,
                SESSION_KEYRING_ACCOUNT,
            )

        # Verify that the record no longer exists.
        remaining = keyring.get_password(
            SESSION_KEYRING_SERVICE,
            SESSION_KEYRING_ACCOUNT,
        )

        if remaining is not None:
            raise SessionStoreError(
                "The persistent session record still exists."
            )

    except SessionStoreError:
        raise

    except Exception as error:
        raise SessionStoreError(
            "The persistent session could not be removed "
            "from the operating-system credential store."
        ) from error
