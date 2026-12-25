#!/usr/bin/env bash

# Copyright 2026 The Chromium Authors, the AUR, Alex313031, and gz83.
# Use of this source code is governed by a BSD-style license that can be
# found in the LICENSE file.

set -euo pipefail

# Match Chromium's wrapper when POSIX mode is inherited from the environment.
unset chrome_posixly_correct
if [[ "$(declare -p POSIXLY_CORRECT 2>/dev/null)" == "declare -x "* ]]; then
  chrome_posixly_correct="$POSIXLY_CORRECT"
fi
set +o posix

WRAPPER="$(readlink -f -- "${BASH_SOURCE[0]}")"
HERE="$(dirname -- "$WRAPPER")"
PROFILE="$HERE/.config/thorium"
CACHE="$HERE/.config/cache"
FLAGS_FILE="$HERE/.config/thorium-flags.conf"

export CHROME_WRAPPER="$WRAPPER"
export CHROME_DESKTOP="thorium-portable.desktop"
export CHROME_VERSION_EXTRA="stable, (Portable)"
export GNOME_DISABLE_CRASH_DIALOG=SET_BY_THORIUM
export LD_LIBRARY_PATH="$HERE/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"

usage() {
  cat <<'EOF'
Usage: THORIUM-PORTABLE [--temp-profile] [--safe-mode] [options] [URL]

  --temp-profile  Use a temporary session (requires Python 3.8 or newer).
  --safe-mode     Disable chrome://flags experiments for this launch.
  -h, --help      Show this help.

Additional options are passed directly to Thorium.
EOF
}

temporary_profile=false
safe_mode=false

while (($#)); do
  case "$1" in
    -h | -help | --help)
      usage
      exit 0
      ;;
    --temp-profile)
      if $temporary_profile; then
        echo "error: --temp-profile may only be specified once" >&2
        exit 2
      fi
      temporary_profile=true
      shift
      ;;
    --safe-mode)
      safe_mode=true
      shift
      ;;
    --)
      shift
      break
      ;;
    *)
      break
      ;;
  esac
done

declare -a profile_flags=()
if $temporary_profile; then
  if ! command -v python3 > /dev/null; then
    echo "error: --temp-profile requires Python 3.8 or newer" >&2
    exit 1
  fi
  if [[ ! -f "$HERE/thorium_temp_profile.py" ]]; then
    echo "error: temporary profile helper is missing: $HERE/thorium_temp_profile.py" >&2
    exit 1
  fi
else
  mkdir -p -- "$PROFILE" "$CACHE"
  pending_crashes="$PROFILE/Crash Reports/pending"
  if [[ -d "$pending_crashes" ]]; then
    find "$pending_crashes" -type f -mtime +30 \
      \( -name '*.meta' -o -name '*.dmp' \) -delete
  fi
  profile_flags=("--user-data-dir=$PROFILE" "--disk-cache-dir=$CACHE")
fi

declare -a user_flags=()
if [[ -f "$FLAGS_FILE" ]]; then
  while IFS= read -r flag || [[ -n "$flag" ]]; do
    flag="${flag%$'\r'}"
    [[ -z "$flag" || "$flag" == \#* ]] || user_flags+=("$flag")
  done < "$FLAGS_FILE"
fi
if $safe_mode; then
  user_flags+=("--no-experiments")
fi

command=(
  "$HERE/thorium"
  "--class=thorium-portable"
  "--disable-machine-id"
  "--disable-encryption"
  "${profile_flags[@]}"
  "${user_flags[@]}"
  "$@"
)

# Prevent untrusted child processes from directly inheriting the invoking
# terminal's standard file descriptors. Keep this aligned with Chromium's
# Linux wrapper.
exec < /dev/null
exec > >(exec cat)
exec 2> >(exec cat >&2)

if [[ -v chrome_posixly_correct ]]; then
  export POSIXLY_CORRECT="$chrome_posixly_correct"
fi

if $temporary_profile; then
  # Keep the stdout/stderr cat processes as Bash's children. If we exec'd the
  # supervisor, it would wait for those pipes while keeping them open itself.
  python3 -I "$HERE/thorium_temp_profile.py" "${command[@]}"
else
  # Browser restarts must use the binary path, without re-entering this wrapper.
  exec "${command[@]}"
fi
