@echo off
title 系统托盘通知器 - 打包工具
cd /d "%~dp0"

echo ==================================================
echo        系统托盘通知器 - 打包为 EXE
echo ==================================================
echo.

rem 检查 Python
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [错误] 未找到 Python，请先安装 Python
    pause
    exit /b 1
)

rem 安装 PyInstaller
echo [1/3] 安装 PyInstaller...
python -m pip install pyinstaller -q
if %errorlevel% neq 0 (
    echo [错误] PyInstaller 安装失败
    pause
    exit /b 1
)

rem 安装项目依赖
echo [2/3] 安装项目依赖...
python -m pip install pystray Pillow win10toast psutil pywin32 -q

rem 清理旧的打包文件
echo [3/3] 开始打包...
if exist dist rmdir /s /q dist
if exist build rmdir /s /q build

rem 打包（使用 spec 文件）
python -m PyInstaller build.spec

if %errorlevel% equ 0 (
    echo.
    echo ==================================================
    echo   打包成功！
    echo   输出文件: dist\系统托盘通知器.exe
    echo   把这个文件发给你的兄弟就可以直接用了！
    echo ==================================================
) else (
    echo.
    echo [错误] 打包失败，请检查错误信息
)

pause