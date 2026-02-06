@echo off
###############################################################################
# Open WebUI 容器管理脚本 - Windows版本
# 功能：通过SSH远程管理NAS上的Open WebUI
###############################################################################

setlocal enabledelayedexpansion

REM ============================================================================
REM 配置区域（可修改为你的NAS信息）
REM ============================================================================

set NAS_HOST=
set NAS_USER=fnas
set NAS_PORT=22

REM 如果配置文件存在，加载配置
if exist "%USERPROFILE%\.claude-nas-config" (
    for /f "tokens=1,2 delims==" %%a in (%USERPROFILE%\.claude-nas-config) do set %%a=%%b
)

REM ============================================================================
REM 帮助信息
REM ============================================================================

:show_help
cls
echo ========================================
echo   Open WebUI 管理脚本 - Windows版
echo ========================================
echo.
echo 用法: %~nx0 [命令] [参数]
echo.
echo 命令:
echo   status     查看运行状态
echo   start      启动服务
echo   stop       停止服务
echo   restart    重启服务
echo   logs       查看日志
echo   update     更新服务
echo   access     显示访问地址
echo.
echo 管理命令:
echo   config     配置NAS连接信息
echo   shell      进入NAS SSH
echo.
echo 示例:
echo   %~nx0 status
echo   %~nx0 logs
echo   %~nx0 config
echo.
echo ========================================
echo.
if "%1%"=="" pause
exit /b 0

REM ============================================================================
REM 配置NAS信息
REM ============================================================================

:config
echo 配置NAS连接信息
echo.
if not "%NAS_HOST%"=="" (
    echo 当前配置:
    echo   NAS地址: %NAS_HOST%:%NAS_PORT%
    echo   用户名:  %NAS_USER%
    echo.
)

set /p NAS_HOST="请输入NAS IP地址或域名 (当前: %NAS_HOST%): "
set /p NAS_USER="请输入NAS用户名 (当前: %NAS_USER%): "
set /p NAS_PORT="请输入SSH端口 (当前: %NAS_PORT%): "

REM 保存配置
echo NAS_HOST=%NAS_HOST% > "%USERPROFILE%\.claude-nas-config"
echo NAS_USER=%NAS_USER% >> "%USERPROFILE%\.claude-nas-config"
echo NAS_PORT=%NAS_PORT% >> "%USERPROFILE%\.claude-nas-config"

echo.
echo [SUCCESS] 配置已保存
echo.
pause
exit /b 0

REM ============================================================================
REM 检查配置
REM ============================================================================

:check_config
if "%NAS_HOST%"=="" (
    echo [ERROR] 未配置NAS信息
    echo 请运行: %~nx0 config
    echo.
    pause
    exit /b 1
)
goto :EOF

REM ============================================================================
REM 执行远程命令
REM ============================================================================

:remote_command
set "CMD=%~1"
ssh -p %NAS_PORT% %NAS_USER%@%NAS_HOST% "%CMD%"
exit /b %ERRORLEVEL%

REM ============================================================================
REM 命令实现
REM ============================================================================

:status
call :check_config
echo ========================================
echo   Open WebUI 运行状态
echo ========================================
echo.
echo 正在查询...
echo.
ssh -p %NAS_PORT% %NAS_USER%@%NAS_HOST% "docker ps -a | grep claude-webui || echo '容器未创建'"
echo.
pause
exit /b 0

:start
call :check_config
echo [INFO] 启动 Open WebUI...
ssh -p %NAS_PORT% %NAS_USER%@%NAS_HOST% "cd ~/claude-webui && docker compose up -d"
if errorlevel 1 (
    echo [ERROR] 启动失败
    pause
    exit /b 1
)
echo [SUCCESS] 服务已启动
call :show_access_info
pause
exit /b 0

:stop
call :check_config
echo [INFO] 停止 Open WebUI...
ssh -p %NAS_PORT% %NAS_USER%@%NAS_HOST% "cd ~/claude-webui && docker compose down"
echo [SUCCESS] 服务已停止
pause
exit /b 0

:restart
call :check_config
echo [INFO] 重启 Open WebUI...
ssh -p %NAS_PORT% %NAS_USER%@%NAS_HOST% "cd ~/claude-webui && docker compose restart"
if errorlevel 1 (
    echo [ERROR] 重启失败
    pause
    exit /b 1
)
echo [SUCCESS] 服务已重启
call :show_access_info
pause
exit /b 0

:logs
call :check_config
echo [INFO] 查看日志 (Ctrl+C 退出)...
echo.
ssh -p %NAS_PORT% %NAS_USER%@%NAS_HOST% "cd ~/claude-webui && docker compose logs -f"
pause
exit /b 0

:update
call :check_config
echo [INFO] 更新 Open WebUI...
echo [WARNING] 这可能需要几分钟...
echo.
ssh -p %NAS_PORT% %NAS_USER%@%NAS_HOST% "cd ~/claude-webui && docker compose pull && docker compose up -d"
echo [SUCCESS] 更新完成
pause
exit /b 0

:access
call :check_config
call :show_access_info
pause
exit /b 0

:show_access_info
echo.
echo ========================================
echo   访问地址
echo ========================================
echo.
echo 本地网络: http://%NAS_HOST%:3000
echo.
echo 提示：
echo   1. 确保手机和NAS在同一网络
echo   2. 或使用飞牛远程App访问
echo   3. 首次访问需设置管理员密码
echo.
echo ========================================
echo.
goto :EOF

:shell
call :check_config
echo [INFO] 进入NAS SSH (exit 退出)...
echo.
ssh -p %NAS_PORT% %NAS_USER%@%NAS_HOST%
exit /b 0

REM ============================================================================
REM 主流程
REM ============================================================================

if "%1%"=="" goto show_help

set "COMMAND=%1"
shift

if /i "%COMMAND%"=="help" goto show_help
if /i "%COMMAND%"=="--help" goto show_help
if /i "%COMMAND%"=="-h" goto show_help
if /i "%COMMAND%"=="config" goto config
if /i "%COMMAND%"=="status" goto status
if /i "%COMMAND%"=="start" goto start
if /i "%COMMAND%"=="stop" goto stop
if /i "%COMMAND%"=="restart" goto restart
if /i "%COMMAND%"=="logs" goto logs
if /i "%COMMAND%"=="update" goto update
if /i "%COMMAND%"=="access" goto access
if /i "%COMMAND%"=="shell" goto shell

echo [ERROR] 未知命令: %COMMAND%
echo.
goto show_help
