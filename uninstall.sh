#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later

set -euo pipefail

readonly DECKY_HOME_DIR="${DECKY_HOME_OVERRIDE:-${HOME}/homebrew}"
readonly TARGET="${DECKY_HOME_DIR}/plugins/Syncthing Monitor"

[[ -n "${DECKY_HOME_DIR}" && "${DECKY_HOME_DIR}" != "/" && "$(basename -- "${TARGET}")" == "Syncthing Monitor" ]] || {
    printf 'Error: refusing to use an unexpected plugin path: %s\n' "${TARGET}" >&2
    exit 1
}

if [[ -d "${TARGET}" ]]; then
    sudo rm -rf -- "${TARGET}"
    printf 'Removed %s.\n' "${TARGET}"
else
    printf 'Syncthing Monitor is not installed.\n'
fi

if systemctl cat plugin_loader.service >/dev/null 2>&1; then
    sudo systemctl restart plugin_loader.service
fi

printf 'Decky settings were retained in %s/settings/Syncthing Monitor.\n' "${DECKY_HOME_DIR}"
