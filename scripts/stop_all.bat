@echo off
chcp 65001 >nul
echo ========================================
echo    停止A股智能监控系统
echo ========================================
echo.

echo 正在停止所有Python脚本...
taskkill /F /IM python.exe >nul 2>&1
taskkill /F /IM pythonw.exe >nul 2>&1

timeout /t 2 >nul

echo.
echo ========================================
echo    所有脚本已停止!
echo ========================================
echo.
pause
