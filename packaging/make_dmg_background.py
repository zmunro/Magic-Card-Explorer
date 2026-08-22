#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "PySide6-Essentials>=6.6",
#   "requests>=2.31",
# ]
# ///
"""Render the background art shown inside the installer window (the .dmg).

Two jobs: make "drag the icon onto Applications" obvious without reading, and
warn about the one-time macOS security prompt *before* the user hits it, since
the app is not signed by an Apple Developer account.

    uv run packaging/make_dmg_background.py
"""

import os
import subprocess
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from PySide6.QtCore import QRectF, Qt  # noqa: E402
from PySide6.QtGui import (  # noqa: E402
    QColor, QFont, QGuiApplication, QPainter, QPainterPath, QPen, QPixmap,
)

OUT = Path(__file__).resolve().parent / "dmg"

# Must match the Finder window geometry set in build_macos.sh.
W, H = 900, 560

BG = "#131317"       # same near-black as the app itself
TEXT = "#e6e6ee"
MUTED = "#8b8b97"
PURPLE = "#7c3aed"
AMBER = "#f0b429"


def draw_arrow(p: QPainter, x1: float, y: float, x2: float) -> None:
    pen = QPen(QColor(PURPLE), 5)
    pen.setCapStyle(Qt.RoundCap)
    p.setPen(pen)
    p.drawLine(int(x1), int(y), int(x2 - 16), int(y))

    head = QPainterPath()
    head.moveTo(x2, y)
    head.lineTo(x2 - 20, y - 13)
    head.lineTo(x2 - 20, y + 13)
    head.closeSubpath()
    p.fillPath(head, QColor(PURPLE))


def render(scale: int) -> QPixmap:
    """Paint the background in logical W x H units at `scale` device pixels."""
    pm = QPixmap(W * scale, H * scale)
    pm.fill(QColor(BG))

    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setRenderHint(QPainter.TextAntialiasing, True)
    p.scale(scale, scale)

    title = QFont("Helvetica Neue", 30, QFont.DemiBold)
    step = QFont("Helvetica Neue", 15)
    note_head = QFont("Helvetica Neue", 14, QFont.DemiBold)
    note = QFont("Helvetica Neue", 13)

    p.setFont(title)
    p.setPen(QColor(TEXT))
    p.drawText(QRectF(0, 44, W, 44), Qt.AlignHCenter, "Install Magic Card Explorer")

    p.setFont(step)
    p.setPen(QColor(MUTED))
    p.drawText(
        QRectF(0, 92, W, 26), Qt.AlignHCenter,
        "Drag the spiral onto the Applications folder.",
    )

    # The arrow sits between the two icons that build_macos.sh positions at
    # x=250 and x=650, centred on y=250.
    draw_arrow(p, 360, 250, 540)

    # --- one-time security step -------------------------------------------
    card = QRectF(70, 392, W - 140, 116)
    path = QPainterPath()
    path.addRoundedRect(card, 14, 14)
    p.fillPath(path, QColor("#1b1b21"))
    p.setPen(QPen(QColor(AMBER), 1))
    p.drawPath(path)

    p.setFont(note_head)
    p.setPen(QColor(AMBER))
    p.drawText(
        QRectF(card.x() + 26, card.y() + 18, card.width() - 52, 22),
        Qt.AlignLeft, "The first time you open it, macOS will say it can't verify the app.",
    )

    p.setFont(note)
    p.setPen(QColor(MUTED))
    p.drawText(
        QRectF(card.x() + 26, card.y() + 46, card.width() - 52, 60),
        Qt.AlignLeft | Qt.TextWordWrap,
        "That is normal for a free app without a $99/year Apple certificate — it is not a virus.\n"
        "Click Done, then open  System Settings › Privacy & Security  and click "
        "“Open Anyway”. You only ever do this once.",
    )

    p.end()
    return pm


def main() -> None:
    QGuiApplication([])
    OUT.mkdir(parents=True, exist_ok=True)

    one, two = OUT / "background.png", OUT / "background@2x.png"
    for scale, dest in ((1, one), (2, two)):
        if not render(scale).save(str(dest), "PNG"):
            raise SystemExit(f"failed to write {dest}")
        print(f"wrote {dest} ({W * scale}x{H * scale})")

    # Finder only picks a Retina background out of a multi-representation TIFF,
    # so fold the two PNGs into one. Falls back to the plain PNG off-macOS.
    if sys.platform == "darwin":
        tiff = OUT / "background.tiff"
        subprocess.run(
            ["tiffutil", "-cathidpicheck", str(one), str(two), "-out", str(tiff)],
            check=True, capture_output=True,
        )
        print(f"wrote {tiff}")


if __name__ == "__main__":
    main()
