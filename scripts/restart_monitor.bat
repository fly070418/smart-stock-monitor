@echo off
chcp 65001 >nul
echo ========================================
echo    重启监控脚本
echo ========================================
echo.

echo [1/3] 停止所有Python进程...
taskkill /F /IM python.exe >nul 2>&1
timeout /t 2 /nobreak >nul

echo [2/3] 等待进程完全退出...
timeout /t 2 /nobreak >nul

echo [3/3] 启动新的监控脚本...
cd /d "%~dp0"
call start_all.bat

echo.
echo ========================================
echo    监控已重启！
echo ========================================
echo.
echo 当前运行的Python进程:
tasklist | findstr python.exe
echo.
pause
