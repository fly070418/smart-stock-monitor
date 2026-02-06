@echo off
chcp 65001 >nul
cd /d "%~dp0.."
echo ====================================
echo  启动10分钟监控报告
echo ====================================
echo.
python reports\stock_10min_report.py
pause
