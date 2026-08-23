#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "PySide6-Essentials>=6.6",
#   "pillow>=10.0",
#   "requests>=2.31",
# ]
# ///
"""Render the app icon to packaging/icons/ as .icns (macOS) and .ico (Windows).

The artwork comes from the app itself (`make_app_icon`), so the launcher icon
can never drift from the spiral on the in-app button.

    uv run packaging/make_icons.py

Regenerate and commit the results whenever the artwork changes; the release
builds consume the committed files rather than re-rendering them, which keeps
Qt off the CI critical path.
"""

import os
import subprocess
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from PySide6.QtGui import QGuiApplication  # noqa: E402

from magic_card import make_app_icon  # noqa: E402

OUT = Path(__file__).resolve().parent / "icons"

# macOS .iconset requires these exact names; @2x is the same pixel count as the
# next size up, but Finder needs both entries present.
ICNS_SIZES = [
    (16, "icon_16x16.png"),
    (32, "icon_16x16@2x.png"),
    (32, "icon_32x32.png"),
    (64, "icon_32x32@2x.png"),
    (128, "icon_128x128.png"),
    (256, "icon_128x128@2x.png"),
    (256, "icon_256x256.png"),
    (512, "icon_256x256@2x.png"),
    (512, "icon_512x512.png"),
    (1024, "icon_512x512@2x.png"),
]

ICO_SIZES = [16, 24, 32, 48, 64, 128, 256]


def render(size: int, path: Path) -> None:
    pm = make_app_icon(size)
    pm.setDevicePixelRatio(1.0)
    if not pm.save(str(path), "PNG"):
        raise SystemExit(f"failed to write {path}")


def main() -> None:
    QGuiApplication([])  # QPixmap needs a GUI application to exist
    OUT.mkdir(parents=True, exist_ok=True)

    # A plain PNG for the download page, written straight into docs/ so the
    # site icon can never drift from the app's.
    render(512, OUT / "icon.png")
    docs = REPO / "docs"
    if docs.is_dir():
        render(512, docs / "icon.png")

    iconset = OUT / "icon.iconset"
    iconset.mkdir(exist_ok=True)
    for size, name in ICNS_SIZES:
        render(size, iconset / name)

    if sys.platform == "darwin":
        subprocess.run(
            ["iconutil", "-c", "icns", str(iconset), "-o", str(OUT / "icon.icns")],
            check=True,
        )
        print(f"wrote {OUT / 'icon.icns'}")
    else:
        print("skipped .icns (iconutil is macOS-only)")

    from PIL import Image

    largest = Image.open(iconset / "icon_512x512@2x.png")
    largest.save(
        OUT / "icon.ico",
        format="ICO",
        sizes=[(s, s) for s in ICO_SIZES],
    )
    print(f"wrote {OUT / 'icon.ico'}")


if __name__ == "__main__":
    main()
