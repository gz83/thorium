#!/usr/bin/env bash
# Copyright (c) 2026 Alex313031 and gz83.

set -euo pipefail
unset chrome_posixly_correct
if [[ "$(declare -p POSIXLY_CORRECT 2>/dev/null)" == "declare -x "* ]]; then
  chrome_posixly_correct="$POSIXLY_CORRECT"
fi
set +o posix

HERE="$(dirname -- "$(readlink -f -- "${BASH_SOURCE[0]}")")"
mkdir -p -- "$HERE/USER_DATA"
export LD_LIBRARY_PATH="$HERE/BIN:$HERE/BIN/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export CHROME_DEVEL_SANDBOX="${CHROME_DEVEL_SANDBOX:-$HERE/BIN/chrome_sandbox}"
cd -- "$HERE/BIN"

# Keep child processes from inheriting the invoking terminal directly.
exec < /dev/null
exec > >(exec cat)
exec 2> >(exec cat >&2)
if [[ -v chrome_posixly_correct ]]; then
  export POSIXLY_CORRECT="$chrome_posixly_correct"
fi
exec "$HERE/BIN/thorium_shell" \
  "--user-data-dir=$HERE/USER_DATA" \
  --enable-experimental-web-platform-features \
  --enable-clear-hevc-for-testing "$@"
