import { useSyncExternalStore } from "react";
import type { Snapshot } from "./types";

const emptySnapshot: Snapshot = {
  revision: 0,
  baseUrl: "",
  configPath: "",
  setupError: "",
  lastError: "Waiting for the Syncthing Monitor backend",
  reachable: false,
  overallState: "offline",
  completionPulseActive: false,
  folders: [],
  devices: [],
  attention: [],
  summary: {
    folderCount: 0,
    deviceCount: 0,
    connectedDevices: 0,
    activeFolders: 0,
    activeRemoteDevices: 0,
    busyFolders: 0,
    pausedFolders: 0,
    allDevicesPaused: false,
    overdueDevices: 0,
    attentionCount: 0,
    totalGlobalBytes: 0,
    totalLocalBytes: 0,
    totalNeedBytes: 0,
    totalNeedItems: 0,
    totalFailedItems: 0,
    overallPercent: 100,
    inRate: 0,
    outRate: 0,
  },
  system: { myId: "", myName: "", version: "", uptimeSeconds: 0 },
  lastSuccessfulSync: "",
};

let current = emptySnapshot;
const listeners = new Set<() => void>();

export function updateSnapshot(snapshot: Snapshot): void {
  if (snapshot.revision < current.revision) return;
  current = snapshot;
  listeners.forEach((listener) => listener());
}

export function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function getCurrentSnapshot(): Snapshot {
  return current;
}

export function useSnapshot(): Snapshot {
  return useSyncExternalStore(subscribe, getCurrentSnapshot, getCurrentSnapshot);
}

