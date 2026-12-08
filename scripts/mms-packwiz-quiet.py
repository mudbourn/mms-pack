#!/usr/bin/env python3
# Filters `packwiz update` output: folds the "no valid versions found" failures
# of pinned mods and their hint lines into one count. Other output passes
# through unchanged, and a prompt with no line ending is shown as it arrives.

import os
import re
import sys

# ── state ──
PINNED = re.compile(r"^Failed to check updates for (.+): failed to get latest version: no valid versions found$")
pinned = []
in_hint = False
reported = False


def report():
    global reported
    if pinned and not reported:
        sys.stdout.write(f"{len(pinned)} mods pinned or off-Modrinth, no update check\n")
        reported = True


def line(text):
    global in_hint
    if in_hint and text.startswith("\t"):
        return
    in_hint = False
    match = PINNED.match(text)
    if match:
        pinned.append(match.group(1))
        in_hint = True
        return
    sys.stdout.write(text + "\n")


# ── stream ──
buf = b""
while True:
    chunk = os.read(0, 4096)
    if not chunk:
        break
    buf += chunk
    *lines, buf = buf.split(b"\n")
    for raw in lines:
        line(raw.decode("utf-8", "replace"))
    if buf:
        report()
        sys.stdout.write(buf.decode("utf-8", "replace"))
        buf = b""
    sys.stdout.flush()
report()
sys.stdout.flush()
