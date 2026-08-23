#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "PySide6-Essentials>=6.6",
#   "requests>=2.31",
# ]
# ///
"""Minimal desktop viewer for random Magic: The Gathering cards from Scryfall.

Run with:  uv run magic_card.py
"""

import csv
import html
import json
import math
import os
import sys
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path

import requests
from PySide6.QtCore import QEvent, QObject, QSize, Qt, Signal
from PySide6.QtGui import (
    QColor, QCursor, QIcon, QKeySequence, QPainter, QPainterPath, QPen, QPixmap,
    QShortcut,
)
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QFileDialog, QFrame,
    QGraphicsScene, QGraphicsView, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QMenu, QMessageBox, QPushButton, QSplitter, QTextBrowser,
    QTextEdit, QVBoxLayout, QWidget,
)

API_URL = "https://api.scryfall.com/cards/random"
# Re-fetching a saved card by its Scryfall id, to reopen it in the viewer.
CARD_URL = "https://api.scryfall.com/cards/"
HEADERS = {
    "User-Agent": "MagicCardViewer/1.0",
    "Accept": "application/json",
}

CARD_W = 300
CARD_H = 418  # Scryfall "normal" images are 488x680 → 300 wide keeps aspect

# The UI is laid out once at this fixed "design" size, then scaled as a whole
# to fit the window — so resizing zooms everything uniformly instead of
# reflowing the layout.
DESIGN_W = 360
DESIGN_H = 720

APP_NAME = "Magic Card Explorer"


def user_data_dir() -> Path:
    """Per-user writable folder for our data.

    A packaged app lives in a read-only bundle (and on macOS writing inside it
    breaks the signature), so saved cards can't sit next to the executable the
    way they did when this was just a script.
    """
    if sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support" / APP_NAME
    elif sys.platform == "win32":
        appdata = os.environ.get("APPDATA")
        base = (Path(appdata) if appdata else Path.home()) / APP_NAME
    else:
        data_home = os.environ.get("XDG_DATA_HOME")
        base = (Path(data_home) if data_home else Path.home() / ".local" / "share") / "magic-card-explorer"
    base.mkdir(parents=True, exist_ok=True)
    return base


# Where saved cards are recorded (JSON list, appended to over time).
SAVE_PATH = user_data_dir() / "saved_cards.json"


def load_saved() -> list:
    """Read the saved-card list, tolerating a missing or corrupted file."""
    try:
        records = json.loads(SAVE_PATH.read_text(encoding="utf-8"))
    except Exception:
        return []
    return records if isinstance(records, list) else []


def write_saved(records: list) -> bool:
    """Overwrite the saved-card list. False if it couldn't be written."""
    try:
        SAVE_PATH.write_text(
            json.dumps(records, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception:
        return False
    return True


# Column order used when exporting to a spreadsheet, with headings meant for
# people rather than for the JSON keys underneath.
EXPORT_COLUMNS = [
    ("name", "Name"),
    ("mana_cost", "Mana cost"),
    ("type_line", "Type"),
    ("set_name", "Set"),
    ("oracle_text", "Rules text"),
    ("scryfall_uri", "Scryfall link"),
    ("saved_at", "Saved at"),
]


def export_records(records: list, path: Path) -> None:
    """Write `records` to `path` as CSV or JSON, chosen by file extension."""
    if path.suffix.lower() == ".json":
        path.write_text(
            json.dumps(records, indent=2, ensure_ascii=False), encoding="utf-8")
        return
    # newline="" is required for csv on Windows, or every row gains a blank line.
    with path.open("w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.writer(fh)
        writer.writerow([heading for _, heading in EXPORT_COLUMNS])
        for record in records:
            writer.writerow([record.get(key, "") for key, _ in EXPORT_COLUMNS])


def _migrate_legacy_saves() -> None:
    """Carry over a saved_cards.json left next to the script by older versions."""
    if SAVE_PATH.exists():
        return
    try:
        legacy = Path(__file__).resolve().with_name("saved_cards.json")
    except NameError:  # pragma: no cover - frozen builds have no __file__
        return
    if legacy.is_file() and legacy != SAVE_PATH:
        try:
            SAVE_PATH.write_text(legacy.read_text(encoding="utf-8"), encoding="utf-8")
        except Exception:  # pragma: no cover - best effort, never block startup
            pass


_migrate_legacy_saves()

RARITIES = {
    "Any rarity": None,
    "Common": "r:common",
    "Uncommon": "r:uncommon",
    "Rare": "r:rare",
    "Mythic": "r:mythic",
}

AGES = {
    "Any age": None,
    "New (2023+)": "year>=2023",
    "Old (pre-2003)": "year<=2002",
}

STYLE = """
QWidget#root { background: #131317; }
QGraphicsView#view { background: #131317; border: none; }

QTextEdit#info {
    background: #1b1b21;
    border: none;
    border-radius: 12px;
    padding: 12px 14px;
    selection-background-color: #7c3aed;
}
QScrollBar:vertical { width: 9px; background: transparent; margin: 4px 3px; }
QScrollBar::handle:vertical { background: #3a3a46; border-radius: 4px; min-height: 28px; }
QScrollBar::handle:vertical:hover { background: #4a4a58; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }

QLabel#caption { color: #8b8b97; font-size: 12px; }

QPushButton#nav {
    background: #23232b; color: #d8d8e0; border: none;
    border-radius: 9px; padding: 6px 13px; font-size: 15px;
}
QPushButton#nav:hover:enabled { background: #30303b; }
QPushButton#nav:disabled { color: #45454f; background: #1c1c23; }

QPushButton#link {
    background: transparent; color: #8b8b97; border: none;
    padding: 6px 3px; font-size: 12px;
}
QPushButton#link:hover { color: #cdccd6; }
QPushButton#link:checked { color: #b39df5; }

QPushButton#save {
    background: transparent; color: #cfc6ea;
    border: 1px solid #4a3d6b; border-radius: 9px; padding: 6px 16px; font-size: 13px;
}
QPushButton#save:hover { background: #241f33; border-color: #7c3aed; color: #efeaff; }

QPushButton#spiral { background: #7c3aed; border: none; border-radius: 12px; }
QPushButton#spiral:hover { background: #8b5cf6; }
QPushButton#spiral:pressed { background: #6d28d9; }

QFrame#filters { background: transparent; }
QComboBox {
    background: #1b1b21; color: #d8d8e0; border: 1px solid #2a2a33;
    border-radius: 8px; padding: 4px 8px; font-size: 12px;
}
QComboBox::drop-down { border: none; width: 18px; }
QComboBox QAbstractItemView {
    background: #1b1b21; color: #d8d8e0; border: 1px solid #2a2a33;
    selection-background-color: #7c3aed; outline: none;
}
QLineEdit#search {
    background: #1b1b21; color: #e6e6ee; border: 1px solid #2a2a33;
    border-radius: 8px; padding: 5px 9px; font-size: 12px;
    selection-background-color: #7c3aed;
}
QLineEdit#search:focus { border-color: #7c3aed; }

QCheckBox { color: #b7b7c2; font-size: 12px; spacing: 6px; }
QCheckBox::indicator {
    width: 15px; height: 15px; border-radius: 4px;
    border: 1px solid #3a3a46; background: #1b1b21;
}
QCheckBox::indicator:checked { background: #7c3aed; border-color: #7c3aed; }

QSplitter#infoSplit::handle:vertical {
    background: #2a2a33; height: 4px; border-radius: 2px; margin: 4px 130px;
}
QSplitter#infoSplit::handle:vertical:hover { background: #7c3aed; }

QMenu {
    background: #1b1b21; color: #d8d8e0; border: 1px solid #2a2a33;
    border-radius: 8px; padding: 4px; font-size: 13px;
}
QMenu::item { padding: 6px 18px; border-radius: 5px; }
QMenu::item:selected { background: #7c3aed; color: #ffffff; }

/* ---- saved-cards window ---- */
QDialog { background: #131317; }

QListWidget#savedList {
    background: #1b1b21; color: #d8d8e0; border: 1px solid #2a2a33;
    border-radius: 10px; padding: 4px; font-size: 13px; outline: none;
}
QListWidget#savedList::item { padding: 7px 9px; border-radius: 6px; }
QListWidget#savedList::item:hover { background: #23232b; }
QListWidget#savedList::item:selected { background: #7c3aed; color: #ffffff; }

QTextBrowser#savedDetail {
    background: #1b1b21; border: 1px solid #2a2a33; border-radius: 10px;
    padding: 14px 16px; selection-background-color: #7c3aed;
}

QMessageBox { background: #131317; }
QMessageBox QLabel { color: #d8d8e0; font-size: 13px; }
QMessageBox QPushButton {
    background: #23232b; color: #d8d8e0; border: none;
    border-radius: 8px; padding: 7px 16px; font-size: 13px; min-width: 74px;
}
QMessageBox QPushButton:hover { background: #30303b; }
"""


def make_spiral_icon(size=26, color="#ffffff") -> QPixmap:
    """A white Archimedean spiral on transparent — the purple comes from the button."""
    scale = 4
    s = size * scale
    pm = QPixmap(s, s)
    pm.fill(Qt.transparent)
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.Antialiasing, True)

    path = QPainterPath()
    cx = cy = s / 2
    max_r = s * 0.42
    turns = 2.6
    steps = 280
    for i in range(steps + 1):
        t = i / steps
        theta = t * turns * 2 * math.pi
        r = max_r * t
        x = cx + r * math.cos(theta)
        y = cy + r * math.sin(theta)
        if i == 0:
            path.moveTo(x, y)
        else:
            path.lineTo(x, y)

    pen = QPen(QColor(color), max(2.0, s * 0.058))
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.NoBrush)
    painter.drawPath(path)
    painter.end()

    pm.setDevicePixelRatio(scale)
    return pm


def make_app_icon(size=512) -> QPixmap:
    """The launcher icon: the same spiral, on the app's purple rounded tile."""
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.Antialiasing, True)

    tile = QPainterPath()
    # macOS-ish corner radius; Windows crops square icons far less, so this
    # reads correctly in both the Dock and the taskbar.
    tile.addRoundedRect(0, 0, size, size, size * 0.22, size * 0.22)
    painter.fillPath(tile, QColor("#7c3aed"))

    spiral = make_spiral_icon(size, color="#ffffff")
    spiral.setDevicePixelRatio(1.0)
    painter.drawPixmap(0, 0, spiral.scaled(
        size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation))
    painter.end()
    return pm


def format_price(prices: dict | None) -> str:
    """Pick the most relevant single price for a printing.

    Scryfall leaves "usd" null for foil-/etched-only printings (common for
    Secret Lair), so fall back through the other variants.
    """
    prices = prices or {}
    for key, fmt in (
        ("usd", "${}"),
        ("usd_foil", "${} foil"),
        ("usd_etched", "${} etched"),
        ("eur", "€{}"),
        ("eur_foil", "€{} foil"),
        ("tix", "{} tix"),
    ):
        val = prices.get(key)
        if val:
            return fmt.format(val)
    return ""


def normalize_card(data: dict) -> dict:
    """Flatten a Scryfall card into a face list the UI can page through."""
    faces = []
    for f in data.get("card_faces") or []:
        faces.append({
            "name": f.get("name", ""),
            "mana_cost": f.get("mana_cost", ""),
            "type_line": f.get("type_line", ""),
            "oracle_text": f.get("oracle_text", ""),
            "image_uri": (f.get("image_uris") or {}).get("normal"),
        })
    if not faces:
        faces = [{
            "name": data.get("name", ""),
            "mana_cost": data.get("mana_cost", ""),
            "type_line": data.get("type_line", ""),
            "oracle_text": data.get("oracle_text", ""),
            "image_uri": (data.get("image_uris") or {}).get("normal"),
        }]

    # Split / adventure / flip cards keep both halves on a single printed image.
    top_image = (data.get("image_uris") or {}).get("normal")
    for f in faces:
        if not f["image_uri"]:
            f["image_uri"] = top_image

    return {
        "id": data.get("id"),
        "name": data.get("name", ""),
        "set_name": data.get("set_name", ""),
        "scryfall_uri": data.get("scryfall_uri", ""),
        "price": format_price(data.get("prices")),
        "faces": faces,
        "multiface": len(faces) > 1,
    }


def face_html(face: dict) -> str:
    """Rich-text block for one card face: name, mana cost, type, rules text."""
    name = html.escape(face["name"] or "Unknown")
    cost = html.escape(face["mana_cost"] or "")
    type_line = html.escape(face["type_line"] or "")
    oracle = html.escape(face["oracle_text"] or "(no rules text)").replace("\n", "<br>")

    cost_html = (
        f'<span style="color:#b39df5; font-weight:500;">&nbsp;&nbsp;{cost}</span>'
        if cost else ""
    )
    type_html = (
        f'<div style="font-size:12px; color:#8b8b97; font-style:italic; '
        f'margin-top:2px;">{type_line}</div>' if type_line else ""
    )
    return (
        "<div>"
        f'<span style="font-size:17px; font-weight:600; color:#f2f2f6;">{name}</span>'
        f"{cost_html}"
        f"{type_html}"
        f'<div style="font-size:13px; color:#dcdce3; margin-top:9px;">{oracle}</div>'
        "</div>"
    )


def info_html(card: dict, face_index: int) -> str:
    """Info-panel HTML: the face being shown first, then the card's other faces."""
    current = card["faces"][face_index]
    parts = [face_html(current)]
    for i, face in enumerate(card["faces"]):
        if i == face_index:
            continue
        # A face with its own image is a physical side (face 0 is the front);
        # faces sharing one printed image (split/adventure/flip) are halves.
        if face["image_uri"] and face["image_uri"] != current["image_uri"]:
            label = "Front" if i == 0 else "Back"
        else:
            label = "Other half"
        parts.append(
            f'<div style="margin-top:16px; margin-bottom:4px; font-size:11px; '
            f'color:#8b8b97;">— {label} —</div>'
            + face_html(face)
        )
    return "".join(parts)


class SavedCardsDialog(QDialog):
    """Browse the saved-card list, reopen a card, export it, or prune it.

    Its own window rather than a panel in the main one: the main window lays
    out at a fixed design size and scales as a whole, which suits a single card
    but not a list you want to make bigger.
    """

    def __init__(self, parent, on_open):
        super().__init__(parent)
        self._on_open = on_open      # called with a record to reopen it
        self._records = []           # everything on disk
        self._shown = []             # what the filter currently leaves visible

        self.setWindowTitle("Saved cards")
        self.resize(820, 520)
        self.setMinimumSize(600, 380)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 16, 16, 16)
        outer.setSpacing(10)

        top = QHBoxLayout()
        top.setSpacing(8)
        self.filter_box = QLineEdit()
        self.filter_box.setObjectName("search")
        self.filter_box.setPlaceholderText("Filter by name, type or set…")
        self.filter_box.setClearButtonEnabled(True)
        self.filter_box.textChanged.connect(self._apply_filter)
        self.count = QLabel()
        self.count.setObjectName("caption")
        top.addWidget(self.filter_box, 1)
        top.addWidget(self.count)
        outer.addLayout(top)

        split = self.split = QSplitter(Qt.Horizontal)
        split.setObjectName("savedSplit")
        self.list = QListWidget()
        self.list.setObjectName("savedList")
        self.list.currentRowChanged.connect(self._show_detail)
        self.list.itemDoubleClicked.connect(lambda _item: self._open())
        self.detail = QTextBrowser()
        self.detail.setObjectName("savedDetail")
        self.detail.setOpenExternalLinks(True)
        split.addWidget(self.list)
        split.addWidget(self.detail)
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 4)
        split.setChildrenCollapsible(False)
        outer.addWidget(split, 1)
        self._split_sized = False

        row = QHBoxLayout()
        row.setSpacing(8)
        self.export_btn = self._button("Export…", self._export)
        self.remove_btn = self._button("Remove", self._remove)
        self.open_btn = self._button("Open in app", self._open, name="save")
        row.addWidget(self.export_btn)
        row.addWidget(self.remove_btn)
        row.addStretch(1)
        row.addWidget(self.open_btn)
        close = self._button("Close", self.accept)
        row.addWidget(close)
        outer.addLayout(row)

        self.reload()

    def showEvent(self, event):
        super().showEvent(event)
        # Sizes set before the first layout pass are discarded, which would
        # leave both panes at their size hint with dead space between them.
        if not self._split_sized:
            self._split_sized = True
            width = self.split.width()
            self.split.setSizes([int(width * 0.42), width - int(width * 0.42)])

    def _button(self, text: str, slot, name: str = "nav") -> QPushButton:
        btn = QPushButton(text)
        btn.setObjectName(name)
        btn.setCursor(Qt.PointingHandCursor)
        btn.clicked.connect(slot)
        return btn

    # ---- data ---------------------------------------------------------

    def reload(self):
        self._records = load_saved()
        self._apply_filter()

    def _apply_filter(self):
        needle = self.filter_box.text().strip().lower()
        if needle:
            self._shown = [
                r for r in self._records
                if needle in " ".join(str(r.get(k, "")) for k in
                                      ("name", "type_line", "set_name")).lower()
            ]
        else:
            self._shown = list(self._records)

        self.list.clear()
        for record in self._shown:
            label = record.get("name") or "(unnamed)"
            cost = record.get("mana_cost") or ""
            self.list.addItem(QListWidgetItem(f"{label}    {cost}".rstrip()))

        total = len(self._records)
        if needle:
            self.count.setText(f"{len(self._shown)} of {total}")
        else:
            self.count.setText(f"{total} card{'' if total == 1 else 's'}")

        self.export_btn.setText(
            f"Export {len(self._shown)}…" if self._shown else "Export…")

        if self._shown:
            self.list.setCurrentRow(0)
        else:
            self._show_detail(-1)
        self._update_buttons()

    def _selected(self):
        row = self.list.currentRow()
        if 0 <= row < len(self._shown):
            return self._shown[row]
        return None

    def _update_buttons(self):
        has = self._selected() is not None
        self.open_btn.setEnabled(has)
        self.remove_btn.setEnabled(has)
        self.export_btn.setEnabled(bool(self._shown))

    # ---- detail pane --------------------------------------------------

    def _show_detail(self, _row: int):
        record = self._selected()
        self._update_buttons()
        if not record:
            if self._records:
                msg = "Nothing matches that filter."
            else:
                msg = ("No saved cards yet.<br><br>"
                       "Draw a card and press <b>Save</b> to keep it.")
            self.detail.setHtml(
                f"<div style='color:#8b8b97;font-size:13px'>{msg}</div>")
            return

        def esc(key):
            return html.escape(str(record.get(key, "") or ""))

        oracle = esc("oracle_text").replace("\n", "<br>")
        saved_at = esc("saved_at").replace("T", " ").replace("+00:00", " UTC")
        link = esc("scryfall_uri")

        parts = [
            "<div style='font-size:16px;color:#e6e6ee'><b>",
            esc("name"), "</b></div>",
        ]
        if record.get("mana_cost"):
            parts += ["<div style='color:#cfc6ea;font-size:13px'>",
                      esc("mana_cost"), "</div>"]
        parts += [
            "<div style='color:#8b8b97;font-size:12px;margin-top:4px'>",
            esc("type_line"), "</div>",
            "<div style='color:#8b8b97;font-size:12px'>", esc("set_name"), "</div>",
        ]
        if oracle:
            parts += ["<div style='color:#d8d8e0;font-size:13px;margin-top:10px'>",
                      oracle, "</div>"]
        parts += ["<div style='color:#5f5f6b;font-size:11px;margin-top:12px'>Saved ",
                  saved_at, "</div>"]
        if link:
            parts += ["<div style='font-size:12px;margin-top:6px'>",
                      f"<a style='color:#8b5cf6' href='{link}'>View on Scryfall</a>",
                      "</div>"]
        self.detail.setHtml("".join(parts))

    # ---- actions ------------------------------------------------------

    def _open(self):
        record = self._selected()
        if record:
            self._on_open(record)
            self.accept()

    def _remove(self):
        record = self._selected()
        if not record:
            return
        name = record.get("name") or "this card"
        confirm = QMessageBox(self)
        confirm.setWindowTitle("Remove saved card")
        confirm.setText(f"Remove {name} from your saved cards?")
        confirm.setInformativeText("This only changes your saved list.")
        confirm.setStandardButtons(QMessageBox.Cancel | QMessageBox.Yes)
        confirm.setDefaultButton(QMessageBox.Cancel)
        if confirm.exec() != QMessageBox.Yes:
            return

        # Match on identity, not list position: the visible rows are filtered.
        cid = record.get("scryfall_id")
        if cid:
            kept = [r for r in self._records if r.get("scryfall_id") != cid]
        else:
            kept = [r for r in self._records if r is not record]

        if not write_saved(kept):
            QMessageBox.warning(self, "Couldn't save",
                                f"Nothing was changed — {SAVE_PATH} isn't writable.")
            return
        row = self.list.currentRow()
        self._records = kept
        self._apply_filter()
        # Keep the selection near where it was rather than jumping to the top.
        if self._shown:
            self.list.setCurrentRow(min(row, len(self._shown) - 1))

    def _export(self):
        if not self._shown:
            return
        default = str(Path.home() / "saved_cards.csv")
        path, chosen = QFileDialog.getSaveFileName(
            self, "Export saved cards", default,
            "Spreadsheet (*.csv);;JSON (*.json)")
        if not path:
            return
        target = Path(path)
        if not target.suffix:
            target = target.with_suffix(".json" if "json" in chosen else ".csv")
        try:
            export_records(self._shown, target)
        except Exception as exc:  # noqa: BLE001 - surface any write failure
            QMessageBox.warning(self, "Couldn't export", str(exc))
            return
        QMessageBox.information(
            self, "Exported",
            f"Wrote {len(self._shown)} card"
            f"{'' if len(self._shown) == 1 else 's'} to\n{target}")


class Bridge(QObject):
    """Carries results from background download threads to the GUI thread."""
    card_ready = Signal(int, object, object)          # rid, card, image bytes
    face_ready = Signal(int, object, int, object)     # rid, entry, face_index, bytes
    error = Signal(int, str)


class MagicCardWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setObjectName("root")
        self.setWindowTitle("Magic Card")
        self.setMinimumSize(340, 560)
        self.resize(DESIGN_W, DESIGN_H)

        self._req_id = 0
        self._history: list[dict] = []
        self._index = -1

        self.bridge = Bridge()
        self.bridge.card_ready.connect(self._on_card_ready)
        self.bridge.face_ready.connect(self._on_face_ready)
        self.bridge.error.connect(self._on_error)

        self._build_ui()
        self._update_buttons()
        self.fetch()

    # ---- layout --------------------------------------------------------

    def _build_ui(self):
        # Everything lives inside a fixed-size "content" widget; the window then
        # scales this content uniformly (see _fit), so resizing zooms the whole
        # UI at once rather than reflowing the layout.
        self.content = QWidget()
        self.content.setObjectName("root")
        self.content.setFixedSize(DESIGN_W, DESIGN_H)

        root = QVBoxLayout(self.content)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(0)

        splitter = QSplitter(Qt.Vertical)
        splitter.setObjectName("infoSplit")
        splitter.setHandleWidth(10)
        splitter.setChildrenCollapsible(False)

        # Info panel: fixed default height, scrollable, resizable via the sash.
        self.info = QTextEdit()
        self.info.setObjectName("info")
        self.info.setReadOnly(True)
        self.info.setFrameShape(QFrame.NoFrame)
        self.info.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.info.setMinimumHeight(64)
        self._render_html(
            '<div style="color:#8b8b97; font-style:italic;">'
            "Draw a card to see its details here.</div>"
        )
        splitter.addWidget(self.info)

        # Bottom: card, caption, (collapsible) filters, control bar.
        bottom = QWidget()
        bl = QVBoxLayout(bottom)
        bl.setContentsMargins(0, 12, 0, 0)
        bl.setSpacing(10)

        self.card = QLabel()
        self.card.setFixedSize(CARD_W, CARD_H)
        self.card.setAlignment(Qt.AlignCenter)
        self.card.installEventFilter(self)  # click-to-flip, see eventFilter
        self.card.setContextMenuPolicy(Qt.CustomContextMenu)
        self.card.customContextMenuRequested.connect(self._card_menu)
        bl.addWidget(self.card, alignment=Qt.AlignHCenter)

        self.caption = QLabel("Loading…")
        self.caption.setObjectName("caption")
        self.caption.setAlignment(Qt.AlignHCenter)
        self.caption.setWordWrap(True)
        bl.addWidget(self.caption)

        self.filters = self._build_filters()
        self.filters.setVisible(False)
        bl.addWidget(self.filters)

        bl.addLayout(self._build_controls())
        bl.addStretch(1)

        splitter.addWidget(bottom)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([150, 560])
        root.addWidget(splitter)

        # Host the fixed-size content in a graphics view that scales it to fill
        # the window, preserving aspect ratio (letterboxed if the window's ratio
        # differs). This is what turns a window resize into a uniform zoom.
        self.scene = QGraphicsScene(self)
        self.scene.setBackgroundBrush(QColor("#131317"))
        self.scene.setSceneRect(0, 0, DESIGN_W, DESIGN_H)
        self.proxy = self.scene.addWidget(self.content)

        self.view = QGraphicsView(self.scene, self)
        self.view.setObjectName("view")
        self.view.setFrameShape(QFrame.NoFrame)
        self.view.setAlignment(Qt.AlignCenter)
        self.view.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.view.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.view.setRenderHints(
            QPainter.Antialiasing
            | QPainter.SmoothPixmapTransform
            | QPainter.TextAntialiasing
        )

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(self.view)

        # Shortcuts (bound to the window, so they work regardless of inner focus).
        # These single-key ones would otherwise eat keystrokes meant for the
        # search box, so they're suspended while it has focus (see eventFilter).
        self._typing_shortcuts = [
            QShortcut(QKeySequence(Qt.Key_Left), self, activated=self.go_back),
            QShortcut(QKeySequence(Qt.Key_Right), self, activated=self.go_forward),
            QShortcut(QKeySequence("f"), self, activated=self.flip),
        ]
        QShortcut(QKeySequence("Ctrl+S"), self, activated=self.save_current)
        QShortcut(QKeySequence("Ctrl+F"), self, activated=self.focus_search)
        QShortcut(QKeySequence("Ctrl+L"), self, activated=self.open_saved)

    # ---- window scaling ------------------------------------------------

    def showEvent(self, event):
        super().showEvent(event)
        self._fit()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit()

    def _fit(self):
        # Scale the whole content up/down to the current window size.
        if getattr(self, "view", None) is not None:
            self.view.fitInView(self.scene.sceneRect(), Qt.KeepAspectRatio)

    def _build_filters(self) -> QFrame:
        frame = QFrame()
        frame.setObjectName("filters")
        col = QVBoxLayout(frame)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(6)

        # Free-form Scryfall query, ANDed with the dropdowns below it.
        self.search = QLineEdit()
        self.search.setObjectName("search")
        self.search.setPlaceholderText("Scryfall query — e.g. m={1}{B}")
        self.search.setClearButtonEnabled(True)
        self.search.setToolTip(
            "Scryfall search syntax, combined with the filters below.\n"
            "Press Enter to draw a card matching it."
        )
        self.search.returnPressed.connect(self.fetch)
        self.search.installEventFilter(self)  # shortcut suspension, see eventFilter
        col.addWidget(self.search)

        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        col.addLayout(row)

        self.rarity = QComboBox()
        self.rarity.addItems(list(RARITIES))
        self.rarity.currentIndexChanged.connect(lambda _i: self.fetch())
        row.addWidget(self.rarity)

        self.age = QComboBox()
        self.age.addItems(list(AGES))
        self.age.currentIndexChanged.connect(lambda _i: self.fetch())
        row.addWidget(self.age)

        self.secret_lair = QCheckBox("Secret Lair")
        self.secret_lair.stateChanged.connect(lambda _s: self.fetch())
        row.addWidget(self.secret_lair)
        row.addStretch(1)
        return frame

    def _build_controls(self) -> QHBoxLayout:
        bar = QHBoxLayout()
        bar.setContentsMargins(0, 0, 0, 0)
        # 4, not 6: seven buttons have to fit the fixed design width, and at 6
        # the Save label gets compressed until it clips.
        bar.setSpacing(4)

        self.back_btn = self._nav_button("‹", self.go_back)
        self.fwd_btn = self._nav_button("›", self.go_forward)
        self.flip_btn = self._nav_button("⤺", self.flip)
        self.flip_btn.setToolTip("Flip (double-faced cards)")
        bar.addWidget(self.back_btn)
        bar.addWidget(self.fwd_btn)
        bar.addWidget(self.flip_btn)
        bar.addStretch(1)

        self.saved_btn = QPushButton("Saved")
        self.saved_btn.setObjectName("link")
        self.saved_btn.setCursor(Qt.PointingHandCursor)
        self.saved_btn.setToolTip("View, export and remove saved cards (Ctrl+L)")
        self.saved_btn.clicked.connect(self.open_saved)
        bar.addWidget(self.saved_btn)

        self.filters_btn = QPushButton("Filters")
        self.filters_btn.setObjectName("link")
        self.filters_btn.setCheckable(True)
        self.filters_btn.setCursor(Qt.PointingHandCursor)
        self.filters_btn.toggled.connect(self._toggle_filters)
        bar.addWidget(self.filters_btn)

        self.new_btn = QPushButton()
        self.new_btn.setObjectName("spiral")
        self.new_btn.setIcon(QIcon(make_spiral_icon(26)))
        self.new_btn.setIconSize(QSize(26, 26))
        self.new_btn.setFixedSize(46, 46)
        self.new_btn.setCursor(Qt.PointingHandCursor)
        self.new_btn.setToolTip("New card")
        self.new_btn.clicked.connect(self.fetch)
        bar.addWidget(self.new_btn)

        self.save_btn = QPushButton("Save")
        self.save_btn.setObjectName("save")
        self.save_btn.setCursor(Qt.PointingHandCursor)
        self.save_btn.setToolTip("Keep this card (Ctrl+S)")
        self.save_btn.clicked.connect(self.save_current)
        bar.addWidget(self.save_btn)
        return bar

    def _nav_button(self, text: str, slot) -> QPushButton:
        btn = QPushButton(text)
        btn.setObjectName("nav")
        btn.setCursor(Qt.PointingHandCursor)
        btn.clicked.connect(slot)
        return btn

    def _toggle_filters(self, shown: bool):
        self.filters.setVisible(shown)
        if shown:
            self.search.setFocus(Qt.OtherFocusReason)

    def focus_search(self):
        """Ctrl+F — reveal the filter panel and put the caret in the query box."""
        self.filters_btn.setChecked(True)  # triggers _toggle_filters
        self.search.setFocus(Qt.OtherFocusReason)
        self.search.selectAll()

    # ---- query / fetch -------------------------------------------------

    def build_query(self) -> str:
        # The typed query goes first; Scryfall ANDs whitespace-separated terms,
        # so parenthesize it to keep any top-level OR from swallowing the filters.
        typed = self.search.text().strip()
        if typed and " or " in f" {typed.lower()} ":
            typed = f"({typed})"
        parts = [
            typed or None,
            RARITIES[self.rarity.currentText()],
            AGES[self.age.currentText()],
            "e:sld" if self.secret_lair.isChecked() else None,
        ]
        return " ".join(p for p in parts if p)

    def fetch(self):
        self._req_id += 1
        rid = self._req_id
        self.caption.setText("Drawing a card…")
        query = self.build_query()
        threading.Thread(
            target=self._fetch_worker, args=(rid, query), daemon=True,
        ).start()

    def _fetch_worker(self, rid: int, query: str):
        try:
            params = {"q": query} if query else {}
            resp = requests.get(API_URL, params=params, headers=HEADERS, timeout=15)
            if resp.status_code == 404:
                raise LookupError("No cards match those filters")
            if resp.status_code == 400:
                # Malformed search syntax — Scryfall explains what it choked on.
                detail = ""
                try:
                    detail = (resp.json() or {}).get("details", "")
                except ValueError:
                    pass
                raise LookupError(detail or "Invalid search query")
            resp.raise_for_status()
            card = normalize_card(resp.json())
            uri = card["faces"][0]["image_uri"]
            if not uri:
                raise LookupError("Card has no image — try again")
            img = requests.get(uri, headers=HEADERS, timeout=15).content
            self.bridge.card_ready.emit(rid, card, img)
        except LookupError as exc:
            self.bridge.error.emit(rid, str(exc))
        except Exception:
            self.bridge.error.emit(rid, "Couldn't reach Scryfall")

    def _on_card_ready(self, rid: int, card: dict, img: bytes):
        if rid != self._req_id:
            return
        pm = self._pixmap_from_bytes(img)
        # A new draw drops any "forward" history from earlier back-navigation.
        del self._history[self._index + 1:]
        entry = {"card": card, "face_index": 0, "pixmaps": {0: pm}}
        self._history.append(entry)
        self._index = len(self._history) - 1
        self._show_entry(entry)

    # ---- history / flip navigation ------------------------------------

    def _current_entry(self):
        if 0 <= self._index < len(self._history):
            return self._history[self._index]
        return None

    def go_back(self):
        if self._index > 0:
            self._index -= 1
            self._req_id += 1  # invalidate any in-flight image load
            self._show_entry(self._current_entry())

    def go_forward(self):
        if self._index < len(self._history) - 1:
            self._index += 1
            self._req_id += 1
            self._show_entry(self._current_entry())

    def flip(self):
        entry = self._current_entry()
        if not entry or not entry["card"]["multiface"]:
            return
        n = len(entry["card"]["faces"])
        entry["face_index"] = (entry["face_index"] + 1) % n
        self._req_id += 1
        self._show_entry(entry)

    def eventFilter(self, obj, event):
        # Arrow keys and "f" are window shortcuts, which take priority over the
        # focused widget — turn them off while the search box is being typed in.
        if (
            obj is getattr(self, "search", None)  # may not exist during _build_ui
            and event.type() in (QEvent.FocusIn, QEvent.FocusOut)
        ):
            for sc in self._typing_shortcuts:
                sc.setEnabled(event.type() == QEvent.FocusOut)

        # Clicking the card image flips multi-faced cards.
        if (
            obj is self.card
            and event.type() == QEvent.MouseButtonPress
            and event.button() == Qt.LeftButton
        ):
            entry = self._current_entry()
            if entry and entry["card"]["multiface"]:
                self.flip()
                return True
        return super().eventFilter(obj, event)

    # ---- copying -------------------------------------------------------

    def _card_menu(self, _pos):
        """Right-click menu on the card image: copy the picture or its URL."""
        entry = self._current_entry()
        pm = entry["pixmaps"].get(entry["face_index"]) if entry else None
        if pm is None:
            return

        menu = QMenu(self)
        copy_img = menu.addAction("Copy Image")
        copy_url = menu.addAction("Copy Image URL")
        copy_url.setEnabled(
            bool(entry["card"]["faces"][entry["face_index"]]["image_uri"])
        )
        # The UI is embedded in a graphics scene, so widget coordinates don't map
        # to the screen — place the menu at the actual cursor instead.
        chosen = menu.exec(QCursor.pos())
        if chosen is copy_img:
            self._copy_image(pm)
        elif chosen is copy_url:
            self._copy_image_url(entry)

    def _copy_image(self, pm: QPixmap):
        # Drop the logical-size trick from _pixmap_from_bytes so the clipboard
        # gets the full-resolution image rather than a CARD_W-sized one.
        full = QPixmap(pm)
        full.setDevicePixelRatio(1.0)
        QApplication.clipboard().setPixmap(full)
        self.caption.setText("Image copied to clipboard")

    def _copy_image_url(self, entry: dict):
        uri = entry["card"]["faces"][entry["face_index"]]["image_uri"]
        if not uri:
            return
        QApplication.clipboard().setText(uri)
        self.caption.setText("Image URL copied to clipboard")

    # ---- display -------------------------------------------------------

    def _show_entry(self, entry: dict):
        card = entry["card"]
        fi = entry["face_index"]
        face = card["faces"][fi]
        self._render_html(info_html(card, fi))
        self._update_buttons()

        pm = entry["pixmaps"].get(fi)
        if pm is None:
            # Reuse an already-loaded face that shares this image (split cards).
            uri = face["image_uri"]
            for j, other in enumerate(card["faces"]):
                if j in entry["pixmaps"] and other["image_uri"] == uri:
                    pm = entry["pixmaps"][j]
                    entry["pixmaps"][fi] = pm
                    break

        if pm is not None:
            self._set_image(pm)
            self._update_caption(entry)
        else:
            self._req_id += 1
            rid = self._req_id
            self.caption.setText("Loading…")
            threading.Thread(
                target=self._face_worker,
                args=(rid, entry, fi, face["image_uri"]),
                daemon=True,
            ).start()

    def _face_worker(self, rid: int, entry: dict, fi: int, uri: str):
        try:
            img = requests.get(uri, headers=HEADERS, timeout=15).content
        except Exception:
            self.bridge.error.emit(rid, "Couldn't load image")
            return
        self.bridge.face_ready.emit(rid, entry, fi, img)

    def _on_face_ready(self, rid: int, entry: dict, fi: int, img: bytes):
        if rid != self._req_id:
            return
        pm = self._pixmap_from_bytes(img)
        entry["pixmaps"][fi] = pm
        self._set_image(pm)
        self._update_caption(entry)

    def _pixmap_from_bytes(self, data: bytes):
        src = QPixmap()
        if not src.loadFromData(data):
            return None
        # Keep the image at native resolution but report a logical width of
        # CARD_W, so it lays out at the design size yet retains real pixels to
        # stay sharp when the whole UI is scaled up.
        if src.width():
            src.setDevicePixelRatio(src.width() / CARD_W)
        return src

    def _set_image(self, pm):
        if pm is not None:
            self.card.setPixmap(pm)

    def _render_html(self, body: str):
        self.info.setHtml(body)
        self.info.verticalScrollBar().setValue(0)

    def _update_caption(self, entry: dict):
        card = entry["card"]
        face = card["faces"][entry["face_index"]]
        label = face["name"] or card["name"] or "Unknown"
        parts = [p for p in (label, card["set_name"], card["price"]) if p]
        pos = f"{self._index + 1}/{len(self._history)}"
        self.caption.setText("   ·   ".join(parts) + f"     [{pos}]")

    def _update_buttons(self):
        self.back_btn.setEnabled(self._index > 0)
        self.fwd_btn.setEnabled(self._index < len(self._history) - 1)
        entry = self._current_entry()
        multiface = bool(entry and entry["card"]["multiface"])
        self.flip_btn.setEnabled(multiface)
        self.card.setCursor(Qt.PointingHandCursor if multiface else Qt.ArrowCursor)
        self.card.setToolTip(
            "Click to flip · right-click to copy" if multiface
            else "Right-click to copy"
        )

    def _on_error(self, rid: int, message: str):
        if rid != self._req_id:
            return
        self.caption.setText(message)

    # ---- saving --------------------------------------------------------

    def _card_record(self, card: dict) -> dict:
        def joined(field: str) -> str:
            return " // ".join(f[field] for f in card["faces"] if f.get(field))

        oracle = "\n//\n".join(
            f["oracle_text"] for f in card["faces"] if f.get("oracle_text")
        )
        return {
            "name": card["name"],
            "set_name": card["set_name"],
            "mana_cost": joined("mana_cost"),
            "type_line": joined("type_line"),
            "oracle_text": oracle,
            "scryfall_id": card["id"],
            "scryfall_uri": card["scryfall_uri"],
            "saved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }

    def save_current(self):
        entry = self._current_entry()
        if not entry:
            self.caption.setText("Nothing to save yet")
            return
        card = entry["card"]
        existing = load_saved()

        if any(r.get("scryfall_id") == card["id"] for r in existing):
            self.caption.setText(f"Already saved · {card['name']}")
            return

        existing.append(self._card_record(card))
        if not write_saved(existing):
            self.caption.setText("Couldn't write saved_cards.json")
            return
        self.caption.setText(f"Saved · {card['name']}  ({len(existing)} in list)")

    # ---- saved-card collection ----------------------------------------

    def open_saved(self):
        SavedCardsDialog(self, self.show_saved_card).exec()

    def show_saved_card(self, record: dict):
        """Reopen a saved card in the main view, by its Scryfall id."""
        cid = record.get("scryfall_id")
        if not cid:
            self.caption.setText("That saved card has no Scryfall id")
            return
        self._req_id += 1
        rid = self._req_id
        self.caption.setText(f"Loading {record.get('name') or 'card'}…")
        threading.Thread(
            target=self._saved_card_worker, args=(rid, cid), daemon=True,
        ).start()

    def _saved_card_worker(self, rid: int, cid: str):
        try:
            resp = requests.get(CARD_URL + cid, headers=HEADERS, timeout=15)
            if resp.status_code == 404:
                raise LookupError("Scryfall no longer has that card")
            resp.raise_for_status()
            card = normalize_card(resp.json())
            uri = card["faces"][0]["image_uri"]
            if not uri:
                raise LookupError("Card has no image")
            img = requests.get(uri, headers=HEADERS, timeout=15).content
            self.bridge.card_ready.emit(rid, card, img)
        except LookupError as exc:
            self.bridge.error.emit(rid, str(exc))
        except Exception:
            self.bridge.error.emit(rid, "Couldn't reach Scryfall")


def selftest() -> int:
    """Prove a packaged build actually works, then exit.

    Run by CI against the built binary before a release is published, and
    useful for diagnosing an install that misbehaves on someone's machine:

        "Magic Card Explorer.app/Contents/MacOS/Magic Card Explorer" --selftest

    Checks the things that break when an app is frozen: bundled TLS
    certificates, the image codecs the card art needs, and a writable data
    directory outside the read-only app bundle.
    """
    app = QApplication(sys.argv)  # noqa: F841 - QPixmap needs an application
    failures = []

    def check(label, fn):
        try:
            detail = fn()
        except Exception as exc:  # noqa: BLE001 - report anything that breaks
            failures.append(label)
            print(f"FAIL  {label}: {type(exc).__name__}: {exc}")
        else:
            print(f"ok    {label}" + (f" ({detail})" if detail else ""))

    state = {}

    def fetch_card():
        # Exercises the bundled certificate store over real TLS.
        resp = requests.get(API_URL, headers=HEADERS, timeout=30)
        resp.raise_for_status()
        state["card"] = resp.json()
        return state["card"]["name"]

    def fetch_image():
        card = state["card"]
        faces = card.get("card_faces") or [card]
        url = None
        for face in faces:
            url = (face.get("image_uris") or {}).get("normal")
            if url:
                break
        if not url:
            url = (card.get("image_uris") or {}).get("normal")
        if not url:
            return "no image for this printing; skipped"
        data = requests.get(url, headers=HEADERS, timeout=30).content
        pm = QPixmap()
        if not pm.loadFromData(data):
            raise RuntimeError("Qt could not decode the card image")
        return f"{pm.width()}x{pm.height()}"

    def write_save_dir():
        probe = SAVE_PATH.with_name(".write-probe")
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        return str(SAVE_PATH.parent)

    def render_icon():
        pm = make_app_icon(64)
        if pm.isNull():
            raise RuntimeError("icon render produced a null pixmap")
        return None

    def export_formats():
        # A temporary directory, so a selftest never touches a real collection.
        sample = [{
            "name": "Test Card", "mana_cost": "{1}{U}", "type_line": "Instant",
            "set_name": "Testing", "oracle_text": "Draw a card.\nThen draw again.",
            "scryfall_uri": "https://scryfall.com/", "saved_at": "2026-01-01T00:00:00+00:00",
        }]
        with tempfile.TemporaryDirectory() as tmp:
            as_csv, as_json = Path(tmp) / "s.csv", Path(tmp) / "s.json"
            export_records(sample, as_csv)
            export_records(sample, as_json)
            rows = list(csv.reader(as_csv.read_text(encoding="utf-8-sig").splitlines()))
            if len(rows) != 2 or rows[0][0] != "Name" or rows[1][0] != "Test Card":
                raise RuntimeError("CSV export did not round-trip")
            if json.loads(as_json.read_text(encoding="utf-8")) != sample:
                raise RuntimeError("JSON export did not round-trip")
        return "csv + json"

    def read_collection():
        records = load_saved()
        return f"{len(records)} card{'' if len(records) == 1 else 's'} on file"

    check("scryfall api over TLS", fetch_card)
    check("card image decode", fetch_image)
    check("writable data directory", write_save_dir)
    check("saved-card list readable", read_collection)
    check("export to csv / json", export_formats)
    check("icon rendering", render_icon)

    if failures:
        print(f"\nSELFTEST FAILED ({len(failures)}): {', '.join(failures)}")
        return 1
    print("\nSELFTEST PASSED")
    return 0


def main():
    if "--selftest" in sys.argv[1:]:
        sys.exit(selftest())

    app = QApplication(sys.argv)
    # Names the app in the macOS menu bar / Dock and the Windows taskbar.
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)
    app.setOrganizationName(APP_NAME)
    app.setWindowIcon(QIcon(make_app_icon(512)))
    app.setStyleSheet(STYLE)  # app-level so it reaches the scene-embedded UI
    window = MagicCardWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
