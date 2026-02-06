@echo off
chcp 65001 >nul
echo ====================================
echo  取消开机自启动
echo ====================================
echo.

echo [1/2] 正在删除10分钟报告计划任务...
schtasks /delete /tn "A股监控10分钟报告" /f >nul 2>&1
if %errorlevel% == 0 (
    echo     10分钟报告 - 已删除
) else (
    echo     10分钟报告 - 未找到
)

echo.
echo [2/2] 正在删除每日报告计划任务...
schtasks /delete /tn "A股监控每日报告" /f >nul 2>&1
if %errorlevel% == 0 (
    echo     每日报告 - 已删除
) else (
    echo     每日报告 - 未找到
)

echo.
echo [完成] 开机自启动已取消
echo.
pause
