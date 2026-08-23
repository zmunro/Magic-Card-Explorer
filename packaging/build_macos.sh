#!/usr/bin/env bash
# Build the macOS download: a self-contained .app inside a drag-to-install .dmg.
#
#   ./packaging/build_macos.sh
#
# Output: dist/Magic-Card-Explorer-<version>-macOS-<arch>.dmg
#
# Needs only uv on the machine; everything else is fetched into a throwaway
# environment. The app is ad-hoc signed (PyInstaller does this automatically,
# and Apple Silicon refuses to run a binary with no signature at all) but it is
# NOT notarized, because that requires a paid Apple Developer account. See
# README.md for what that means for the person installing it.
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO"

APP_NAME="Magic Card Explorer"
# Deliberately NOT the same as APP_NAME. macOS 14+ App Management protection
# treats /Volumes/<X>/<X>.app as a canonical installed app and denies writes
# there ("Operation not permitted") unless the calling process holds the App
# Management TCC grant, which breaks the build on a developer Mac. Naming the
# volume differently sidesteps it — and "Install …" is what the window says.
VOL_NAME="Install Magic Card Explorer"
VERSION="${APP_VERSION:-$(tr -d '[:space:]' < VERSION)}"
# "Apple-Silicon"/"Intel" rather than arm64/x86_64 — the download page and the
# release notes are read by people who have never heard of either.
case "$(uname -m)" in
  arm64) ARCH_LABEL="Apple-Silicon" ;;
  *)     ARCH_LABEL="Intel" ;;
esac
# Deliberately no version in the name: it keeps
# /releases/latest/download/<name> working forever, so the README and the
# download page never need touching after a release.
DMG="dist/Magic-Card-Explorer-macOS-${ARCH_LABEL}.dmg"

say() { printf '\033[1;35m==>\033[0m %s\n' "$*"; }

say "Rendering icons and installer artwork"
uv run packaging/make_icons.py
uv run packaging/make_dmg_background.py

say "Freezing the app with PyInstaller (version ${VERSION})"
rm -rf "dist/${APP_NAME}.app" build/magic_card
APP_VERSION="$VERSION" uv run --with pyinstaller --with pyside6-essentials \
  --with requests pyinstaller packaging/magic_card.spec \
  --noconfirm --distpath dist --workpath build >/dev/null

test -d "dist/${APP_NAME}.app" || { echo "PyInstaller produced no .app"; exit 1; }

say "Checking the code signature"
# PyInstaller ad-hoc signs the bundle; Apple Silicon refuses to launch a binary
# with no valid signature at all, so a failure here must stop the build rather
# than ship something that cannot open. (--deep is what matters for the nested
# Qt frameworks; a bare --strict trips over PyInstaller's framework layout.)
codesign --verify --deep --strict "dist/${APP_NAME}.app" ||
  { echo "code signature is invalid - the app would not launch"; exit 1; }
echo "  ad-hoc signature valid"

say "Smoke-testing the frozen app"
# A clean environment, so this fails if the bundle secretly depends on
# something that happens to be installed on the build machine.
env -i HOME="$HOME" PATH=/usr/bin:/bin \
  "dist/${APP_NAME}.app/Contents/MacOS/${APP_NAME}" --selftest

say "Building the disk image"
rm -f "$DMG"
mkdir -p dist

# dmgbuild lays out the window by writing the .DS_Store directly, so the
# drag-to-install view survives a headless build (AppleScript/Finder does not).
APP_BUNDLE="$REPO/dist/${APP_NAME}.app" REPO_DIR="$REPO" uv run --with dmgbuild \
  dmgbuild -s packaging/dmg_settings.py "$VOL_NAME" "$DMG" >/dev/null

test -f "$DMG" || { echo "dmgbuild produced no .dmg"; exit 1; }

say "Verifying the disk image"
hdiutil verify "$DMG" >/dev/null
MOUNT="$(hdiutil attach -readonly -noverify -noautoopen "$DMG" |
  grep -Eo '/Volumes/.*$' | head -1)"
test -d "$MOUNT/${APP_NAME}.app" || { echo "app missing from .dmg"; exit 1; }
test -L "$MOUNT/Applications" || { echo "Applications shortcut missing"; exit 1; }
# dmgbuild stores the artwork as a hidden file at the volume root.
test -f "$MOUNT/.background.tiff" || { echo "background missing"; exit 1; }
test -f "$MOUNT/.DS_Store" || { echo "window layout missing"; exit 1; }
for _ in 1 2 3 4 5; do
  hdiutil detach "$MOUNT" >/dev/null 2>&1 && break || sleep 2
done

say "Done: $DMG ($(du -h "$DMG" | cut -f1))"
