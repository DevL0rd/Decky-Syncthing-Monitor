from __future__ import annotations

import asyncio
import json
import ssl
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


class SyncthingError(RuntimeError):
    def __init__(self, message: str, status: int = 0):
        super().__init__(message)
        self.status = status


class SyncthingClient:
    def __init__(self, base_url: str, api_key: str):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        host = (urlsplit(self.base_url).hostname or "").lower()
        self.ssl_context = None
        if self.base_url.startswith("https://") and host in ("127.0.0.1", "localhost", "::1"):
            self.ssl_context = ssl._create_unverified_context()

    async def request(
        self,
        method: str,
        path: str,
        payload: Any = None,
        timeout: float = 15,
    ) -> Any:
        return await asyncio.to_thread(self._request_sync, method, path, payload, timeout)

    def _request_sync(self, method: str, path: str, payload: Any, timeout: float) -> Any:
        body = None if payload is None else json.dumps(payload).encode("utf-8")
        headers = {"X-API-Key": self.api_key, "Accept": "application/json"}
        if body is not None:
            headers["Content-Type"] = "application/json"
        request = Request(self.base_url + path, data=body, headers=headers, method=method)
        try:
            with urlopen(request, timeout=timeout, context=self.ssl_context) as response:
                raw = response.read()
                if not raw:
                    return None
                return json.loads(raw.decode("utf-8"))
        except HTTPError as error:
            message = "The API key was rejected" if error.code == 403 else f"Syncthing returned HTTP {error.code}"
            raise SyncthingError(message, error.code) from error
        except (URLError, TimeoutError, OSError) as error:
            raise SyncthingError(f"Cannot reach {self.base_url}") from error
        except json.JSONDecodeError as error:
            raise SyncthingError("Syncthing returned an invalid response") from error

