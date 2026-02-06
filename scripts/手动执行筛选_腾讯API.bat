@echo off
chcp 65001 >nul
echo ========================================
echo    手动执行筛选 - 腾讯API版本
echo ========================================
echo.
echo 功能: 立即执行一次市场筛选
echo 数据源: 腾讯免费API
echo.

cd /d "%~dp0.."

echo 正在执行筛选...
python scheduler\tencent_screening_scheduler.py --once

echo.
echo 筛选完成!
pause
