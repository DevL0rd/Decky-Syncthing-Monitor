import type { Device, Folder, Snapshot } from "./types";

export function numberValue(value: unknown): number {
  const number = Number(value ?? 0);
  return Number.isFinite(number) ? number : 0;
}

export function formatBytes(value: unknown): string {
  let bytes = numberValue(value);
  if (bytes < 1000) return `${Math.round(bytes)} B`;
  const units = ["kB", "MB", "GB", "TB", "PB"];
  let index = -1;
  do {
    bytes /= 1000;
    index += 1;
  } while (bytes >= 1000 && index < units.length - 1);
  const digits = bytes >= 100 ? 0 : bytes >= 10 ? 1 : 2;
  return `${bytes.toFixed(digits)} ${units[index]}`;
}

export function formatRate(value: unknown): string {
  return `${formatBytes(value)}/s`;
}

export function formatNumber(value: unknown): string {
  return Math.round(numberValue(value)).toLocaleString();
}

export function validTimestamp(stamp: unknown): boolean {
  if (!stamp) return false;
  const date = new Date(String(stamp));
  return !Number.isNaN(date.getTime()) && date.getFullYear() >= 1971;
}

export function formatWhen(stamp: unknown): string {
  if (!validTimestamp(stamp)) return "never";
  const date = new Date(String(stamp));
  const seconds = (Date.now() - date.getTime()) / 1000;
  if (seconds < 60) return "just now";
  if (seconds < 3600) {
    const minutes = Math.floor(seconds / 60);
    return `${minutes} minute${minutes === 1 ? "" : "s"} ago`;
  }
  if (seconds < 86400) {
    const hours = Math.floor(seconds / 3600);
    return `${hours} hour${hours === 1 ? "" : "s"} ago`;
  }
  if (seconds < 604800) {
    const days = Math.floor(seconds / 86400);
    return `${days} day${days === 1 ? "" : "s"} ago`;
  }
  return date.toLocaleDateString();
}

export function formatDuration(value: unknown): string {
  const seconds = Math.max(0, Math.floor(numberValue(value)));
  if (seconds < 60) return `${seconds} second${seconds === 1 ? "" : "s"}`;
  if (seconds < 3600) {
    const minutes = Math.floor(seconds / 60);
    return `${minutes} minute${minutes === 1 ? "" : "s"}`;
  }
  if (seconds < 86400) {
    const hours = Math.floor(seconds / 3600);
    return `${hours} hour${hours === 1 ? "" : "s"}`;
  }
  const days = Math.floor(seconds / 86400);
  return `${days} day${days === 1 ? "" : "s"}`;
}

export function formatUptime(value: unknown): string {
  const total = Math.max(0, Math.floor(numberValue(value)));
  const days = Math.floor(total / 86400);
  const hours = Math.floor((total % 86400) / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  if (days > 0) return `${days}d ${hours}h`;
  if (hours > 0) return `${hours}h ${minutes}m`;
  return `${minutes}m`;
}

export function folderTypeText(type?: string): string {
  if (type === "sendonly") return "Send only";
  if (type === "receiveonly") return "Receive only";
  if (type === "receiveencrypted") return "Receive encrypted";
  return "Send and receive";
}

export function folderStateText(folder: Folder): string {
  const status = folder.status;
  if (folder.state === "paused") return "Paused";
  if (folder.state === "unknown") return "Waiting for status…";
  if (folder.state === "error") {
    if (status.error) return String(status.error);
    const errors = numberValue(status.errors);
    return `${errors} failed item${errors === 1 ? "" : "s"}`;
  }
  if (folder.state === "local") {
    const changed = numberValue(status.receiveOnlyChangedFiles);
    return `${changed} local change${changed === 1 ? "" : "s"} not sent`;
  }
  if (folder.state === "busy") {
    const state = String(status.state ?? "");
    if (state === "scanning") return "Scanning";
    if (state === "scan-waiting") return "Waiting to scan";
    if (state === "sync-waiting") return "Waiting to sync";
    if (state === "sync-preparing") return "Preparing to sync";
    if (state === "cleaning" || state === "cleaning-waiting") return "Cleaning versions";
    if (numberValue(status.needBytes) > 0) return `Syncing · ${formatBytes(status.needBytes)} left`;
    if (numberValue(status.needTotalItems) > 0) {
      const items = numberValue(status.needTotalItems);
      return `Out of sync · ${items} item${items === 1 ? "" : "s"}`;
    }
    return "Syncing";
  }
  return "Up to date";
}

export function deviceStatusText(device: Device): string {
  if (device.paused) return "Paused";
  if (device.connection.connected) {
    if (device.receiving) return "Receiving files";
    const completion = device.completion;
    const needs = numberValue(completion.needBytes) > 0
      || numberValue(completion.needItems) > 0
      || numberValue(completion.needDeletes) > 0
      || (completion.completion !== undefined && numberValue(completion.completion) < 100);
    if (needs && numberValue(completion.needBytes) > 0) return `Syncing · ${formatBytes(completion.needBytes)} left`;
    if (needs) return `Syncing · ${Math.floor(numberValue(completion.completion))}% complete`;
    return "Connected · up to date";
  }
  return validTimestamp(device.stats.lastSeen)
    ? `Disconnected · last seen ${formatWhen(device.stats.lastSeen)}`
    : "Disconnected · never seen";
}

export function overallTitle(snapshot: Snapshot): string {
  const state = snapshot.overallState;
  const summary = snapshot.summary;
  if (state === "setup") return "Syncthing was not found";
  if (state === "offline") return "Syncthing is not responding";
  if (state === "error") return `${summary.attentionCount} item${summary.attentionCount === 1 ? "" : "s"} need attention`;
  if (state === "syncing") {
    if (summary.activeRemoteDevices > 0 && summary.activeFolders === 0) {
      return `Syncing with ${summary.activeRemoteDevices} device${summary.activeRemoteDevices === 1 ? "" : "s"}`;
    }
    if (summary.activeRemoteDevices > 0) return "Syncing with devices";
    if (summary.totalNeedBytes > 0) return `Syncing · ${Math.floor(summary.overallPercent)}%`;
    return "Syncing";
  }
  if (state === "busy") return "Synchronization pending";
  if (state === "paused") return summary.allDevicesPaused ? "All devices are paused" : "Every folder is paused";
  if (state === "empty") return "No folders are configured";
  return "Everything is up to date";
}

export function overallSubtitle(snapshot: Snapshot): string {
  if (snapshot.setupError) return snapshot.setupError;
  if (!snapshot.reachable) return snapshot.lastError || "Waiting for the Syncthing API";
  const summary = snapshot.summary;
  const parts = [`${summary.folderCount} folder${summary.folderCount === 1 ? "" : "s"}`];
  if (summary.deviceCount > 0) parts.push(`${summary.connectedDevices} of ${summary.deviceCount} devices online`);
  if (summary.activeRemoteDevices > 0) parts.push(`${summary.activeRemoteDevices} remote device${summary.activeRemoteDevices === 1 ? "" : "s"} syncing`);
  if (summary.totalNeedBytes > 0) parts.push(`${formatBytes(summary.totalNeedBytes)} left`);
  else if (summary.totalNeedItems > 0) parts.push(`${summary.totalNeedItems} item${summary.totalNeedItems === 1 ? "" : "s"} left`);
  if (summary.pausedFolders > 0 && snapshot.overallState !== "paused") parts.push(`${summary.pausedFolders} paused`);
  if (summary.overdueDevices > 0) parts.push(`${summary.overdueDevices} device${summary.overdueDevices === 1 ? "" : "s"} overdue`);
  if (validTimestamp(snapshot.lastSuccessfulSync)) parts.push(`synced ${formatWhen(snapshot.lastSuccessfulSync)}`);
  return parts.join(" · ");
}

