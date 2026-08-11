from __future__ import annotations

import os
from pathlib import Path
import re
from urllib.parse import urlsplit, urlunsplit


def config_candidates(user_home: str) -> list[Path]:
    home = Path(user_home)
    state_home = Path(os.environ.get("XDG_STATE_HOME", home / ".local/state"))
    config_home = Path(os.environ.get("XDG_CONFIG_HOME", home / ".config"))
    data_home = Path(os.environ.get("XDG_DATA_HOME", home / ".local/share"))
    candidates = [
        state_home / "syncthing/config.xml",
        config_home / "syncthing/config.xml",
        data_home / "syncthing/config.xml",
    ]
    return list(dict.fromkeys(candidates))


def normalize_address(address: str, tls: bool) -> str:
    address = address.strip()
    scheme = "https" if tls else "http"
    if address.startswith("/"):
        raise ValueError("Syncthing uses a Unix socket; set a TCP server address manually.")
    if "://" in address:
        parsed = urlsplit(address)
        scheme = parsed.scheme or scheme
        host = parsed.hostname or "127.0.0.1"
        port = parsed.port
    else:
        parsed = urlsplit(f"{scheme}://{address}")
        host = parsed.hostname or "127.0.0.1"
        port = parsed.port
    if host in ("0.0.0.0", "::", ""):
        host = "127.0.0.1"
    host_text = f"[{host}]" if ":" in host and not host.startswith("[") else host
    netloc = f"{host_text}:{port}" if port is not None else host_text
    return urlunsplit((scheme, netloc, "", "", "")).rstrip("/")


def discover(user_home: str) -> tuple[str, str, str]:
    for path in config_candidates(user_home):
        try:
            contents = path.read_text(encoding="utf-8")
            gui = re.search(r"<gui\b([^>]*)>(.*?)</gui>", contents, flags=re.DOTALL)
            if gui is None:
                continue
            address_match = re.search(r"<address>([^<]*)</address>", gui.group(2))
            key_match = re.search(r"<apikey>([^<]*)</apikey>", gui.group(2))
            if address_match is None or key_match is None:
                continue
            address = address_match.group(1).strip()
            api_key = key_match.group(1).strip()
            if not address or not api_key:
                continue
            tls = re.search(r"\btls\s*=\s*['\"]true['\"]", gui.group(1), flags=re.IGNORECASE) is not None
            return normalize_address(address, tls), api_key, str(path)
        except (OSError, ValueError):
            continue
    return "", "", ""
