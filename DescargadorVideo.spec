# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path
import shutil
from PyInstaller.utils.hooks import collect_all

datas = [('assets/icon.ico', 'assets'), ('assets/check_on.png', 'assets'), ('assets/check_off.png', 'assets'), ('config.example.json', '.')]
binaries = []
hiddenimports = []
tmp_ret = collect_all('yt_dlp')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]

# Transcripción local (faster-whisper + CTranslate2 + decodificador av).
for _paquete in ('faster_whisper', 'ctranslate2', 'av', 'tokenizers', 'huggingface_hub'):
    tmp_ret = collect_all(_paquete)
    datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]


a = Analysis(
    ['main.py'],
    pathex=[],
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
    [],
    exclude_binaries=True,
    name='DescargadorVideo',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['assets/icon.ico'],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='DescargadorVideo',
)

# FFmpeg y los avisos legales van junto al ejecutable, fuera de _internal.
# La app busca ffmpeg.exe en BASE_DIR/bin; el instalador copia todo dist.
_proyecto = Path(SPECPATH)
_destino = Path(DISTPATH) / 'DescargadorVideo'
_bin_destino = _destino / 'bin'
_bin_destino.mkdir(parents=True, exist_ok=True)
for _nombre in ('ffmpeg.exe', 'ffprobe.exe'):
    shutil.copy2(_proyecto / 'bin' / _nombre, _bin_destino / _nombre)
for _nombre in ('LICENSE', 'THIRD_PARTY_NOTICES.md', 'TERMS_OF_USE.txt'):
    shutil.copy2(_proyecto / _nombre, _destino / _nombre)
_licencias = _destino / 'licenses'
_licencias.mkdir(parents=True, exist_ok=True)
for _archivo in (_proyecto / 'licenses').iterdir():
    if _archivo.is_file():
        shutil.copy2(_archivo, _licencias / _archivo.name)
