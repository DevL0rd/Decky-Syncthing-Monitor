export type OverallState = "setup" | "offline" | "error" | "syncing" | "busy" | "empty" | "paused" | "ok";
export type ItemState = "paused" | "unknown" | "error" | "local" | "busy" | "ok" | "offline" | "stale";

export interface NeedItem {
  name: string;
  size: number;
  stage: "Now" | "Next" | "Later";
}

export interface FolderError {
  path?: string;
  error?: string;
}

export interface Folder {
  id: string;
  label?: string;
  path?: string;
  type?: string;
  paused?: boolean;
  devices?: Array<{ deviceID: string }>;
  state: ItemState;
  percent: number;
  status: Record<string, unknown>;
  stats: Record<string, unknown>;
  errors: FolderError[];
  needItems: NeedItem[];
  needLoading: boolean;
}

export interface Device {
  deviceID: string;
  name?: string;
  paused?: boolean;
  state: ItemState;
  receiving: boolean;
  overdue: boolean;
  connection: Record<string, unknown>;
  completion: Record<string, unknown>;
  stats: Record<string, unknown>;
}

export interface AttentionItem {
  kind: "folder" | "system" | "device" | "folderOffer";
  title: string;
  detail: string;
  when?: string;
}

export interface Summary {
  folderCount: number;
  deviceCount: number;
  connectedDevices: number;
  activeFolders: number;
  activeRemoteDevices: number;
  busyFolders: number;
  pausedFolders: number;
  allDevicesPaused: boolean;
  overdueDevices: number;
  attentionCount: number;
  totalGlobalBytes: number;
  totalLocalBytes: number;
  totalNeedBytes: number;
  totalNeedItems: number;
  totalFailedItems: number;
  overallPercent: number;
  inRate: number;
  outRate: number;
}

export interface Snapshot {
  revision: number;
  baseUrl: string;
  configPath: string;
  setupError: string;
  lastError: string;
  reachable: boolean;
  overallState: OverallState;
  completionPulseActive: boolean;
  folders: Folder[];
  devices: Device[];
  attention: AttentionItem[];
  summary: Summary;
  system: {
    myId: string;
    myName: string;
    version: string;
    uptimeSeconds: number;
  };
  lastSuccessfulSync: string;
}

export interface Settings {
  serverUrl: string;
  apiKey: string;
  offlineGraceHours: number;
  notifySyncComplete: boolean;
  notifyErrors: boolean;
  notifyInvitations: boolean;
  notifyOfflineDevices: boolean;
  lastSuccessfulSync: string;
}

export interface NotificationPayload {
  title: string;
  body: string;
  urgent: boolean;
}

export interface OpenFolderResult {
  ok: boolean;
  path?: string;
  error?: string;
}
