#!/usr/bin/env python3
# Copyright (c) 2026 Alex313031 and gz83.

"""Supervise temporary sessions for native and portable Linux packages.

setup.py copies this shared helper into Chromium's Linux installer sources.
"""

import argparse
import ctypes
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile


def enable_subreaper():
    # A restarted browser (and double-forked helpers) becomes our child when
    # its parent exits, even if it has created a new process group/session.
    libc = ctypes.CDLL(None, use_errno=True)
    prctl = libc.prctl
    prctl.argtypes = (ctypes.c_int,) + (ctypes.c_ulong,) * 4
    prctl.restype = ctypes.c_int
    if prctl(36, 1, 0, 0, 0) != 0:  # PR_SET_CHILD_SUBREAPER
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error))


def supervise(command, profile_after=0):
    enable_subreaper()
    children_file = Path("/proc/self/task") / str(os.getpid()) / "children"
    # Require procfs before launching so signal forwarding can reach adopted
    # children as well as the original browser.
    children_file.read_text()
    pending_signal = 0

    def forward_signal(signum, _frame=None):
        nonlocal pending_signal
        pending_signal = signum
        for child in children_file.read_text().split():
            try:
                os.kill(int(child), signum)
            except ProcessLookupError:
                pass

    previous_handlers = {}
    for signum in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        previous_handlers[signum] = signal.signal(signum, forward_signal)

    profile = None
    browser = None
    children_finished = False
    try:
        profile = Path(tempfile.mkdtemp(prefix="thorium-temp-profile."))
        cache = profile / "cache"
        cache.mkdir()
        print(f"Using temporary profile: {profile}", flush=True)
        if pending_signal:
            return 128 + pending_signal
        environment = dict(os.environ, PROFILE=str(profile), CACHE=str(cache))
        profile_index = 1 + profile_after
        browser = subprocess.Popen([
            *command[:profile_index],
            f"--user-data-dir={profile}",
            f"--disk-cache-dir={cache}",
            *command[profile_index:],
        ], env=environment)
        while True:
            # A terminating parent may have just left us newly adopted
            # children. Forward the shutdown request to those children too.
            if pending_signal:
                forward_signal(pending_signal)
            try:
                pid, status = os.waitpid(-1, 0)
            except ChildProcessError:
                children_finished = True
                break
            if pid == browser.pid:
                browser.returncode = (os.WEXITSTATUS(status) if os.WIFEXITED(status)
                                      else -os.WTERMSIG(status))
        if pending_signal:
            return 128 + pending_signal
        code = browser.returncode
        return code if code >= 0 else 128 - code
    finally:
        if profile is not None:
            if browser is None or children_finished:
                try:
                    shutil.rmtree(profile)
                except OSError as error:
                    print(f"warning: could not remove {profile}: {error}", file=sys.stderr)
            else:
                # An unexpected supervisor failure must not destroy a profile
                # that a browser process could still be using.
                print(f"warning: session may still be running; profile retained: {profile}",
                      file=sys.stderr)
        for signum, handler in previous_handlers.items():
            signal.signal(signum, handler)


def main():
    if sys.platform != "linux" or sys.version_info < (3, 8):
        print("error: temporary profiles require Linux and Python 3.8 or newer",
              file=sys.stderr)
        return 1
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--profile-after", type=int, default=0,
        help="number of browser arguments before the temporary profile options",
    )
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if not args.command:
        parser.error("a browser command is required")
    if not 0 <= args.profile_after < len(args.command):
        parser.error("--profile-after is outside the browser argument list")
    try:
        return supervise(args.command, args.profile_after)
    except OSError as error:
        print(f"error: could not supervise temporary browser session: {error}",
              file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
