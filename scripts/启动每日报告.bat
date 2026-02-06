@echo off
chcp 65001
title 每日投资报告定时器
cd /d "%~dp0"
echo ==========================================
echo 每日投资报告定时器
echo ==========================================
echo 启动时间: %date% %time%
echo 计划执行: 每天 15:10
echo ==========================================
echo.
echo 定时器已启动，请勿关闭此窗口
echo.

python schedule_daily_report.py

pause
