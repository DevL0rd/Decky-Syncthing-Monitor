from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import os
from pathlib import Path
import subprocess
import time
from typing import Any, Awaitable, Callable
from urllib.parse import quote

from .client import SyncthingClient, SyncthingError
from .discovery import discover
from .state import build_snapshot, folder_state, is_overdue
from .storage import SettingsStore


Emit = Callable[..., Awaitable[None]]


class SyncthingMonitor:
    def __init__(self, user_home: str, settings_dir: str, emit: Emit, logger: Any):
        self.user_home = user_home
        self.store = SettingsStore(settings_dir)
        self.settings = self.store.load()
        self.emit = emit
        self.logger = logger
        self.worker: asyncio.Task[None] | None = None
        self.connected_tasks: set[asyncio.Task[None]] = set()
        self.client: SyncthingClient | None = None
        self.revision = 0
        self.base_url = ""
        self.api_key = ""
        self.config_path = ""
        self.setup_error = ""
        self.last_error = ""
        self.reachable = False
        self.folders: list[dict[str, Any]] = []
        self.devices: list[dict[str, Any]] = []
        self.folder_status: dict[str, dict[str, Any]] = {}
        self.folder_errors: dict[str, list[dict[str, Any]]] = {}
        self.folder_stats: dict[str, dict[str, Any]] = {}
        self.folder_need: dict[str, list[dict[str, Any]]] = {}
        self.folder_need_loading: set[str] = set()
        self.device_completion: dict[str, dict[str, Any]] = {}
        self.device_connections: dict[str, dict[str, Any]] = {}
        self.device_stats: dict[str, dict[str, Any]] = {}
        self.system_errors: list[dict[str, Any]] = []
        self.pending_devices: dict[str, dict[str, Any]] = {}
        self.pending_folders: dict[str, dict[str, Any]] = {}
        self.remote_download_activity: set[tuple[str, str]] = set()
        self.my_id = ""
        self.version = ""
        self.uptime = 0
        self.in_rate = 0.0
        self.out_rate = 0.0
        self.sampled_in = -1.0
        self.sampled_out = -1.0
        self.sampled_at = 0.0
        self.sync_tracking_ready = False
        self.sync_was_active = False
        self.offline_baseline_ready = False
        self.offline_states: dict[str, bool] = {}
        self.recent_failures: dict[str, float] = {}
        self.completion_pulse_pending = False
        self.completion_pulse_until = 0.0
        self.event_queue: asyncio.Queue[tuple[bool, list[dict[str, Any]]]] | None = None

    async def start(self) -> None:
        if self.worker is None or self.worker.done():
            self.worker = asyncio.create_task(self._run(), name="syncthing-monitor")

    def cancel(self) -> asyncio.Task[None] | None:
        worker = self.worker
        self.worker = None
        for task in self.connected_tasks:
            task.cancel()
        if worker is not None:
            worker.cancel()
        return worker

    async def stop(self) -> None:
        worker = self.cancel()
        client = self.client
        self.client = None
        close_task = asyncio.create_task(client.close()) if client is not None else None
        # Give cancellation callbacks two loop turns. Avoid waiting on network
        # transports here because Decky closes the plugin loop after _unload.
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        if worker is not None and worker.done():
            try:
                worker.result()
            except asyncio.CancelledError:
                pass
        elif worker is not None:
            self.logger.warning("Syncthing monitor cancellation is still settling")
        if close_task is not None and close_task.done():
            close_task.result()

    async def restart(self) -> None:
        old_client = self.client
        self.cancel()
        if old_client is not None:
            asyncio.create_task(old_client.close(), name="syncthing-client-close")
        self.client = None
        self.reachable = False
        self.sync_tracking_ready = False
        self.sync_was_active = False
        self.offline_baseline_ready = False
        self.offline_states = {}
        self.remote_download_activity = set()
        self.completion_pulse_pending = False
        self.completion_pulse_until = 0.0
        await self.start()

    def snapshot(self) -> dict[str, Any]:
        return build_snapshot(self)

    def public_settings(self) -> dict[str, Any]:
        return dict(self.settings)

    async def update_settings(self, incoming: dict[str, Any]) -> dict[str, Any]:
        next_settings = dict(self.settings)
        next_settings["serverUrl"] = str(incoming.get("serverUrl", "")).strip().rstrip("/")
        next_settings["apiKey"] = str(incoming.get("apiKey", "")).strip()
        try:
            next_settings["offlineGraceHours"] = max(0, min(720, int(incoming.get("offlineGraceHours", 24))))
        except (TypeError, ValueError):
            next_settings["offlineGraceHours"] = 24
        for key in ("notifySyncComplete", "notifyErrors", "notifyInvitations", "notifyOfflineDevices"):
            next_settings[key] = bool(incoming.get(key, next_settings[key]))
        self.settings = next_settings
        self.store.save(self.settings)
        await self.restart()
        return self.public_settings()

    async def _run(self) -> None:
        while True:
            try:
                if not self._resolve_connection():
                    self.reachable = False
                    await self._publish()
                    await asyncio.sleep(2)
                    continue
                if self.client is not None:
                    await self.client.close()
                self.client = SyncthingClient(self.base_url, self.api_key)
                await self.refresh_all()
                self.setup_error = ""
                self.reachable = True
                self.last_error = ""
                self._evaluate_sync_state(False)
                await self._check_offline_devices(False)
                await self._publish()
                await self._run_connected()
            except asyncio.CancelledError:
                raise
            except SyncthingError as error:
                self.reachable = False
                self.last_error = str(error)
                self.remote_download_activity = set()
                await self._publish()
                await asyncio.sleep(1)
            except Exception as error:
                self.logger.exception("Syncthing monitor loop failed")
                self.reachable = False
                self.last_error = f"Syncthing monitor failed: {error}"
                await self._publish()
                await asyncio.sleep(1)

    def _resolve_connection(self) -> bool:
        discovered_url, discovered_key, config_path = discover(self.user_home)
        self.base_url = str(self.settings.get("serverUrl") or discovered_url).strip().rstrip("/")
        self.api_key = str(self.settings.get("apiKey") or discovered_key).strip()
        self.config_path = config_path
        if not self.base_url and not self.api_key:
            self.setup_error = "No Syncthing configuration was found. Set the address and API key in settings."
            return False
        if not self.base_url or not self.api_key:
            self.setup_error = "The Syncthing address or API key is missing. Set both in settings."
            return False
        self.setup_error = ""
        return True

    async def _run_connected(self) -> None:
        event_queue: asyncio.Queue[tuple[bool, list[dict[str, Any]]]] = asyncio.Queue()
        self.event_queue = event_queue
        tasks = [
            asyncio.create_task(self._event_loop(False, event_queue), name="syncthing-events"),
            asyncio.create_task(self._event_loop(True, event_queue), name="syncthing-disk-events"),
            asyncio.create_task(self._event_processor(event_queue), name="syncthing-event-refresh"),
            asyncio.create_task(self._periodic_loop(), name="syncthing-periodic"),
        ]
        connected_tasks = set(tasks)
        self.connected_tasks = connected_tasks
        try:
            done, _pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_EXCEPTION)
            for task in done:
                if task.cancelled():
                    raise asyncio.CancelledError
                exception = task.exception()
                if exception:
                    raise exception
        finally:
            for task in tasks:
                if not task.done():
                    task.cancel()
            if self.connected_tasks is connected_tasks:
                self.connected_tasks = set()
            if self.event_queue is event_queue:
                self.event_queue = None

    async def _event_processor(
        self,
        event_queue: asyncio.Queue[tuple[bool, list[dict[str, Any]]]],
    ) -> None:
        while True:
            gap, events = await event_queue.get()
            await asyncio.sleep(0.1)
            combined = list(events)
            while True:
                try:
                    next_gap, next_events = event_queue.get_nowait()
                except asyncio.QueueEmpty:
                    break
                gap = gap or next_gap
                combined.extend(next_events)
            if gap:
                self.remote_download_activity = set()
                await self.refresh_all()
            elif combined:
                await self._handle_events(combined)
            await self._publish()

    async def _api(self, method: str, path: str, payload: Any = None, timeout: float = 15) -> Any:
        if self.client is None:
            raise SyncthingError("Syncthing is not connected")
        data = await self.client.request(method, path, payload, timeout)
        self.reachable = True
        self.last_error = ""
        return data

    async def refresh_all(self) -> None:
        await self.refresh_system()
        await asyncio.gather(
            self.refresh_config(),
            self.refresh_connections(),
            self.refresh_device_stats(),
            self.refresh_attention(),
        )
        self._evaluate_sync_state(True)
        await self._check_offline_devices(True)

    async def refresh_system(self) -> None:
        status, version = await asyncio.gather(
            self._api("GET", "/rest/system/status"),
            self._api("GET", "/rest/system/version"),
        )
        if isinstance(status, dict):
            self.my_id = str(status.get("myID", ""))
            self.uptime = int(status.get("uptime", 0) or 0)
        if isinstance(version, dict):
            self.version = str(version.get("version", ""))

    async def refresh_config(self) -> None:
        folders, devices, stats = await asyncio.gather(
            self._api("GET", "/rest/config/folders"),
            self._api("GET", "/rest/config/devices"),
            self._api("GET", "/rest/stats/folder"),
        )
        self.folders = folders if isinstance(folders, list) else []
        self.devices = devices if isinstance(devices, list) else []
        self.folder_stats = stats if isinstance(stats, dict) else {}
        folder_ids = {str(folder.get("id", "")) for folder in self.folders}
        self.folder_status = {key: value for key, value in self.folder_status.items() if key in folder_ids}
        self.folder_errors = {key: value for key, value in self.folder_errors.items() if key in folder_ids}
        await asyncio.gather(*(self.refresh_folder(folder_id) for folder_id in folder_ids))
        await self.refresh_completion()

    async def refresh_folder(self, folder_id: str) -> None:
        encoded = quote(folder_id, safe="")
        status = await self._api("GET", f"/rest/db/status?folder={encoded}")
        if isinstance(status, dict):
            self.folder_status[folder_id] = status
            if int(status.get("errors", 0) or 0) > 0:
                response = await self._api("GET", f"/rest/folder/errors?folder={encoded}")
                self.folder_errors[folder_id] = response.get("errors", []) if isinstance(response, dict) else []
            else:
                self.folder_errors[folder_id] = []
            source = next((folder for folder in self.folders if folder.get("id") == folder_id), {})
            if folder_state(source, status) != "busy":
                self.folder_need[folder_id] = []

    async def refresh_connections(self) -> None:
        data = await self._api("GET", "/rest/system/connections")
        if not isinstance(data, dict):
            return
        self.device_connections = data.get("connections", {}) or {}
        total = data.get("total", {}) or {}
        now = time.monotonic()
        incoming = float(total.get("inBytesTotal", 0) or 0)
        outgoing = float(total.get("outBytesTotal", 0) or 0)
        if self.sampled_at > 0 and now > self.sampled_at:
            span = now - self.sampled_at
            self.in_rate = max(0, (incoming - self.sampled_in) / span)
            self.out_rate = max(0, (outgoing - self.sampled_out) / span)
        self.sampled_in = incoming
        self.sampled_out = outgoing
        self.sampled_at = now

    async def refresh_device_stats(self) -> None:
        data = await self._api("GET", "/rest/stats/device")
        self.device_stats = data if isinstance(data, dict) else {}

    async def refresh_attention(self) -> None:
        errors, devices, folders = await asyncio.gather(
            self._api("GET", "/rest/system/error"),
            self._api("GET", "/rest/cluster/pending/devices"),
            self._api("GET", "/rest/cluster/pending/folders"),
        )
        self.system_errors = (errors.get("errors") or []) if isinstance(errors, dict) else []
        self.pending_devices = devices if isinstance(devices, dict) else {}
        self.pending_folders = folders if isinstance(folders, dict) else {}

    async def refresh_completion(self) -> None:
        ids = [str(device.get("deviceID", "")) for device in self.devices if device.get("deviceID") != self.my_id]

        async def one(device_id: str) -> None:
            try:
                data = await self._api("GET", f"/rest/db/completion?device={quote(device_id, safe='')}")
                if isinstance(data, dict):
                    self.device_completion[device_id] = data
            except SyncthingError:
                self.device_completion[device_id] = {}

        await asyncio.gather(*(one(device_id) for device_id in ids))

    async def refresh_need(self, folder_id: str) -> None:
        self.folder_need_loading.add(folder_id)
        await self._publish()
        try:
            data = await self._api("GET", f"/rest/db/need?folder={quote(folder_id, safe='')}&page=1&perpage=3")
            result: list[dict[str, Any]] = []
            for key, stage in (("progress", "Now"), ("queued", "Next"), ("rest", "Later")):
                entries = data.get(key, []) if isinstance(data, dict) else []
                for entry in entries:
                    if len(result) >= 3:
                        break
                    result.append({"name": entry.get("name", ""), "size": entry.get("size", 0), "stage": stage})
            self.folder_need[folder_id] = result
        finally:
            self.folder_need_loading.discard(folder_id)
            await self._publish()

    async def _event_loop(
        self,
        disk: bool,
        event_queue: asyncio.Queue[tuple[bool, list[dict[str, Any]]]],
    ) -> None:
        endpoint = "/rest/events/disk" if disk else "/rest/events"
        limit = 1 if disk else 256
        events = await self._api("GET", f"{endpoint}?since=0&limit={limit}&timeout=0", timeout=15)
        cursor = 0
        if isinstance(events, list) and events:
            cursor = int(events[-1].get("id", 0) or 0)
            if not disk:
                self._restore_remote_activity(events)
                await self._publish()
        while True:
            events = await self._api("GET", f"{endpoint}?since={cursor}&timeout=55", timeout=65)
            if not isinstance(events, list):
                raise SyncthingError("Syncthing returned an invalid event response")
            if events:
                gap = any(cursor > 0 and int(event.get("id", 0) or 0) > cursor + index + 1 for index, event in enumerate(events))
                cursor = max(cursor, *(int(event.get("id", 0) or 0) for event in events))
                if gap:
                    await event_queue.put((True, []))
                else:
                    await event_queue.put((False, events))

    def _restore_remote_activity(self, events: list[dict[str, Any]]) -> None:
        self.remote_download_activity = set()
        for event in events:
            data = event.get("data") or {}
            event_type = event.get("type")
            if event_type == "RemoteDownloadProgress":
                self._apply_remote_progress(data, False)
            elif event_type in ("DeviceDisconnected", "DevicePaused"):
                self._clear_remote_activity(str(data.get("id") or data.get("device") or ""), "")
            elif event_type == "FolderPaused":
                self._clear_remote_activity("", str(data.get("folder") or ""))
            elif event_type == "Starting":
                self.remote_download_activity = set()

    async def _handle_events(self, events: list[dict[str, Any]]) -> None:
        folders: set[str] = set()
        need_folders: set[str] = set()
        refresh_config = False
        refresh_connections = False
        refresh_completion = False
        refresh_stats = False
        refresh_attention = False
        refresh_device_stats = False
        full_refresh = False
        for event in events:
            event_type = str(event.get("type", ""))
            data = event.get("data") or {}
            folder_id = str(data.get("folder") or "")
            if event_type == "FolderSummary" and folder_id and isinstance(data.get("summary"), dict):
                self.folder_status[folder_id] = data["summary"]
            elif event_type == "FolderErrors" and folder_id:
                errors = data.get("errors") or []
                self.folder_errors[folder_id] = errors
                if errors and self.settings.get("notifyErrors"):
                    await self._notify(
                        "Syncthing folder error",
                        f"{len(errors)} failed item{'s' if len(errors) != 1 else ''} in {self._folder_name(folder_id)}",
                        True,
                    )
            elif event_type == "StateChanged":
                if folder_id and folder_id in self.folder_status and data.get("to"):
                    self.folder_status[folder_id] = {**self.folder_status[folder_id], "state": data["to"]}
                    folders.add(folder_id)
                if data.get("from") and data.get("from") != "idle" and data.get("to") == "idle":
                    self._mark_work_completed()
            elif event_type == "DownloadProgress":
                folders.update(str(value) for value in data.keys())
                refresh_stats = True
            elif event_type in (
                "FolderScanProgress", "LocalIndexUpdated", "RemoteIndexUpdated", "LocalChangeDetected",
                "RemoteChangeDetected", "FolderWatchStateChanged",
            ):
                if folder_id:
                    folders.add(folder_id)
                refresh_stats = True
            elif event_type == "ItemStarted":
                self.sync_was_active = True
                if folder_id:
                    need_folders.add(folder_id)
            elif event_type == "ItemFinished":
                if folder_id:
                    folders.add(folder_id)
                    need_folders.add(folder_id)
                refresh_stats = True
            elif event_type in ("FolderCompletion", "ClusterConfigReceived"):
                refresh_completion = True
            elif event_type == "DeviceConnected":
                self._set_connection(str(data.get("id") or data.get("device") or ""), True)
                refresh_connections = refresh_completion = refresh_device_stats = True
            elif event_type == "DeviceDisconnected":
                device_id = str(data.get("id") or data.get("device") or "")
                self._set_connection(device_id, False)
                self._clear_remote_activity(device_id, "")
                refresh_connections = refresh_completion = refresh_device_stats = True
            elif event_type in ("DevicePaused", "DeviceResumed"):
                device_id = str(data.get("id") or data.get("device") or "")
                self._set_device_paused(device_id, event_type == "DevicePaused")
                if event_type == "DevicePaused":
                    self._clear_remote_activity(device_id, "")
                refresh_config = refresh_connections = refresh_completion = refresh_device_stats = True
            elif event_type in ("FolderPaused", "FolderResumed"):
                self._set_folder_paused(folder_id, event_type == "FolderPaused")
                if event_type == "FolderPaused":
                    self._clear_remote_activity("", folder_id)
                refresh_config = True
            elif event_type == "RemoteDownloadProgress":
                self._apply_remote_progress(data, True)
                refresh_completion = True
            elif event_type in ("ConfigSaved", "Starting", "StartupComplete"):
                full_refresh = True
            elif event_type in ("DeviceRejected", "FolderRejected"):
                refresh_attention = True
            elif event_type == "PendingDevicesChanged":
                refresh_attention = True
                added = data.get("added") or []
                if added and self.settings.get("notifyInvitations"):
                    first = added[0] or {}
                    body = str(first.get("name") or first.get("deviceID") or "An unknown device wants to connect.")
                    if len(added) > 1:
                        body = f"{len(added)} new device invitations"
                    await self._notify("New Syncthing device", body, True)
            elif event_type == "PendingFoldersChanged":
                refresh_attention = True
                added = data.get("added") or []
                if added and self.settings.get("notifyInvitations"):
                    first = added[0] or {}
                    body = str(first.get("folderLabel") or first.get("folderID") or "A device offered a folder.")
                    if len(added) > 1:
                        body = f"{len(added)} new folder invitations"
                    await self._notify("New Syncthing folder", body, False)
            elif event_type == "Failure":
                refresh_attention = True
                message = self._failure_message(data)
                if self.settings.get("notifyErrors") and self._should_notify_failure(message):
                    await self._notify("Syncthing error", message, True)
            elif event_type in (
                "DeviceDiscovered", "ListenAddressesChanged", "LoginAttempt", "UpgradeRestartScheduled",
            ):
                pass
            else:
                full_refresh = True

        if full_refresh:
            await self.refresh_all()
            return
        if refresh_config:
            await self.refresh_config()
        else:
            await asyncio.gather(*(self.refresh_folder(folder_id) for folder_id in folders if folder_id))
        jobs: list[Awaitable[Any]] = []
        if refresh_connections:
            jobs.append(self.refresh_connections())
        if refresh_completion:
            jobs.append(self.refresh_completion())
        if refresh_device_stats:
            jobs.append(self.refresh_device_stats())
        if refresh_attention:
            jobs.append(self.refresh_attention())
        if refresh_stats:
            async def folder_stats() -> None:
                data = await self._api("GET", "/rest/stats/folder")
                self.folder_stats = data if isinstance(data, dict) else {}
            jobs.append(folder_stats())
        if jobs:
            await asyncio.gather(*jobs)
        for folder_id in need_folders:
            if folder_id in self.folder_need:
                await self.refresh_need(folder_id)
        self._evaluate_sync_state(True)
        await self._check_offline_devices(True)

    async def _periodic_loop(self) -> None:
        ticks = 0
        while True:
            await asyncio.sleep(2)
            await self.refresh_connections()
            ticks += 1
            if ticks % 30 == 0:
                await asyncio.gather(
                    self.refresh_system(),
                    self.refresh_device_stats(),
                    self.refresh_attention(),
                )
                data = await self._api("GET", "/rest/stats/folder")
                self.folder_stats = data if isinstance(data, dict) else {}
            await self._check_offline_devices(True)
            await self._publish()

    def _folder_name(self, folder_id: str) -> str:
        folder = next((item for item in self.folders if item.get("id") == folder_id), {})
        return str(folder.get("label") or folder_id)

    def _device_name(self, device_id: str) -> str:
        device = next((item for item in self.devices if item.get("deviceID") == device_id), {})
        return str(device.get("name") or device_id[:7])

    def _set_connection(self, device_id: str, connected: bool) -> None:
        if device_id:
            self.device_connections[device_id] = {**self.device_connections.get(device_id, {}), "connected": connected}

    def _set_device_paused(self, device_id: str, paused: bool) -> None:
        self.devices = [{**item, "paused": paused} if item.get("deviceID") == device_id else item for item in self.devices]

    def _set_folder_paused(self, folder_id: str, paused: bool) -> None:
        self.folders = [{**item, "paused": paused} if item.get("id") == folder_id else item for item in self.folders]

    def _apply_remote_progress(self, data: dict[str, Any], notify_completion: bool) -> None:
        device = str(data.get("device") or "")
        folder = str(data.get("folder") or "")
        if not device or not folder:
            return
        had_activity = bool(self.remote_download_activity)
        self.remote_download_activity.discard((device, folder))
        if data.get("state"):
            self.remote_download_activity.add((device, folder))
        if notify_completion and had_activity and not self.remote_download_activity:
            self._mark_work_completed()

    def _clear_remote_activity(self, device: str, folder: str) -> None:
        self.remote_download_activity = {
            item for item in self.remote_download_activity
            if not (device and item[0] == device) and not (folder and item[1] == folder)
        }

    def _evaluate_sync_state(self, notify: bool) -> None:
        if not self.folders or any(str(folder.get("id", "")) not in self.folder_status for folder in self.folders):
            return
        active = any(
            float(status.get("needTotalItems", 0) or 0) > 0 or str(status.get("state", "")).startswith("sync")
            for status in self.folder_status.values()
        )
        if not self.sync_tracking_ready:
            self.sync_tracking_ready = True
            self.sync_was_active = active
            return
        if active:
            self.sync_was_active = True
            return
        if not self.sync_was_active:
            return
        self.sync_was_active = False
        self._mark_work_completed()
        self.settings["lastSuccessfulSync"] = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        self.store.save(self.settings)
        if notify and self.settings.get("notifySyncComplete"):
            asyncio.create_task(self._notify("Syncthing is up to date", "All folders finished syncing.", False))

    async def _check_offline_devices(self, notify: bool) -> None:
        grace = int(self.settings.get("offlineGraceHours", 24))
        states: dict[str, bool] = {}
        for device in self.devices:
            device_id = str(device.get("deviceID", ""))
            if device_id == self.my_id:
                continue
            states[device_id] = is_overdue(
                device,
                self.device_connections.get(device_id, {}),
                self.device_stats.get(device_id, {}),
                grace,
            )
        if not self.offline_baseline_ready:
            self.offline_states = states
            self.offline_baseline_ready = True
            return
        if notify and self.settings.get("notifyOfflineDevices"):
            for device_id, overdue in states.items():
                if overdue and not self.offline_states.get(device_id, False):
                    await self._notify(
                        "Syncthing device overdue",
                        f"{self._device_name(device_id)} has been offline longer than {grace} hours.",
                        True,
                    )
        self.offline_states = states

    @staticmethod
    def _failure_message(data: Any) -> str:
        if isinstance(data, str) and data.strip():
            return data.strip()
        if isinstance(data, dict):
            message = str(data.get("error") or data.get("message") or "").strip()
            if message:
                return message
        return "Syncthing reported a failure."

    def _should_notify_failure(self, message: str) -> bool:
        now = time.monotonic()
        self.recent_failures = {key: value for key, value in self.recent_failures.items() if now - value < 300}
        if message in self.recent_failures:
            return False
        self.recent_failures[message] = now
        return True

    async def _notify(self, title: str, body: str, urgent: bool) -> None:
        await self.emit("syncthing_notification", {"title": title, "body": body, "urgent": urgent})

    def _work_active(self) -> bool:
        if self.remote_download_activity:
            return True
        for folder in self.folders:
            folder_id = str(folder.get("id", ""))
            if folder_state(folder, self.folder_status.get(folder_id, {})) == "busy":
                return True
        return False

    def _mark_work_completed(self) -> None:
        overall = build_snapshot(self)["overallState"]
        if overall in ("error", "offline", "setup", "paused"):
            return
        self.completion_pulse_pending = True
        self._update_completion_pulse()

    def _update_completion_pulse(self) -> None:
        overall = build_snapshot(self)["overallState"]
        if overall in ("error", "offline", "setup", "paused"):
            self.completion_pulse_pending = False
            self.completion_pulse_until = 0.0
            return
        if self._work_active():
            if self.completion_pulse_until > time.time():
                self.completion_pulse_until = 0.0
            return
        if self.completion_pulse_pending and overall == "ok":
            self.completion_pulse_pending = False
            self.completion_pulse_until = time.time() + 10

    async def _publish(self) -> None:
        self._update_completion_pulse()
        self.revision += 1
        await self.emit("syncthing_state", self.snapshot())

    async def refresh_now(self) -> dict[str, Any]:
        await self.refresh_all()
        await self._publish()
        return self.snapshot()

    async def rescan(self, folder_id: str = "") -> dict[str, Any]:
        path = "/rest/db/scan" + (f"?folder={quote(folder_id, safe='')}" if folder_id else "")
        await self._api("POST", path, {})
        if folder_id:
            await self.refresh_folder(folder_id)
        else:
            await asyncio.gather(*(self.refresh_folder(str(folder.get("id", ""))) for folder in self.folders))
        await self._publish()
        return self.snapshot()

    async def set_folder_paused(self, folder_id: str, paused: bool) -> dict[str, Any]:
        await self._api("PATCH", f"/rest/config/folders/{quote(folder_id, safe='')}", {"paused": paused})
        await self.refresh_config()
        await self._publish()
        return self.snapshot()

    async def set_device_paused(self, device_id: str, paused: bool) -> dict[str, Any]:
        await self._api("PATCH", f"/rest/config/devices/{quote(device_id, safe='')}", {"paused": paused})
        await asyncio.gather(self.refresh_config(), self.refresh_connections())
        await self._publish()
        return self.snapshot()

    async def set_all_paused(self, paused: bool) -> dict[str, Any]:
        await self._api("POST", "/rest/system/pause" if paused else "/rest/system/resume")
        await asyncio.gather(self.refresh_config(), self.refresh_connections(), self.refresh_device_stats())
        await self._publish()
        return self.snapshot()

    async def open_folder(self, folder_path: str) -> dict[str, Any]:
        expanded = os.path.expandvars(os.path.expanduser(folder_path))
        if folder_path.startswith("~"):
            expanded = self.user_home + folder_path[1:]
        if not Path(expanded).exists():
            return {"ok": False, "error": f"Folder does not exist: {expanded}"}
        try:
            subprocess.Popen(
                ["xdg-open", expanded],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            return {"ok": True, "path": expanded}
        except OSError as error:
            return {"ok": False, "error": str(error)}
