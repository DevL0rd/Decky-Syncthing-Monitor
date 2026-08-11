import { addEventListener, definePlugin, removeEventListener, toaster } from "@decky/api";
import { staticClasses } from "@decky/ui";
import { getSnapshot } from "./api";
import { SyncthingPanel } from "./SyncthingPanel";
import { StatusIcon } from "./components/Common";
import { updateSnapshot, useSnapshot } from "./store";
import type { NotificationPayload, Snapshot } from "./types";

function PluginIcon() {
  const snapshot = useSnapshot();
  return (
    <StatusIcon
      state={snapshot.overallState}
      pulse={snapshot.overallState === "syncing" || snapshot.completionPulseActive}
      size={22}
    />
  );
}

export default definePlugin(() => {
  const stateListener = addEventListener<[snapshot: Snapshot]>("syncthing_state", (snapshot) => {
    updateSnapshot(snapshot);
  });
  const notificationListener = addEventListener<[payload: NotificationPayload]>("syncthing_notification", (payload) => {
    toaster.toast({
      title: payload.title,
      body: payload.body,
      critical: payload.urgent,
      playSound: true,
      showToast: true,
    });
  });

  void getSnapshot().then(updateSnapshot).catch((error: unknown) => {
    console.error("Syncthing Monitor could not get its initial state", error);
  });

  return {
    name: "Syncthing Monitor",
    titleView: <div className={staticClasses.Title}>Syncthing Monitor</div>,
    content: <SyncthingPanel />,
    icon: <PluginIcon />,
    alwaysRender: true,
    onDismount() {
      removeEventListener("syncthing_state", stateListener);
      removeEventListener("syncthing_notification", notificationListener);
    },
  };
});

