"""Package Salati for Linux (AppImage and deb) or macOS (dmg). Run inside the build environment."""
import argparse
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image

from release_config import VERSION

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"
DESKTOP = """[Desktop Entry]
Type=Application
Name=Salati
Name[ar]=صلاتي
Comment=Prayer times and reminders
Comment[ar]=مواقيت الصلاة والتنبيهات
Exec={exec}
Icon=salati
Terminal=false
Categories=Utility;Clock;
StartupWMClass=Salati
"""


def run(*command, **options):
    print("+", *map(str, command), flush=True)
    subprocess.run([str(c) for c in command], check=True, **options)


def icon(size):
    with Image.open(ROOT / "Salati-logo.png") as source:
        return source.convert("RGBA").resize((size, size), Image.Resampling.LANCZOS)


def freeze():
    run(sys.executable, "-m", "PyInstaller", "--noconfirm", "--workpath", "build/standalone", "SalatiUnix.spec", cwd=ROOT)


def linux(appimagetool, runtime):
    freeze()
    built = DIST / "Salati"
    if appimagetool:
        tree = DIST / "Salati.AppDir"
        shutil.rmtree(tree, ignore_errors=True)
        shutil.copytree(built, tree / "app", symlinks=True)
        start = tree / "AppRun"
        start.write_text('#!/bin/sh\nexec "$(dirname "$(readlink -f "$0")")/app/Salati" "$@"\n')
        start.chmod(0o755)
        (tree / "salati.desktop").write_text(DESKTOP.format(exec="Salati"), encoding="utf-8")
        icon(256).save(tree / "salati.png")
        target = DIST / "Salati-Linux-x86_64.AppImage"
        run(appimagetool, *(["--runtime-file", runtime] if runtime else []), "--no-appstream", tree, target,
            env={**os.environ, "ARCH": "x86_64", "APPIMAGE_EXTRACT_AND_RUN": "1"})
        target.chmod(0o755)
    tree = DIST / "deb"
    shutil.rmtree(tree, ignore_errors=True)
    shutil.copytree(built, tree / "opt/salati", symlinks=True)
    for folder in ("DEBIAN", "usr/bin", "usr/share/applications", "usr/share/icons/hicolor/256x256/apps"):
        (tree / folder).mkdir(parents=True)
    (tree / "usr/bin/salati").symlink_to("/opt/salati/Salati")
    (tree / "usr/share/applications/salati.desktop").write_text(DESKTOP.format(exec="salati"), encoding="utf-8")
    icon(256).save(tree / "usr/share/icons/hicolor/256x256/apps/salati.png")
    size = sum(f.stat().st_size for f in tree.rglob("*") if f.is_file()) // 1024
    (tree / "DEBIAN/control").write_text(
        f"Package: salati\nVersion: {VERSION}\nArchitecture: amd64\nMaintainer: abujneeh <abujneeh@users.noreply.github.com>\n"
        f"Installed-Size: {size}\nDepends: libc6, libx11-6, libxext6, libfontconfig1, xdg-utils\n"
        "Recommends: libnotify-bin, pipewire-bin | pulseaudio-utils | alsa-utils\nSection: utils\nPriority: optional\n"
        "Homepage: https://github.com/abujneeh/salati\nDescription: Prayer times, countdown and reminders\n"
        " Shows daily prayer times with a desktop countdown, adhan, iqamah and dhikr reminders.\n", encoding="utf-8")
    run("dpkg-deb", "--root-owner-group", "--build", tree, DIST / "Salati-Linux-amd64.deb")


def mac():
    DIST.mkdir(exist_ok=True)
    icon(1024).save(DIST / "Salati.icns")
    freeze()
    app = DIST / "Salati.app"
    run("codesign", "--force", "--deep", "--sign", "-", app)
    run("codesign", "--verify", "--deep", "--strict", app)
    tree = DIST / "dmg"
    shutil.rmtree(tree, ignore_errors=True)
    tree.mkdir()
    shutil.copytree(app, tree / "Salati.app", symlinks=True)
    (tree / "Applications").symlink_to("/Applications")
    name = "Salati-macOS-AppleSilicon.dmg" if platform.machine() == "arm64" else "Salati-macOS-Intel.dmg"
    run("hdiutil", "create", "-volname", "Salati", "-srcfolder", tree, "-ov", "-format", "UDZO", DIST / name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--appimagetool")
    parser.add_argument("--runtime")
    options = parser.parse_args()
    if sys.platform == "darwin":
        mac()
    elif sys.platform.startswith("linux"):
        linux(options.appimagetool, options.runtime)
    else:
        raise SystemExit("Use build_release.py on Windows")
