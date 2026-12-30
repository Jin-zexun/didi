# -*- mode: python ; coding: utf-8 -*-

block_cipher = None

# 需要作为数据文件打包进去的目录和文件
datas = [
    ('web', 'web'),
]

# 隐藏导入（PyInstaller 可能检测不到的模块）
hiddenimports = [
    'pystray',
    'pystray._win32',
    'pystray._util',
    'PIL',
    'PIL.Image',
    'PIL.ImageDraw',
    'win32api',
    'win32con',
    'win32gui',
    'win32gui_struct',
    'pywintypes',
    'psutil',
    'win10toast',
    'tkinter',
    'tkinter.ttk',
    'tkinter.messagebox',
    'tkinter.simpledialog',
    'json',
    'threading',
    'queue',
    'datetime',
    'subprocess',
    'flask',
    'flask.app',
    'flask.json',
    'flask_socketio',
    'engineio',
    'engineio.async_drivers.threading',
    'socketio',
    'werkzeug',
    'werkzeug.serving',
]

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='系统托盘通知器',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,         # 不显示命令行窗口
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,             # 可以替换为 .ico 文件路径
)