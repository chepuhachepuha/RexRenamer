# -*- mode: python ; coding: utf-8 -*-

from PyInstaller.utils.hooks import collect_submodules, collect_data_files

block_cipher = None

hidden_imports = (
    collect_submodules('PySide6') +
    collect_submodules('transliterate') +
    ['transliterate', 'transliterate.base', 'transliterate.utils']
)

# Безопасный сбор данных transliterate с Python-файлами
datas_transliterate = collect_data_files('transliterate', include_py_files=True)

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=datas_transliterate,
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'tkinter', 'unittest', 'test', 'pytest',
        'PySide6.QtSql',
        'PySide6.QtQuick3D',
        'PySide6.QtWebEngine',
        'PySide6.QtWebChannel',
        'PySide6.QtNetworkAuth',
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='RexRenamer',
    debug=False,
    bootloader_ignore_signals=False,
    strip=True,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=True,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='icon.icns',
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=True,
    upx=True,
    upx_exclude=[],
    name='RexRenamer',
)

app = BUNDLE(
    coll,
    name='RexRenamer.app',
    icon='icon.icns',
    bundle_identifier='com.timabudchenko.rexrenamer',
    info_plist={
        'NSHighResolutionCapable': True,
        'CFBundleShortVersionString': '1.0.0',
        'CFBundleName': 'RexRenamer',
        'NSDesktopFolderUsageDescription': 'RexRenamer требует доступ к папкам для переименования.',
        'NSDocumentsFolderUsageDescription': 'RexRenamer требует доступ к документам для работы с файлами.',
    },
)