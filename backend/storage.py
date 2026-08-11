from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any


DEFAULT_SETTINGS: dict[str, Any] = {
    "serverUrl": "",
    "apiKey": "",
    "offlineGraceHours": 24,
    "notifySyncComplete": True,
    "notifyErrors": True,
    "notifyInvitations": True,
    "notifyOfflineDevices": False,
    "lastSuccessfulSync": "",
}


class SettingsStore:
    def __init__(self, directory: str):
        self.directory = Path(directory)
        self.path = self.directory / "settings.json"

    def load(self) -> dict[str, Any]:
        settings = dict(DEFAULT_SETTINGS)
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                settings.update(raw)
        except (FileNotFoundError, json.JSONDecodeError, OSError):
            pass
        settings["serverUrl"] = str(settings.get("serverUrl", "")).strip().rstrip("/")
        settings["apiKey"] = str(settings.get("apiKey", "")).strip()
        try:
            settings["offlineGraceHours"] = max(0, min(720, int(settings.get("offlineGraceHours", 24))))
        except (TypeError, ValueError):
            settings["offlineGraceHours"] = 24
        for key in ("notifySyncComplete", "notifyErrors", "notifyInvitations", "notifyOfflineDevices"):
            settings[key] = bool(settings.get(key, DEFAULT_SETTINGS[key]))
        return settings

    def save(self, settings: dict[str, Any]) -> None:
        self.directory.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_suffix(".tmp")
        temp.write_text(json.dumps(settings, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        os.chmod(temp, 0o600)
        temp.replace(self.path)

