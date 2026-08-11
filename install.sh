#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later

set -euo pipefail

readonly SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
readonly DECKY_HOME_DIR="${DECKY_HOME_OVERRIDE:-${HOME}/homebrew}"
readonly PLUGINS_DIR="${DECKY_HOME_DIR}/plugins"
readonly TARGET="${PLUGINS_DIR}/Syncthing Monitor"
INSTALL_RESULT="Installed"

[[ -f "${DECKY_HOME_DIR}/services/PluginLoader" && -d "${PLUGINS_DIR}" ]] || {
    printf 'Error: Decky Loader was not found at %s.\n' "${DECKY_HOME_DIR}" >&2
    printf 'Set DECKY_HOME_OVERRIDE if Decky uses another directory.\n' >&2
    exit 1
}

command -v npm >/dev/null 2>&1 || {
    printf 'Error: npm is required to build the Decky frontend.\n' >&2
    exit 1
}

cd -- "${SCRIPT_DIR}"
printf 'Building Syncthing Monitor...\n'
npm install --no-audit --no-fund >/dev/null
npm run typecheck >/dev/null
npm run build >/dev/null
python3 -m compileall -q main.py backend

readonly STAGE="$(mktemp -d)"
trap 'rm -rf -- "${STAGE}"' EXIT
mkdir -p -- "${STAGE}/Syncthing Monitor"
cp -a -- \
    "${SCRIPT_DIR}/backend" \
    "${SCRIPT_DIR}/dist" \
    "${SCRIPT_DIR}/main.py" \
    "${SCRIPT_DIR}/package.json" \
    "${SCRIPT_DIR}/plugin.json" \
    "${SCRIPT_DIR}/README.md" \
    "${SCRIPT_DIR}/LICENSE" \
    "${STAGE}/Syncthing Monitor/"
find "${STAGE}/Syncthing Monitor" -type d -name __pycache__ -prune -exec rm -rf -- {} +

if [[ -d "${TARGET}" ]]; then
    INSTALL_RESULT="Updated"
    printf 'Updating the existing plugin in %s...\n' "${TARGET}"
else
    printf 'Installing into %s...\n' "${TARGET}"
fi
sudo install -d -m 0755 -- "${PLUGINS_DIR}"
sudo rm -rf -- "${TARGET}"
sudo cp -a -- "${STAGE}/Syncthing Monitor" "${TARGET}"
sudo chown -R root:root -- "${TARGET}"
sudo find "${TARGET}" -type d -exec chmod 0755 -- {} +
sudo find "${TARGET}" -type f -exec chmod 0644 -- {} +

if systemctl cat plugin_loader.service >/dev/null 2>&1; then
    printf 'Restarting Decky Loader...\n'
    sudo systemctl restart plugin_loader.service
    systemctl is-active --quiet plugin_loader.service || {
        printf 'Error: Decky Loader did not become active after the update.\n' >&2
        exit 1
    }
fi

printf '%s Syncthing Monitor and reloaded Decky. Open the Quick Access menu to use it.\n' "${INSTALL_RESULT}"
