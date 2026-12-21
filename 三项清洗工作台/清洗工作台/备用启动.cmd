@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
"runtime\python.exe" -s -E -B -X utf8 "boot.py"
if errorlevel 1 (
    echo 启动失败，请查看当前目录的启动日志.txt
    pause
    exit /b 1
)
