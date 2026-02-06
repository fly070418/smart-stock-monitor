@echo off
chcp 65001 >nul
echo ====================================
echo  设置开机自启动
echo ====================================
echo.

echo [1/2] 正在创建10分钟报告计划任务...
schtasks /create /tn "A股监控10分钟报告" /tr "pythonw \"%~dp0..\reports\stock_10min_report.py\"" /sc onlogon /rl highest /f
if %errorlevel% == 0 (
    echo     10分钟报告 - 成功
) else (
    echo     10分钟报告 - 失败
)

echo.
echo [2/2] 正在创建每日报告计划任务...
schtasks /create /tn "A股监控每日报告" /tr "pythonw \"%~dp0..\reports\daily_summary.py\"" /sc onlogon /rl highest /f
if %errorlevel% == 0 (
    echo     每日报告 - 成功
) else (
    echo     每日报告 - 失败
)

echo.
if %errorlevel% == 0 (
    echo [成功] 开机自启动已设置
    echo.
    echo 如需取消，请运行: 取消开机自启动.bat
) else (
    echo [失败] 请右键 -^> 以管理员身份运行
)
echo.
pause
