from __future__ import annotations

import asyncio
import json
import ssl
from typing import Any
from urllib.parse import urlsplit

import aiohttp


class SyncthingError(RuntimeError):
    def __init__(self, message: str, status: int = 0):
        super().__init__(message)
        self.status = status


class SyncthingClient:
    def __init__(self, base_url: str, api_key: str):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        parsed = urlsplit(self.base_url)
        host = (parsed.hostname or "").lower()
        self.ssl_context: ssl.SSLContext | bool | None = None
        if parsed.scheme == "https" and host in ("127.0.0.1", "localhost", "::1"):
            self.ssl_context = False
        self.session: aiohttp.ClientSession | None = None

    def _session(self) -> aiohttp.ClientSession:
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(
                headers={"X-API-Key": self.api_key, "Accept": "application/json"},
            )
        return self.session

    async def close(self) -> None:
        session = self.session
        self.session = None
        if session is not None and not session.closed:
            await session.close()

    async def request(
        self,
        method: str,
        path: str,
        payload: Any = None,
        timeout: float = 15,
    ) -> Any:
        try:
            async with self._session().request(
                method,
                f"{self.base_url}{path}",
                json=payload,
                ssl=self.ssl_context,
                timeout=aiohttp.ClientTimeout(total=timeout),
            ) as response:
                raw = await response.read()
                if response.status < 200 or response.status >= 300:
                    message = (
                        "The API key was rejected"
                        if response.status == 403
                        else f"Syncthing returned HTTP {response.status}"
                    )
                    raise SyncthingError(message, response.status)
                if not raw:
                    return None
                try:
                    return json.loads(raw.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError) as error:
                    raise SyncthingError("Syncthing returned an invalid response") from error
        except SyncthingError:
            raise
        except (asyncio.TimeoutError, aiohttp.ClientError, OSError, ssl.SSLError) as error:
            raise SyncthingError(f"Cannot reach {self.base_url}") from error
