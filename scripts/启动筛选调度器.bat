@echo off
chcp 65001 >nul
echo ========================================
echo    全市场筛选调度器 - 启动脚本
echo ========================================
echo.
echo 功能: 每日8:30自动筛选全市场TOP100股票
echo.

cd /d "%~dp0.."

echo 正在启动筛选调度器...
python scheduler\screening_scheduler.py

pause
