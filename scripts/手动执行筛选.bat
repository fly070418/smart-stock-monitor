@echo off
chcp 65001 >nul
echo ========================================
echo    全市场筛选 - 手动执行
echo ========================================
echo.
echo 功能: 立即执行一次全市场筛选
echo.

cd /d "%~dp0.."

echo 正在执行筛选...
python scheduler\screening_scheduler.py --once

echo.
echo 筛选完成!
pause
