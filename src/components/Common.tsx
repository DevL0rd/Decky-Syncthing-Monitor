import type { CSSProperties, ReactNode } from "react";
import { DialogButton } from "@decky/ui";
import { FaSyncAlt } from "react-icons/fa";
import type { ItemState, OverallState } from "../types";

export const colors = {
  ok: "#59bf40",
  warning: "#e7b84b",
  error: "#e46666",
  muted: "#89929d",
  local: "#66a7df",
  text: "#f5f5f5",
  secondary: "rgba(255,255,255,.62)",
  card: "rgba(255,255,255,.045)",
  cardActive: "rgba(255,255,255,.09)",
  separator: "rgba(255,255,255,.12)",
};

export function colorForState(state: ItemState | OverallState): string {
  if (state === "ok") return colors.ok;
  if (state === "busy" || state === "syncing" || state === "stale") return colors.warning;
  if (state === "error" || state === "offline" || state === "setup") return colors.error;
  if (state === "local") return colors.local;
  return colors.muted;
}

export function StatusDot({ state, pulse = false, size = 10 }: { state: ItemState | OverallState; pulse?: boolean; size?: number }) {
  return (
    <span
      className={pulse ? "stm-pulse" : undefined}
      style={{
        display: "inline-block",
        width: size,
        height: size,
        minWidth: size,
        borderRadius: "50%",
        background: colorForState(state),
        boxShadow: "0 0 0 2px rgba(0,0,0,.3)",
      }}
    />
  );
}

export function StatusIcon({ state, pulse = false, size = 30 }: { state: OverallState; pulse?: boolean; size?: number }) {
  return (
    <span style={{ position: "relative", display: "inline-flex", width: size, height: size, color: colors.text }}>
      <FaSyncAlt size={size} style={{ opacity: state === "offline" || state === "setup" ? 0.55 : 1 }} />
      <span style={{ position: "absolute", right: -1, bottom: -1 }}>
        <StatusDot state={state} pulse={pulse} size={Math.max(8, Math.round(size * 0.34))} />
      </span>
    </span>
  );
}

export function SectionTitle({ title, trailing }: { title: string; trailing?: ReactNode }) {
  return (
    <div style={{ display: "flex", alignItems: "center", gap: 8, margin: "15px 0 5px" }}>
      <span style={{ fontSize: 12, fontWeight: 700, letterSpacing: ".06em", opacity: 0.6, textTransform: "uppercase" }}>
        {title}
      </span>
      <span style={{ height: 1, flex: 1, background: colors.separator }} />
      {trailing}
    </div>
  );
}

export function StatTile({ icon, value, label, color }: { icon: ReactNode; value: string; label: string; color?: string }) {
  return (
    <div style={{ flex: 1, minWidth: 0, textAlign: "center" }}>
      <div style={{ display: "flex", alignItems: "center", justifyContent: "center", gap: 4, color: color ?? colors.text, fontWeight: 650 }}>
        {icon}{value}
      </div>
      <div style={{ fontSize: 11, opacity: 0.58, marginTop: 2 }}>{label}</div>
    </div>
  );
}

export function Progress({ value, indeterminate = false }: { value?: number; indeterminate?: boolean }) {
  return (
    <div style={{ height: 4, borderRadius: 3, overflow: "hidden", background: "rgba(255,255,255,.12)", margin: "7px 0" }}>
      <div
        className={indeterminate ? "stm-indeterminate" : undefined}
        style={{
          height: "100%",
          width: indeterminate ? "38%" : `${Math.max(0, Math.min(100, value ?? 0))}%`,
          borderRadius: 3,
          background: colors.warning,
          transition: "width .18s ease-out",
        }}
      />
    </div>
  );
}

export function DetailRow({ label, value, visible = true }: { label: string; value: ReactNode; visible?: boolean }) {
  if (!visible) return null;
  return (
    <div style={{ display: "flex", justifyContent: "space-between", gap: 14, padding: "2px 0", fontSize: 12 }}>
      <span style={{ opacity: 0.55, flexShrink: 0 }}>{label}</span>
      <span style={{ textAlign: "right", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{value}</span>
    </div>
  );
}

export function MiniButton({ children, label, onClick, disabled = false, style }: {
  children: ReactNode;
  label: string;
  onClick: () => void;
  disabled?: boolean;
  style?: CSSProperties;
}) {
  return (
    <DialogButton
      aria-label={label}
      disabled={disabled}
      onClick={(event) => {
        event.stopPropagation();
        onClick();
      }}
      style={{ minWidth: 34, padding: "5px 8px", display: "inline-flex", justifyContent: "center", ...style }}
    >
      <span title={label} style={{ display: "inline-flex", alignItems: "center", justifyContent: "center" }}>
        {children}
      </span>
    </DialogButton>
  );
}

export function Card({ children, active = false, onClick }: { children: ReactNode; active?: boolean; onClick?: () => void }) {
  return (
    <div
      className="stm-card"
      onClick={onClick}
      style={{
        background: active ? colors.cardActive : colors.card,
        borderRadius: 6,
        padding: "9px 10px",
        margin: "4px 0",
        border: `1px solid ${active ? "rgba(255,255,255,.12)" : "transparent"}`,
        transition: "background-color .1s ease-out, box-shadow .1s ease-out, transform .1s ease-out",
      }}
    >
      {children}
    </div>
  );
}

export const separatorStyle: CSSProperties = { height: 1, background: colors.separator, margin: "7px 0" };
