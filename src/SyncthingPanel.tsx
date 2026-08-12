import { useEffect, useState } from "react";
import { toaster } from "@decky/api";
import { ConfirmModal, Navigation, showModal } from "@decky/ui";
import {
  FaBell, FaCheck, FaCog, FaDatabase, FaDownload, FaExclamationTriangle, FaGlobe,
  FaPause, FaPlay, FaRedo, FaSync, FaTimes, FaUpload, FaUserPlus,
} from "react-icons/fa";
import {
  getSettings, loadFolderNeed, openFolder, refreshNow, rescanAll, rescanFolder,
  saveSettings, setAllPaused, setDevicePaused, setFolderPaused,
} from "./api";
import {
  formatBytes, formatNumber, formatRate, formatUptime, formatWhen, overallSubtitle, overallTitle,
} from "./format";
import { updateSnapshot, useSnapshot } from "./store";
import type { Settings, Snapshot } from "./types";
import { colors, MiniButton, Progress, SectionTitle, StatTile, StatusIcon } from "./components/Common";
import { DeviceCard } from "./components/DeviceCard";
import { FolderCard } from "./components/FolderCard";
import { SettingsPanel } from "./components/SettingsPanel";

function errorText(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}

export function SyncthingPanel() {
  const snapshot = useSnapshot();
  const [openFolderId, setOpenFolderId] = useState("");
  const [openDeviceId, setOpenDeviceId] = useState("");
  const [pending, setPending] = useState("");
  const [settings, setSettings] = useState<Settings | null>(null);
  const [, setClock] = useState(0);

  useEffect(() => {
    const timer = window.setInterval(() => setClock((value) => value + 1), 60000);
    return () => window.clearInterval(timer);
  }, []);

  const run = async (name: string, action: () => Promise<Snapshot>): Promise<void> => {
    if (pending) return;
    setPending(name);
    try {
      updateSnapshot(await action());
    } catch (error) {
      toaster.toast({ title: "Syncthing Monitor", body: errorText(error), critical: true, playSound: true });
    } finally {
      setPending("");
    }
  };

  const showSettings = async () => {
    try {
      setSettings(await getSettings());
    } catch (error) {
      toaster.toast({ title: "Could not load settings", body: errorText(error), critical: true });
    }
  };

  if (settings) {
    return (
      <SettingsPanel
        initial={settings}
        onClose={() => setSettings(null)}
        onSave={async (next) => {
          try {
            await saveSettings(next);
            toaster.toast({ title: "Syncthing Monitor", body: "Settings saved. Reconnecting…" });
          } catch (error) {
            toaster.toast({ title: "Could not save settings", body: errorText(error), critical: true });
            throw error;
          }
        }}
      />
    );
  }

  const pauseAll = () => {
    if (snapshot.summary.allDevicesPaused) {
      void run("all", () => setAllPaused(false));
      return;
    }
    showModal(
      <ConfirmModal
        strTitle="Pause all Syncthing devices?"
        strDescription="This stops every remote-device connection until you resume them."
        strOKButtonText={<span title="Pause all devices"><FaPause /></span>}
        strCancelButtonText={<span title="Cancel"><FaTimes /></span>}
        bDestructiveWarning
        onOK={() => void run("all", () => setAllPaused(true))}
      />,
    );
  };

  const openFolderPath = async (path: string) => {
    try {
      const result = await openFolder(path);
      if (!result.ok) throw new Error(result.error || "Could not open the folder");
    } catch (error) {
      toaster.toast({ title: "Could not open folder", body: errorText(error), critical: true });
    }
  };

  const attentionIcon = (kind: string) => {
    if (kind === "device") return <FaUserPlus />;
    if (kind === "folderOffer") return <FaBell />;
    return <FaExclamationTriangle />;
  };

  return (
    <div style={{ padding: "4px 0 18px", color: colors.text }}>
      <style>{`
        @keyframes stmPulse { 0%,100% { opacity: 1 } 50% { opacity: .3 } }
        @keyframes stmSlide { from { transform: translateX(-100%) } to { transform: translateX(300%) } }
        .stm-pulse { animation: stmPulse 1.5s ease-in-out infinite; }
        .stm-indeterminate { animation: stmSlide 1.25s ease-in-out infinite; }
        .stm-card-focused > .stm-card,
        .stm-card-focus-within > .stm-card {
          background: rgba(255,255,255,.16) !important;
          box-shadow: inset 0 0 0 2px rgba(255,255,255,.95), 0 2px 8px rgba(0,0,0,.3);
          transform: translateY(-1px);
        }
      `}</style>

      <div style={{ display: "flex", alignItems: "flex-start", gap: 10, padding: "5px 10px 8px" }}>
        <StatusIcon
          state={snapshot.overallState}
          size={34}
        />
        <div style={{ flex: 1, minWidth: 0 }}>
          <div
            style={{
              fontSize: 16,
              fontWeight: 700,
              color: ["error", "offline", "setup"].includes(snapshot.overallState) ? colors.error : colors.text,
              overflow: "hidden",
              textOverflow: "ellipsis",
              whiteSpace: "nowrap",
            }}
          >
            {overallTitle(snapshot)}
          </div>
          <div style={{ fontSize: 12, opacity: 0.65, lineHeight: 1.35 }}>{overallSubtitle(snapshot)}</div>
        </div>
        <div style={{ display: "flex", gap: 4 }}>
          <MiniButton
            label={snapshot.summary.allDevicesPaused ? "Resume all devices" : "Pause all devices"}
            disabled={!snapshot.reachable || snapshot.devices.length === 0 || Boolean(pending)}
            onClick={pauseAll}
          >
            {snapshot.summary.allDevicesPaused ? <FaPlay /> : <FaPause />}
          </MiniButton>
          <MiniButton label="Open Syncthing web interface" disabled={!snapshot.baseUrl} onClick={() => Navigation.NavigateToExternalWeb(snapshot.baseUrl)}>
            <FaGlobe />
          </MiniButton>
          <MiniButton label="Settings" onClick={() => void showSettings()}><FaCog /></MiniButton>
        </div>
      </div>

      {snapshot.overallState === "syncing" && snapshot.summary.totalNeedBytes > 0 && (
        <div style={{ padding: "0 10px" }}><Progress value={snapshot.summary.overallPercent} /></div>
      )}

      <div style={{ display: "flex", padding: "8px 4px 10px" }}>
        <StatTile icon={<FaDownload size={11} />} value={formatRate(snapshot.summary.inRate)} label="Download" />
        <StatTile icon={<FaUpload size={11} />} value={formatRate(snapshot.summary.outRate)} label="Upload" />
        <StatTile icon={<FaDatabase size={11} />} value={formatBytes(snapshot.summary.totalLocalBytes)} label="Local data" />
        <StatTile
          icon={snapshot.summary.attentionCount > 0 ? <FaExclamationTriangle size={11} /> : <FaCheck size={11} />}
          value={formatNumber(snapshot.summary.attentionCount || snapshot.summary.totalNeedItems)}
          label={snapshot.summary.attentionCount > 0 ? "Attention" : "Pending"}
          color={snapshot.summary.attentionCount > 0 ? colors.error : snapshot.summary.totalNeedItems > 0 ? colors.warning : colors.text}
        />
      </div>

      {(snapshot.setupError || (!snapshot.reachable && snapshot.lastError)) && (
        <div style={{ color: colors.error, padding: "4px 10px 8px", fontSize: 13 }}>
          {snapshot.setupError || snapshot.lastError}
          {snapshot.baseUrl && (
            <div style={{ marginTop: 7 }}>
              <MiniButton label="Retry connection" disabled={Boolean(pending)} onClick={() => void run("refresh", refreshNow)}><FaSync /></MiniButton>
            </div>
          )}
        </div>
      )}

      <div style={{ padding: "0 8px" }}>
        {snapshot.attention.length > 0 && (
          <>
            <SectionTitle title="Needs attention" />
            {snapshot.attention.slice(0, 6).map((item, index) => (
              <div key={`${item.kind}-${item.title}-${index}`} style={{ display: "flex", gap: 9, padding: "7px 5px", color: colors.error }}>
                <span style={{ paddingTop: 2 }}>{attentionIcon(item.kind)}</span>
                <div style={{ minWidth: 0 }}>
                  <div style={{ fontWeight: 650, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{item.title}</div>
                  <div style={{ fontSize: 12, opacity: 0.75, overflowWrap: "anywhere" }}>
                    {item.detail}{item.when ? ` · ${formatWhen(item.when)}` : ""}
                  </div>
                </div>
              </div>
            ))}
            {snapshot.attention.length > 6 && (
              <div style={{ fontSize: 12, opacity: 0.58, padding: "3px 5px" }}>
                {snapshot.attention.length - 6} more item{snapshot.attention.length - 6 === 1 ? "" : "s"} need attention
              </div>
            )}
          </>
        )}

        <SectionTitle
          title="Folders"
          trailing={(
            <MiniButton
              label="Rescan every folder"
              disabled={!snapshot.reachable || Boolean(pending)}
              onClick={() => void run("rescan-all", rescanAll)}
            >
              <FaRedo />
            </MiniButton>
          )}
        />
        {snapshot.folders.length === 0 && (
          <div style={{ opacity: 0.55, fontSize: 13, padding: "7px 5px" }}>
            {snapshot.reachable ? "Add a folder in the Syncthing web interface." : "Folders appear once Syncthing responds."}
          </div>
        )}
        {snapshot.folders.map((folder) => (
          <FolderCard
            key={folder.id}
            folder={folder}
            devices={snapshot.devices}
            myId={snapshot.system.myId}
            expanded={openFolderId === folder.id}
            onToggle={() => {
              const opening = openFolderId !== folder.id;
              setOpenFolderId(opening ? folder.id : "");
              if (opening && folder.state === "busy") void run(`need-${folder.id}`, () => loadFolderNeed(folder.id));
            }}
            onOpen={() => void openFolderPath(folder.path ?? "")}
            onRescan={() => void run(`scan-${folder.id}`, () => rescanFolder(folder.id))}
            onPause={() => void run(`folder-${folder.id}`, () => setFolderPaused(folder.id, !folder.paused))}
          />
        ))}

        <SectionTitle title="Devices" />
        {snapshot.devices.length === 0 && (
          <div style={{ opacity: 0.55, fontSize: 13, padding: "7px 5px" }}>No remote devices are configured.</div>
        )}
        {snapshot.devices.map((device) => (
          <DeviceCard
            key={device.deviceID}
            device={device}
            expanded={openDeviceId === device.deviceID}
            onToggle={() => setOpenDeviceId(openDeviceId === device.deviceID ? "" : device.deviceID)}
            onPause={() => void run(`device-${device.deviceID}`, () => setDevicePaused(device.deviceID, !device.paused))}
          />
        ))}

        <div style={{ height: 1, background: colors.separator, margin: "14px 0 8px" }} />
        <div style={{ display: "flex", justifyContent: "space-between", gap: 10, fontSize: 11, opacity: 0.52, padding: "0 3px" }}>
          <span style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
            {snapshot.system.version
              ? `Syncthing ${snapshot.system.version} · up ${formatUptime(snapshot.system.uptimeSeconds)}`
              : "Not connected"}
          </span>
          {snapshot.system.myName && <span>{snapshot.system.myName}</span>}
        </div>
      </div>
    </div>
  );
}
