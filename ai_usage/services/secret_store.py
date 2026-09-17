from __future__ import annotations

import logging
import sys
from typing import Protocol

logger = logging.getLogger(__name__)

class SecretBackend(Protocol):
    def save(self, service: str, account: str, value: str) -> None: ...

    def load(self, service: str, account: str) -> str | None: ...

    def delete(self, service: str, account: str) -> None: ...


class _WindowsCredentialBackend:
    def __init__(self) -> None:
        import keyring

        self._keyring = keyring

    def save(self, service: str, account: str, value: str) -> None:
        self._keyring.set_password(service, account, value)

    def load(self, service: str, account: str) -> str | None:
        return self._keyring.get_password(service, account)

    def delete(self, service: str, account: str) -> None:
        try:
            self._keyring.delete_password(service, account)
        except self._keyring.errors.PasswordDeleteError:
            pass


class _SecretServiceBackend:
    def __init__(self) -> None:
        import secretstorage

        self._secretstorage = secretstorage
        self._connection = None

    def _get_connection(self):
        if self._connection is None:
            self._connection = self._secretstorage.dbus_init()
        return self._connection

    def _get_collection(self):
        return self._secretstorage.get_default_collection(self._get_connection())

    def save(self, service: str, account: str, value: str) -> None:
        collection = self._get_collection()
        if collection.is_locked():
            collection.unlock()
        attrs = {"service": service, "account": account}
        items = list(collection.search_items(attrs))
        if items:
            items[0].set_secret(value.encode("utf-8"))
        else:
            collection.create_item(
                f"{service} - {account}",
                attrs,
                value.encode("utf-8"),
                replace=True,
            )

    def load(self, service: str, account: str) -> str | None:
        collection = self._get_collection()
        if collection.is_locked():
            collection.unlock()
        attrs = {"service": service, "account": account}
        items = list(collection.search_items(attrs))
        if not items:
            return None
        return items[0].get_secret().decode("utf-8")

    def delete(self, service: str, account: str) -> None:
        collection = self._get_collection()
        if collection.is_locked():
            collection.unlock()
        attrs = {"service": service, "account": account}
        for item in collection.search_items(attrs):
            item.delete()


def _default_backend() -> SecretBackend | None:
    try:
        if sys.platform == "win32":
            return _WindowsCredentialBackend()
        return _SecretServiceBackend()
    except ImportError:
        return None


class SecretStore:
    """Stores credentials in Windows Credential Manager or Secret Service."""

    def __init__(
        self,
        service: str = "com.jakubgrzywaczewski.ai-usage",
        backend: SecretBackend | None = None,
    ):
        self._service = service
        self._cache: dict[str, str] = {}
        self._backend = backend if backend is not None else _default_backend()

    def save(self, account: str, value: str) -> None:
        self._cache[account] = value
        if self._backend is None:
            logger.warning("No system credential store is available; secret is memory-only.")
            return
        try:
            self._backend.save(self._service, account, value)
        except Exception as e:
            logger.error("Failed to save secret for %s: %s", account, e)

    def load(self, account: str) -> str | None:
        if account in self._cache:
            return self._cache[account]

        if self._backend is None:
            return None
        try:
            value = self._backend.load(self._service, account)
            if value is not None:
                self._cache[account] = value
                return value
        except Exception as e:
            logger.warning("Failed to load secret for %s: %s", account, e)
        return None

    def delete(self, account: str) -> None:
        self._cache.pop(account, None)
        if self._backend is None:
            return
        try:
            self._backend.delete(self._service, account)
        except Exception as e:
            logger.warning("Failed to delete secret for %s: %s", account, e)
