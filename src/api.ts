import { callable } from "@decky/api";
import type { OpenFolderResult, Settings, Snapshot } from "./types";

export const getSnapshot = callable<[], Snapshot>("get_snapshot");
export const getSettings = callable<[], Settings>("get_settings");
export const saveSettings = callable<[settings: Settings], Settings>("save_settings");
export const refreshNow = callable<[], Snapshot>("refresh_now");
export const loadFolderNeed = callable<[folderId: string], Snapshot>("load_folder_need");
export const rescanFolder = callable<[folderId: string], Snapshot>("rescan_folder");
export const rescanAll = callable<[], Snapshot>("rescan_all");
export const setFolderPaused = callable<[folderId: string, paused: boolean], Snapshot>("set_folder_paused");
export const setDevicePaused = callable<[deviceId: string, paused: boolean], Snapshot>("set_device_paused");
export const setAllPaused = callable<[paused: boolean], Snapshot>("set_all_paused");
export const openFolder = callable<[path: string], OpenFolderResult>("open_folder");

