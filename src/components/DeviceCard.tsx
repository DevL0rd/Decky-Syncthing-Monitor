import { Focusable } from "@decky/ui";
import { FaChevronDown, FaChevronRight, FaPause, FaPlay } from "react-icons/fa";
import type { Device } from "../types";
import { deviceStatusText, formatBytes, formatDuration, formatWhen, numberValue, validTimestamp } from "../format";
import { Card, colors, DetailRow, MiniButton, separatorStyle, StatusDot } from "./Common";

export function DeviceCard({ device, expanded, onToggle, onPause }: {
  device: Device;
  expanded: boolean;
  onToggle: () => void;
  onPause: () => void;
}) {
  const connection = device.connection;
  const completion = device.completion;
  const stats = device.stats;
  const dotState = device.state === "offline" ? "unknown" : device.state;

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
          <StatusDot state={dotState} pulse={device.state === "busy"} />
          <div style={{ flex: 1, minWidth: 0 }}>
            <div style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
              {device.name || device.deviceID.slice(0, 7)}
            </div>
            <div
              style={{
                fontSize: 12,
                color: device.state === "stale" ? colors.warning : colors.text,
                opacity: device.state === "stale" ? 1 : 0.62,
                overflow: "hidden",
                textOverflow: "ellipsis",
                whiteSpace: "nowrap",
              }}
            >
              {deviceStatusText(device)}
            </div>
          </div>
          {expanded ? <FaChevronDown size={12} style={{ opacity: 0.6 }} /> : <FaChevronRight size={12} style={{ opacity: 0.6 }} />}
        </div>

        {expanded && (
          <div onClick={(event) => event.stopPropagation()}>
            <div style={separatorStyle} />
            <div style={{ display: "flex", justifyContent: "flex-end", marginBottom: 5 }}>
              <MiniButton label={device.paused ? "Resume device" : "Pause device"} onClick={onPause}>
                {device.paused ? <FaPlay /> : <FaPause />}
              </MiniButton>
            </div>
            <DetailRow
              label="Address"
              value={`${String(connection.address ?? "")} · ${String(connection.type ?? "")}`}
              visible={Boolean(connection.address)}
            />
            <DetailRow label="Version" value={String(connection.clientVersion ?? "")} visible={Boolean(connection.clientVersion)} />
            <DetailRow
              label="Transferred"
              value={`${formatBytes(connection.inBytesTotal)} in · ${formatBytes(connection.outBytesTotal)} out`}
            />
            <DetailRow
              label="In sync"
              value={`${Math.floor(numberValue(completion.completion))}%`}
              visible={completion.completion !== undefined}
            />
            <DetailRow label="Last seen" value={validTimestamp(stats.lastSeen) ? formatWhen(stats.lastSeen) : "never"} />
            <DetailRow
              label="Last connection"
              value={formatDuration(stats.lastConnectionDurationS)}
              visible={numberValue(stats.lastConnectionDurationS) > 0}
            />
            <DetailRow label="Device ID" value={device.deviceID.slice(0, 7)} />
          </div>
        )}
      </Card>
    </Focusable>
  );
}
