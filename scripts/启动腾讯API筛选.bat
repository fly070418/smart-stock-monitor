@echo off
chcp 65001 >nul
echo ========================================
echo    市场筛选调度器 - 腾讯API版本
echo ========================================
echo.
echo 功能: 每日8:30自动筛选TOP100优质股
echo 数据源: 腾讯免费API (无需注册，无限制)
echo.

cd /d "%~dp0.."

echo 正在启动筛选调度器...
python scheduler\tencent_screening_scheduler.py

pause
