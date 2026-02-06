@echo off
chcp 65001 >nul
echo ========================================
echo    股票数据获取脚本 - 启动
echo ========================================
echo.
echo 功能: 持续获取股票数据并保存到Redis
echo 间隔: 每5秒
echo 过期: Redis数据10秒过期
echo ========================================
echo.

cd /d "%~dp0"
start /B python ..\core\stock_data_fetcher.py

echo 数据获取脚本已启动!
echo.
tasklist | findstr python.exe
echo.
pause
