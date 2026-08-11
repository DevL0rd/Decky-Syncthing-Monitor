# Decky Syncthing Monitor

A controller-friendly Decky Loader plugin for monitoring and controlling a
local or remote Syncthing instance from the Quick Access menu.

Its Python backend runs whenever Decky Loader is running, including while the
plugin panel is closed. It connects directly to Syncthing and does not install
a separate daemon or system service.

## Features

- Dynamic plugin icon with healthy, pending, syncing, paused, error, and
  unavailable states
- Overall progress, transfer rates, local data size, pending count, Syncthing
  version, uptime, and last-successful-sync time
- Attention inbox for folder failures, Syncthing errors, device invitations,
  and folder offers
- Expandable folder rows with mode, path, content size, remaining work, peers,
  last scan, last change, sync queue, and failed items
- Folder open, rescan, pause, and resume controls plus rescan-all
- Expandable device rows with connection state, address, client version,
  transferred bytes, completion, last seen, and connection duration
- Device pause/resume and guarded pause-all/resume-all
- Configurable offline-device warning period
- Decky notifications for completed syncs, errors, invitations, and overdue
  devices
- Automatic local Syncthing address and API-key discovery
- Manual server and API-key overrides for nonstandard or remote instances
- One-click access to the Syncthing web interface
- Syncthing REST and event-stream updates while Decky Loader is active

The monitor is event-driven. It keeps Syncthing's normal and disk event
long-polls open concurrently, applies direct state changes, coalesces related
refreshes for 100 milliseconds, detects missed event IDs, and falls back to a
full refresh only after a gap, unknown event, reconnect, or the lightweight
periodic safety check. The plugin-list status dot updates from the same state
machine and uses distinct syncing and ten-second completion pulses.

## Requirements

- Decky Loader
- Syncthing running for the same user, or the address and API key for another
  reachable Syncthing instance
- Node.js and npm for building from this checkout
- `sudo` permission to write Decky's root-owned plugin directory and restart
  Decky Loader

Syncthing should normally use its default GUI/API port, `8384`. Port `8080`
conflicts with Decky Loader.

## Install

```bash
./install.sh
```

The installer builds the frontend, performs basic TypeScript and Python syntax
checks, copies only the runtime files into Decky's plugin directory, and
restarts Decky Loader.

If Decky is not under `~/homebrew`, set its directory explicitly:

```bash
DECKY_HOME_OVERRIDE=/path/to/homebrew ./install.sh
```

## Use

Open the Quick Access menu, select Decky, and open **Syncthing Monitor**. Local
Syncthing configuration is discovered automatically from current and legacy
XDG locations. Open the cog button to set a connection override, notification
preferences, or the offline warning time.

Opening a synchronized folder asks the current desktop session to handle the
path with `xdg-open`. On handheld environments that do not expose a file
manager in Gaming Mode, use the action in Desktop Mode.

## Uninstall

```bash
./uninstall.sh
```

The uninstall script removes the plugin and restarts Decky Loader. It retains
the plugin's settings so a later reinstall restores the same connection and
notification preferences.

## License

GPL-3.0-or-later.
