# -*- mode: python ; coding: utf-8 -*-
"""Standalone Linux and macOS builds."""
import sys
from release_config import VERSION

MAC = sys.platform == "darwin"
a = Analysis(
    ["main.py"],
    datas=[(name, ".") for name in ("Salati.ico", "Salati.png", "Salati-logo.png", "places.zip", "prayer_background.png",
                                    "prayer_day.png", "Tajawal-Bold.ttf", "OFL.txt", "Vazirmatn-Regular.ttf", "Vazirmatn-Bold.ttf")]
          + [("adhan_audio", "adhan_audio"), ("build/notices", "notices")],
    hiddenimports=["certifi", "PIL._tkinter_finder", "PIL._imagingtk"] + (["pystray._darwin"] if MAC else ["pystray._xorg", "bidi.algorithm", "Xlib.ext.shape", "Xlib.ext.randr"]),
    excludes=["winrt", "gi", "numpy"],
)
exe = EXE(PYZ(a.pure), a.scripts, exclude_binaries=True, name="Salati", console=False, upx=False)
files = COLLECT(exe, a.binaries, a.datas, name="Salati", upx=False)
if MAC:
    app = BUNDLE(files, name="Salati.app", icon="dist/Salati.icns", bundle_identifier="io.github.abujneeh.salati",
                 version=VERSION, info_plist={
                     "CFBundleDisplayName": "Salati", "NSHighResolutionCapable": True,
                     "LSMinimumSystemVersion": "12.0", "CFBundleLocalizations": ["ar", "en"],
                     "LSApplicationCategoryType": "public.app-category.lifestyle"})
