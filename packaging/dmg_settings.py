"""Layout for the installer window, consumed by `dmgbuild`.

dmgbuild writes the window's .DS_Store itself instead of remote-controlling
Finder, so the drag-to-install layout survives being built on a headless CI
runner — which AppleScript does not.
"""

import os
from pathlib import Path

# dmgbuild exec()s this file, so there is no __file__ to key off; the build
# script exports REPO_DIR, and cwd is the fallback for a hand-run dmgbuild.
REPO = Path(os.environ.get("REPO_DIR", ".")).resolve()

application = os.environ["APP_BUNDLE"]
appname = os.path.basename(application)

# --- contents ------------------------------------------------------------
files = [application]
symlinks = {"Applications": "/Applications"}

# --- window --------------------------------------------------------------
# Geometry must match W/H in make_dmg_background.py, or the artwork will not
# line up with the icons.
background = str(REPO / "packaging" / "dmg" / "background.tiff")
window_rect = ((200, 140), (900, 560))
default_view = "icon-view"
show_status_bar = False
show_tab_view = False
show_toolbar = False
show_pathbar = False
show_sidebar = False
arrange_by = None
grid_offset = (0, 0)
label_pos = "bottom"
text_size = 13
icon_size = 128
icon_locations = {
    appname: (250, 250),
    "Applications": (650, 250),
}

# --- image ---------------------------------------------------------------
format = "UDZO"
compression_level = 9
size = None
badge_icon = str(REPO / "packaging" / "icons" / "icon.icns")
