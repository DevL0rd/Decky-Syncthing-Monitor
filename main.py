from __future__ import annotations

from pathlib import Path
import sys
from typing import Any

PLUGIN_DIR = Path(__file__).resolve().parent
if str(PLUGIN_DIR) not in sys.path:
    sys.path.insert(0, str(PLUGIN_DIR))

try:
    import decky
except ImportError:  # Decky Loader's legacy module name
    import decky_plugin as decky

from backend.monitor import SyncthingMonitor


class Plugin:
    monitor: SyncthingMonitor | None = None

    async def _main(self) -> None:
        decky.logger.info("Starting Syncthing Monitor")
        self.monitor = SyncthingMonitor(
            decky.DECKY_USER_HOME,
            decky.DECKY_PLUGIN_SETTINGS_DIR,
            decky.emit,
            decky.logger,
        )
        await self.monitor.start()

    async def _unload(self) -> None:
        decky.logger.info("Stopping Syncthing Monitor")
        if self.monitor is not None:
            # Decky owns final subprocess teardown after this hook. Do not await
            # long-poll cleanup here or Loader's unload watchdog can be delayed.
            self.monitor.cancel()
        decky.logger.info("Stopped Syncthing Monitor")

    async def _uninstall(self) -> None:
        decky.logger.info("Uninstalling Syncthing Monitor")

    def _require_monitor(self) -> SyncthingMonitor:
        if self.monitor is None:
            raise RuntimeError("Syncthing Monitor is not ready")
        return self.monitor

    async def get_snapshot(self) -> dict[str, Any]:
        return self._require_monitor().snapshot()

    async def get_settings(self) -> dict[str, Any]:
        return self._require_monitor().public_settings()

    async def save_settings(self, settings: dict[str, Any]) -> dict[str, Any]:
        return await self._require_monitor().update_settings(settings)

    async def refresh_now(self) -> dict[str, Any]:
        return await self._require_monitor().refresh_now()

    async def load_folder_need(self, folder_id: str) -> dict[str, Any]:
        monitor = self._require_monitor()
        await monitor.refresh_need(folder_id)
        return monitor.snapshot()

    async def rescan_folder(self, folder_id: str) -> dict[str, Any]:
        return await self._require_monitor().rescan(folder_id)

    async def rescan_all(self) -> dict[str, Any]:
        return await self._require_monitor().rescan()

    async def set_folder_paused(self, folder_id: str, paused: bool) -> dict[str, Any]:
        return await self._require_monitor().set_folder_paused(folder_id, paused)

    async def set_device_paused(self, device_id: str, paused: bool) -> dict[str, Any]:
        return await self._require_monitor().set_device_paused(device_id, paused)

    async def set_all_paused(self, paused: bool) -> dict[str, Any]:
        return await self._require_monitor().set_all_paused(paused)

    async def open_folder(self, path: str) -> dict[str, Any]:
        return await self._require_monitor().open_folder(path)
