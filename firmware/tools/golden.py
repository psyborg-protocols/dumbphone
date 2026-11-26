#!/usr/bin/env python3
"""Golden-frame check for the desktop simulator.

    golden.py check  [name ...]   render scenes, compare with the committed PNGs
    golden.py update [name ...]   render scenes, overwrite the committed PNGs
    golden.py list                print the scene names

Scenes come from tests/golden/scenes.txt. Every render pins the chat data to
fixtures/chats.sample.json (DUMBPHONE_CHAT_DATA), so frames do not depend on
anyone's private host/data/chats.json. Comparison is by decoded pixels, not
file bytes (PNG encoders differ). A failing frame leaves the render and a
diff mask in build-host/golden-diff/.

Run from firmware/ after `just build-desktop` (the justfile recipes do).
Needs Python 3 and Pillow.
"""
import argparse
import os
import shlex
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image, ImageChops

FW = Path(__file__).resolve().parent.parent
SCENES = FW / "tests" / "golden" / "scenes.txt"
SHOTS = FW.parent / "screenshots"
BIN = FW / "build-host" / "dumbphone-desktop"
DIFF_DIR = FW / "build-host" / "golden-diff"
CHAT_DATA = FW / "fixtures" / "chats.sample.json"


def load_scenes():
    scenes = []
    for n, line in enumerate(SCENES.read_text(encoding="utf-8").splitlines(), 1):
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        parts = shlex.split(line)
        if len(parts) < 2 or parts[1] not in ("panel", "window"):
            sys.exit(f"{SCENES}:{n}: expected '<name> <panel|window> <flags...>'")
        scenes.append((parts[0], parts[1], parts[2:]))
    return scenes


def render(scene, tmpdir):
    name, kind, flags = scene
    out = Path(tmpdir) / f"{name}.ppm"
    shot = "--shot" if kind == "panel" else "--shot-win"
    cmd = [str(BIN), shot, str(out), *flags, "--no-server"]
    env = dict(os.environ,
               SDL_VIDEODRIVER=os.environ.get("SDL_VIDEODRIVER", "dummy"),
               DUMBPHONE_CHAT_DATA=str(CHAT_DATA))
    res = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=120)
    if res.returncode != 0 or not out.exists():
        tail = (res.stderr or res.stdout).strip().splitlines()[-5:]
        return name, kind, None, f"render failed (exit {res.returncode}): " + " | ".join(tail)
    return name, kind, Image.open(out).convert("RGB"), None


# Panel frames are LVGL's own software render: bit-identical on every machine.
# Window frames scale the panel into the bezel through SDL, and SDL versions
# round that scale differently by one step per channel, so they get +/-1.
TOLERANCE = {"panel": 0, "window": 1}


def compare(name, kind, img):
    golden = SHOTS / f"{name}.png"
    if not golden.exists():
        return f"no committed {golden.name}"
    ref = Image.open(golden).convert("RGB")
    if ref.size != img.size:
        return f"size {img.size} != committed {ref.size}"
    tol = TOLERANCE[kind]
    diff = ImageChops.difference(ref, img)
    # One mask: a pixel counts when any channel differs by more than tol.
    bands = [b.point(lambda v: 255 if v > tol else 0) for b in diff.split()]
    mask = ImageChops.lighter(ImageChops.lighter(bands[0], bands[1]), bands[2])
    changed = mask.histogram()[255]
    if changed == 0:
        return None
    DIFF_DIR.mkdir(parents=True, exist_ok=True)
    img.save(DIFF_DIR / f"{name}.render.png")
    mask.save(DIFF_DIR / f"{name}.diff.png")
    return f"{changed} px differ (tolerance {tol}) in box {mask.getbbox()}"


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("mode", choices=["check", "update", "list"])
    ap.add_argument("names", nargs="*", help="limit to these scenes")
    ap.add_argument("-j", "--jobs", type=int, default=os.cpu_count() or 4)
    args = ap.parse_args()

    scenes = load_scenes()
    if args.mode == "list":
        print("\n".join(s[0] for s in scenes))
        return 0
    if args.names:
        known = {s[0] for s in scenes}
        unknown = [n for n in args.names if n not in known]
        if unknown:
            sys.exit("unknown scene(s): " + ", ".join(unknown))
        scenes = [s for s in scenes if s[0] in args.names]
    if not BIN.exists():
        sys.exit(f"{BIN} not found: run `just build-desktop` first")

    failures = 0
    with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(args.jobs) as pool:
        for name, kind, img, err in pool.map(lambda s: render(s, tmp), scenes):
            if err:
                print(f"FAIL  {name}: {err}")
                failures += 1
            elif args.mode == "update":
                # Rewrite only frames that changed beyond tolerance, so a
                # different SDL's +/-1 window rounding never churns the PNGs.
                if (SHOTS / f"{name}.png").exists() and compare(name, kind, img) is None:
                    print(f"same  {name}")
                else:
                    img.save(SHOTS / f"{name}.png")
                    print(f"wrote {name}")
            else:
                why = compare(name, kind, img)
                print(f"{'FAIL' if why else 'ok  '}  {name}" + (f": {why}" if why else ""))
                failures += bool(why)

    total = len(scenes)
    print(f"\n{total - failures}/{total} {'written' if args.mode == 'update' else 'match'}")
    if failures and args.mode == "check":
        print(f"renders and diff masks: {DIFF_DIR}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
