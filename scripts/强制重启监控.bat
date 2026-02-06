@echo off
chcp 65001 >nul
echo ========================================
echo    强制重启监控脚本
echo ========================================
echo.

echo [1/3] 强制停止所有Python进程...
taskkill /F /IM python.exe
if %errorlevel% equ 0 (
    echo 已成功终止Python进程
) else (
    echo 没有找到运行中的Python进程
)
timeout /t 3 /nobreak >nul

echo [2/3] 等待进程完全退出...
timeout /t 2 /nobreak >nul

echo [3/3] 启动新的监控脚本...
cd /d "%~dp0"
call start_all.bat

echo.
echo ========================================
echo    监控已强制重启！
echo ========================================
echo.
echo 当前运行的Python进程:
tasklist | findstr python.exe
echo.
pause
