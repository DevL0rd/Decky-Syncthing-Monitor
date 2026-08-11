import { useState } from "react";
import { PanelSection, PanelSectionRow, TextField, ToggleField } from "@decky/ui";
import { FaEraser, FaSave, FaTimes } from "react-icons/fa";
import type { Settings } from "../types";
import { MiniButton } from "./Common";

export function SettingsPanel({ initial, onSave, onClose }: {
  initial: Settings;
  onSave: (settings: Settings) => Promise<void>;
  onClose: () => void;
}) {
  const [settings, setSettings] = useState<Settings>(initial);
  const [saving, setSaving] = useState(false);

  const update = <K extends keyof Settings>(key: K, value: Settings[K]) => {
    setSettings((current) => ({ ...current, [key]: value }));
  };

  const save = async () => {
    setSaving(true);
    try {
      await onSave(settings);
      onClose();
    } finally {
      setSaving(false);
    }
  };

  return (
    <div>
      <PanelSection title="Connection override">
        <PanelSectionRow>
          <TextField
            label="Server address"
            description="Leave this and the API key empty to discover the local Syncthing configuration automatically."
            value={settings.serverUrl}
            mustBeURL
            bShowClearAction
            onChange={(event) => update("serverUrl", event.currentTarget.value)}
          />
        </PanelSectionRow>
        <PanelSectionRow>
          <TextField
            label="API key"
            value={settings.apiKey}
            bIsPassword
            bShowClearAction
            onChange={(event) => update("apiKey", event.currentTarget.value)}
          />
        </PanelSectionRow>
        <PanelSectionRow>
          <div style={{ display: "flex", alignItems: "center", gap: 10, width: "100%" }}>
            <div style={{ flex: 1 }}>
              <div>Use automatic discovery</div>
              <div style={{ fontSize: 12, opacity: 0.65 }}>Clear both overrides and use Syncthing's local config.xml.</div>
            </div>
            <MiniButton
              label="Clear connection overrides"
              onClick={() => setSettings((current) => ({ ...current, serverUrl: "", apiKey: "" }))}
            >
              <FaEraser />
            </MiniButton>
          </div>
        </PanelSectionRow>
      </PanelSection>

      <PanelSection title="Device status">
        <PanelSectionRow>
          <TextField
            label="Offline warning (hours)"
            description="Highlight devices after this many hours offline. Set 0 to disable."
            value={String(settings.offlineGraceHours)}
            mustBeNumeric
            rangeMin={0}
            rangeMax={720}
            onChange={(event) => update("offlineGraceHours", Math.max(0, Math.min(720, Number(event.currentTarget.value) || 0)))}
          />
        </PanelSectionRow>
      </PanelSection>

      <PanelSection title="Notifications">
        <PanelSectionRow>
          <ToggleField
            label="Synchronization completes"
            checked={settings.notifySyncComplete}
            onChange={(value) => update("notifySyncComplete", value)}
          />
        </PanelSectionRow>
        <PanelSectionRow>
          <ToggleField
            label="An error occurs"
            checked={settings.notifyErrors}
            onChange={(value) => update("notifyErrors", value)}
          />
        </PanelSectionRow>
        <PanelSectionRow>
          <ToggleField
            label="A device or folder is offered"
            checked={settings.notifyInvitations}
            onChange={(value) => update("notifyInvitations", value)}
          />
        </PanelSectionRow>
        <PanelSectionRow>
          <ToggleField
            label="A device exceeds the offline warning time"
            checked={settings.notifyOfflineDevices}
            onChange={(value) => update("notifyOfflineDevices", value)}
          />
        </PanelSectionRow>
      </PanelSection>

      <PanelSection>
        <PanelSectionRow>
          <div style={{ display: "flex", justifyContent: "flex-end", gap: 8, width: "100%" }}>
            <MiniButton label="Cancel" disabled={saving} onClick={onClose}><FaTimes /></MiniButton>
            <MiniButton label="Save and reconnect" disabled={saving} onClick={() => void save()}>
              <FaSave className={saving ? "stm-pulse" : undefined} />
            </MiniButton>
          </div>
        </PanelSectionRow>
      </PanelSection>
    </div>
  );
}
