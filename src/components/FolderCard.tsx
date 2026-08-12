import { Focusable } from "@decky/ui";
import { FaChevronDown, FaChevronRight, FaFolderOpen, FaPause, FaPlay, FaRedo } from "react-icons/fa";
import type { Device, Folder } from "../types";
import { folderStateText, folderTypeText, formatBytes, formatNumber, formatWhen, numberValue } from "../format";
import { Card, colors, DetailRow, MiniButton, Progress, separatorStyle, StatusDot } from "./Common";

export function FolderCard({ folder, devices, myId, expanded, onToggle, onOpen, onRescan, onPause }: {
  folder: Folder;
  devices: Device[];
  myId: string;
  expanded: boolean;
  onToggle: () => void;
  onOpen: () => void;
  onRescan: () => void;
  onPause: () => void;
}) {
  const status = folder.status;
  const stats = folder.stats;
  const lastFile = (stats.lastFile && typeof stats.lastFile === "object")
    ? stats.lastFile as Record<string, unknown>
    : undefined;
  const sharedWith = (folder.devices ?? [])
    .filter((entry) => entry.deviceID !== myId)
    .map((entry) => devices.find((device) => device.deviceID === entry.deviceID)?.name ?? entry.deviceID.slice(0, 7));

  return (
    <Focusable
      onActivate={onToggle}
      onClick={onToggle}
      flow-children="vertical"
      focusClassName="stm-card-focused"
      focusWithinClassName="stm-card-focus-within"
    >
      <Card active={expanded}>
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <StatusDot state={folder.state} pulse={folder.state === "busy"} />
          <div style={{ flex: 1, minWidth: 0 }}>
            <div style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{folder.label || folder.id}</div>
            <div
              style={{
                fontSize: 12,
                color: folder.state === "error" ? colors.error : colors.text,
                opacity: folder.state === "error" ? 1 : 0.62,
                overflow: "hidden",
                textOverflow: "ellipsis",
                whiteSpace: "nowrap",
              }}
            >
              {folderStateText(folder)}
            </div>
          </div>
          {folder.state === "busy" && numberValue(status.needBytes) > 0 && (
            <span style={{ color: colors.warning, fontWeight: 650 }}>{Math.floor(folder.percent)}%</span>
          )}
          {expanded ? <FaChevronDown size={12} style={{ opacity: 0.6 }} /> : <FaChevronRight size={12} style={{ opacity: 0.6 }} />}
        </div>

        {folder.state === "busy" && numberValue(status.needBytes) > 0 && <Progress value={folder.percent} />}

        {expanded && (
          <div onClick={(event) => event.stopPropagation()}>
            <div style={separatorStyle} />
            <div style={{ display: "flex", gap: 5, marginBottom: 7 }}>
              <MiniButton label="Open folder" onClick={onOpen}><FaFolderOpen /></MiniButton>
              <MiniButton label="Rescan folder" onClick={onRescan} disabled={Boolean(folder.paused)}><FaRedo /></MiniButton>
              <MiniButton label={folder.paused ? "Resume folder" : "Pause folder"} onClick={onPause}>
                {folder.paused ? <FaPlay /> : <FaPause />}
              </MiniButton>
            </div>
            <DetailRow label="Path" value={folder.path ?? ""} />
            <DetailRow label="Mode" value={folderTypeText(folder.type)} />
            <DetailRow label="Content" value={`${formatBytes(status.localBytes)} in ${formatNumber(status.localFiles)} files`} />
            <DetailRow
              label="Remaining"
              value={`${formatBytes(status.needBytes)} in ${formatNumber(status.needTotalItems)} items`}
              visible={numberValue(status.needTotalItems) > 0}
            />

            {folder.state === "busy" && (folder.needLoading || folder.needItems.length > 0) && (
              <div style={{ margin: "8px 0 5px" }}>
                <div style={{ fontSize: 12, fontWeight: 650, opacity: 0.72 }}>Sync queue</div>
                {folder.needLoading && <Progress indeterminate />}
                {folder.needItems.map((item, index) => (
                  <div key={`${item.stage}-${item.name}-${index}`} style={{ display: "flex", gap: 8, fontSize: 12, padding: "2px 0" }}>
                    <span style={{ width: 35, opacity: 0.5 }}>{item.stage}</span>
                    <span style={{ flex: 1, minWidth: 0, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{item.name}</span>
                    <span style={{ opacity: 0.6 }}>{formatBytes(item.size)}</span>
                  </div>
                ))}
              </div>
            )}

            <DetailRow label="Shared with" value={sharedWith.length ? sharedWith.join(", ") : "nobody"} />
            <DetailRow label="Last scan" value={formatWhen(stats.lastScan)} />
            <DetailRow
              label="Last change"
              value={lastFile ? `${String(lastFile.filename ?? "").split("/").pop()} · ${formatWhen(lastFile.at)}` : ""}
              visible={Boolean(lastFile?.filename)}
            />

            {folder.errors.slice(0, 4).map((error, index) => (
              <div key={`${error.path}-${index}`} style={{ color: colors.error, fontSize: 12, marginTop: 3, overflowWrap: "anywhere" }}>
                {error.path} — {error.error}
              </div>
            ))}
            {folder.errors.length > 4 && (
              <div style={{ fontSize: 12, opacity: 0.55, marginTop: 3 }}>
                {folder.errors.length - 4} more failed item{folder.errors.length - 4 === 1 ? "" : "s"}
              </div>
            )}
          </div>
        )}
      </Card>
    </Focusable>
  );
}
