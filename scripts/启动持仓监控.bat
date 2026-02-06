@echo off
chcp 65001 >nul
echo ========================================
echo    持仓监控脚本 - 启动
echo ========================================
echo.
echo 监控内容:
echo   - 涨停/跌停告警
echo   - 快速涨跌告警(猛涨/猛跌)
echo   - 大资金流入/流出
echo   - 做T信号(景旺电子、东山精密)
echo.
echo 持仓股票: 景旺电子(sh603228), 东山精密(sz002384)
echo ========================================
echo.

cd /d "%~dp0"
start /B python ..\core\stock_event_monitor.py

echo 持仓监控已启动!
echo.
tasklist | findstr python.exe
echo.
pause
