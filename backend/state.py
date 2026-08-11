from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


def _number(value: Any) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0


def valid_timestamp(value: Any) -> bool:
    return parse_timestamp(value) is not None


def parse_timestamp(value: Any) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if parsed.year < 1971:
            return None
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None


def folder_state(folder: dict[str, Any], status: dict[str, Any]) -> str:
    if folder.get("paused"):
        return "paused"
    if not status:
        return "unknown"
    if status.get("error") or status.get("invalid") or _number(status.get("errors")) > 0:
        return "error"
    if status.get("state") == "error":
        return "error"
    if status.get("state") and status.get("state") != "idle":
        return "busy"
    if _number(status.get("needTotalItems")) > 0:
        return "busy"
    if _number(status.get("receiveOnlyChangedFiles")) > 0:
        return "local"
    return "ok"


def folder_percent(status: dict[str, Any]) -> float:
    total = _number(status.get("globalBytes"))
    if total <= 0:
        return 100
    return max(0, min(100, 100 * (total - _number(status.get("needBytes"))) / total))


def device_needs_sync(completion: dict[str, Any]) -> bool:
    if _number(completion.get("needBytes")) > 0:
        return True
    if _number(completion.get("needItems")) > 0:
        return True
    if _number(completion.get("needDeletes")) > 0:
        return True
    return "completion" in completion and _number(completion.get("completion")) < 100


def is_overdue(
    device: dict[str, Any],
    connection: dict[str, Any],
    stats: dict[str, Any],
    grace_hours: int,
) -> bool:
    if device.get("paused") or grace_hours <= 0 or connection.get("connected"):
        return False
    last_seen = parse_timestamp(stats.get("lastSeen"))
    if last_seen is None:
        return False
    return (datetime.now(timezone.utc) - last_seen).total_seconds() >= grace_hours * 3600


def build_snapshot(monitor: Any) -> dict[str, Any]:
    device_names = {
        str(device.get("deviceID", "")): str(device.get("name") or str(device.get("deviceID", ""))[:7])
        for device in monitor.devices
    }
    remote_activity_devices = {device for device, _folder in monitor.remote_download_activity}

    folders: list[dict[str, Any]] = []
    attention: list[dict[str, str]] = []
    state_counts: dict[str, int] = {}
    active_folders = 0
    total_global = 0.0
    total_local = 0.0
    total_need_bytes = 0.0
    total_need_items = 0.0
    total_failed = 0.0

    for source in monitor.folders:
        folder_id = str(source.get("id", ""))
        status = monitor.folder_status.get(folder_id, {})
        errors = monitor.folder_errors.get(folder_id, [])
        state = folder_state(source, status)
        state_counts[state] = state_counts.get(state, 0) + 1
        if status.get("state") == "syncing":
            active_folders += 1
        total_global += _number(status.get("globalBytes"))
        total_local += _number(status.get("localBytes"))
        total_need_bytes += _number(status.get("needBytes"))
        total_need_items += _number(status.get("needTotalItems"))
        total_failed += _number(status.get("errors"))
        clean_status = {
            key: status.get(key)
            for key in (
                "errors", "invalid", "error", "state", "globalBytes", "localBytes", "localFiles",
                "needBytes", "needTotalItems", "receiveOnlyChangedFiles",
            )
            if key in status
        }
        item = {
            "id": folder_id,
            "label": source.get("label", ""),
            "path": source.get("path", ""),
            "type": source.get("type", "sendreceive"),
            "paused": bool(source.get("paused")),
            "devices": [
                {"deviceID": shared.get("deviceID", "")}
                for shared in (source.get("devices") or [])
            ],
            "status": status,
            "errors": errors,
            "stats": {
                "lastScan": monitor.folder_stats.get(folder_id, {}).get("lastScan"),
                "lastFile": monitor.folder_stats.get(folder_id, {}).get("lastFile"),
            },
            "needItems": monitor.folder_need.get(folder_id, []),
            "needLoading": folder_id in monitor.folder_need_loading,
            "state": state,
            "percent": folder_percent(status),
        }
        item["status"] = clean_status
        folders.append(item)
        if state == "error" or errors:
            detail = ""
            if errors:
                detail = str(errors[0].get("error", ""))
            if not detail:
                detail = str(status.get("error") or "Folder needs attention")
            attention.append({
                "kind": "folder",
                "title": str(source.get("label") or folder_id),
                "detail": detail,
            })

    remote_devices: list[dict[str, Any]] = []
    connected_devices = 0
    paused_devices = 0
    overdue_devices = 0
    grace_hours = int(monitor.settings.get("offlineGraceHours", 24))
    for source in monitor.devices:
        device_id = str(source.get("deviceID", ""))
        if device_id == monitor.my_id:
            continue
        connection = monitor.device_connections.get(device_id, {})
        completion = monitor.device_completion.get(device_id, {})
        stats = monitor.device_stats.get(device_id, {})
        receiving = device_id in remote_activity_devices
        overdue = is_overdue(source, connection, stats, grace_hours)
        if connection.get("connected"):
            connected_devices += 1
        if source.get("paused"):
            paused_devices += 1
        if overdue:
            overdue_devices += 1
        if source.get("paused"):
            state = "paused"
        elif connection.get("connected"):
            state = "busy" if receiving or device_needs_sync(completion) else "ok"
        else:
            state = "stale" if overdue else "offline"
        item = {
            "deviceID": device_id,
            "name": source.get("name", ""),
            "paused": bool(source.get("paused")),
            "connection": {
                key: connection.get(key)
                for key in ("connected", "address", "type", "clientVersion", "inBytesTotal", "outBytesTotal")
                if key in connection
            },
            "completion": {
                key: completion.get(key)
                for key in ("completion", "needBytes", "needItems", "needDeletes")
                if key in completion
            },
            "stats": {
                key: stats.get(key)
                for key in ("lastSeen", "lastConnectionDurationS")
                if key in stats
            },
            "receiving": receiving,
            "overdue": overdue,
            "state": state,
        }
        remote_devices.append(item)

    for item in reversed(monitor.system_errors):
        attention.append({
            "kind": "system",
            "title": "Syncthing error",
            "detail": str(item.get("message") or item.get("error") or "Unknown system error"),
            "when": str(item.get("when") or item.get("time") or ""),
        })
    for device_id, pending in monitor.pending_devices.items():
        attention.append({
            "kind": "device",
            "title": str(pending.get("name") or device_id[:7]),
            "detail": "New device invitation" + (f" · {pending.get('address')}" if pending.get("address") else ""),
        })
    for folder_id, offer in monitor.pending_folders.items():
        label = folder_id
        names: list[str] = []
        for device_id, details in (offer.get("offeredBy") or {}).items():
            if details.get("label"):
                label = str(details["label"])
            names.append(device_names.get(device_id, device_id[:7]))
        attention.append({
            "kind": "folderOffer",
            "title": label,
            "detail": f"Folder offered by {', '.join(names)}" if names else "New folder invitation",
        })

    all_devices_paused = bool(remote_devices) and paused_devices == len(remote_devices)
    busy_folders = state_counts.get("busy", 0)
    paused_folders = state_counts.get("paused", 0)
    active_remote = len(remote_activity_devices)
    if monitor.setup_error:
        overall = "setup"
    elif not monitor.reachable:
        overall = "offline"
    elif attention:
        overall = "error"
    elif active_folders > 0 or active_remote > 0:
        overall = "syncing"
    elif busy_folders > 0:
        overall = "busy"
    elif not folders:
        overall = "empty"
    elif paused_folders == len(folders) or all_devices_paused:
        overall = "paused"
    else:
        overall = "ok"
    overall_percent = 100 if total_global <= 0 else max(0, min(100, 100 * (total_global - total_need_bytes) / total_global))

    return {
        "revision": monitor.revision,
        "baseUrl": monitor.base_url,
        "configPath": monitor.config_path,
        "setupError": monitor.setup_error,
        "lastError": monitor.last_error,
        "reachable": monitor.reachable,
        "overallState": overall,
        "completionPulseActive": monitor.completion_pulse_until > datetime.now(timezone.utc).timestamp(),
        "folders": folders,
        "devices": remote_devices,
        "attention": attention,
        "summary": {
            "folderCount": len(folders),
            "deviceCount": len(remote_devices),
            "connectedDevices": connected_devices,
            "activeFolders": active_folders,
            "activeRemoteDevices": active_remote,
            "busyFolders": busy_folders,
            "pausedFolders": paused_folders,
            "allDevicesPaused": all_devices_paused,
            "overdueDevices": overdue_devices,
            "attentionCount": len(attention),
            "totalGlobalBytes": total_global,
            "totalLocalBytes": total_local,
            "totalNeedBytes": total_need_bytes,
            "totalNeedItems": total_need_items,
            "totalFailedItems": total_failed,
            "overallPercent": overall_percent,
            "inRate": monitor.in_rate,
            "outRate": monitor.out_rate,
        },
        "system": {
            "myId": monitor.my_id,
            "myName": device_names.get(monitor.my_id, monitor.my_id[:7]),
            "version": monitor.version,
            "uptimeSeconds": monitor.uptime,
        },
        "lastSuccessfulSync": monitor.settings.get("lastSuccessfulSync", ""),
    }
