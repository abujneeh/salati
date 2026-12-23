from PyInstaller.utils.hooks import collect_data_files
projection_data=collect_data_files('winrt',includes=['**/*.pywinrt'])
# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=projection_data+[('Salati.ico','.'),('Salati.png','.'),('places.zip', '.'), ('sa_data','sa_data'),  ('prayer_background.png', '.'), ('prayer_day.png', '.'), ('Tajawal-Bold.ttf', '.'), ('OFL.txt', '.')],
    hiddenimports=["winrt.windows.foundation","winrt.windows.foundation.collections","winrt.windows.devices.geolocation","winrt.runtime._internals",'pystray._win32'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    exclude_binaries=True,
    name='Salati', icon='Salati.ico',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)


coll = COLLECT(exe,a.binaries,a.datas,name='SalatiStore')
