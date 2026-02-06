@echo off
chcp 65001 >nul
echo ========================================
echo    A股智能监控系统 - 启动脚本
echo ========================================
echo.

cd /d "%~dp0"

echo [1/5] 启动股票数据获取...
start /B python ..\core\stock_data_fetcher.py
timeout /t 2 >nul

echo [2/5] 启动持仓监控脚本...
start /B python ..\core\stock_event_monitor.py
timeout /t 1 >nul

echo [3/5] 启动10分钟报告...
start /B python ..\reports\stock_10min_report.py
timeout /t 2 >nul

echo [4/5] 启动每日选股报告...
start /B python ..\reports\daily_summary.py
timeout /t 1 >nul

echo [5/5] 启动全市场筛选调度器...
start /B python ..\scheduler\tencent_screening_scheduler.py
timeout /t 1 >nul

echo.
echo ========================================
echo    所有脚本已启动!
echo ========================================
echo.
echo 查看运行状态:
tasklist | findstr python
echo.
echo 停止所有脚本:
echo   运行 stop_all.bat
echo.
pause
