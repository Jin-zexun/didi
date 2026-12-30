@echo off
title 系统托盘通知器启动器
cd /d "%~dp0"

echo ==================================================
echo          系统托盘通知器 - 启动器
echo ==================================================
echo.

rem 检查Python是否可用
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [错误] 未找到Python，请先安装Python
    pause
    exit /b 1
)

rem 安装必要的依赖
echo [安装] 正在安装必要依赖...
python -m pip install pystray Pillow win10toast psutil pywin32 flask flask-socketio -q
echo [完成] 依赖检查完成

echo.
echo [启动] 正在启动系统托盘通知器...
echo [提示] 程序已在后台启动，关闭此窗口不影响程序运行
echo [提示] 请查看系统托盘区域
echo.

rem 使用start命令在后台启动程序
start "" python main.py

rem 等待1秒后自动关闭启动窗口
timeout /t 1 /nobreak >nul