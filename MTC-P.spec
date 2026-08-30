# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_all, collect_submodules, collect_data_files

datas = [
    ('config', 'config'),
    ('ui', 'ui'),
    ('modules/search_bank/data', 'modules/search_bank/data'),
]

binaries = []
hiddenimports = [
    'PyQt6',
    'PyQt6.QtCore',
    'PyQt6.QtGui',
    'PyQt6.QtWidgets',
    'pydantic',
    'rich',
    'fastapi',
    'uvicorn',
    'jinja2',
    'bs4',
    'rapidfuzz',
    'core',
    'utils',
    'modules',
    'modules.crg',
    'modules.crg.scraper',
    'modules.crg.parser',
    'modules.crg.models',
    'modules.discord',
    'modules.discord.scraper',
    'modules.discord.parser',
    'modules.discord.session',
    'modules.discord.models',
    'modules.emule',
    'modules.emule.manager',
    'modules.emule.installer',
    'modules.comparator',
    'modules.comparator.comparator',
    'modules.search_bank',
    'modules.search_bank.alias_bank',
    'modules.search_bank.web_lookup',
    'modules.search_bank.models',
    'ui.qt_search_bank_window',
]

# Recolectar datos y módulos de paquetes críticos
for pkg in ['playwright', 'PyQt6', 'fastapi', 'uvicorn', 'rich', 'jinja2']:
    try:
        pkg_datas, pkg_binaries, pkg_hidden = collect_all(pkg)
        datas.extend(pkg_datas)
        binaries.extend(pkg_binaries)
        hiddenimports.extend(pkg_hidden)
    except Exception:
        pass

a = Analysis(
    ['cli.py'],
    pathex=['.'],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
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
    a.binaries,
    a.datas,
    [],
    name='MTC-P',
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
