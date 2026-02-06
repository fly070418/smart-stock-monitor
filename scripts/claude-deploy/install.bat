@echo off
###############################################################################
# Open WebUI 一键部署脚本 - Windows版本
# 功能：在Windows上通过SSH远程部署到飞牛NAS
###############################################################################

setlocal enabledelayedexpansion

REM 颜色设置（Windows 10+）
set "INFO=[INFO]"
set "SUCCESS=[SUCCESS]"
set "WARNING=[WARNING]"
set "ERROR=[ERROR]"

echo ========================================
echo   Open WebUI 一键部署脚本 - Windows版
echo   通过SSH远程部署到飞牛NAS
echo ========================================
echo.

REM ============================================================================
REM 配置区域
REM ============================================================================

:input_config
echo 请输入NAS连接信息：
echo.

set /p NAS_HOST="NAS IP地址或域名: "
if "%NAS_HOST%"=="" (
    echo %ERROR% NAS地址不能为空
    goto input_config
)

set /p NAS_USER="NAS用户名 (默认: fnas): "
if "%NAS_USER%"=="" set NAS_USER=fnas

set /p NAS_PORT="SSH端口 (默认: 22): "
if "%NAS_PORT%"=="" set NAS_PORT=22

echo.
set /p API_KEY="请输入 Anthropic API Key (sk-ant-xxx): "
if "%API_KEY%"=="" (
    echo %ERROR% API Key不能为空
    goto input_config
)

echo.
echo 配置摘要：
echo   NAS地址: %NAS_HOST%:%NAS_PORT%
echo   用户名:  %NAS_USER%
echo   API Key: [已配置]
echo.

set /p CONFIRM="确认开始部署? (y/n): "
if /i not "%CONFIRM%"=="y" (
    echo 已取消
    pause
    exit /b 0
)

REM ============================================================================
REM 测试SSH连接
REM ============================================================================

echo.
echo %INFO% 测试SSH连接...
ssh -p %NAS_PORT% %NAS_USER%@%NAS_HOST% "echo '连接成功'" >nul 2>&1
if errorlevel 1 (
    echo %ERROR% 无法连接到NAS，请检查：
    echo   1. NAS地址和端口是否正确
    echo   2. 用户名和密码是否正确
    echo   3. NAS是否开启SSH服务
    pause
    exit /b 1
)
echo %SUCCESS% SSH连接正常

REM ============================================================================
REM 检查环境
REM ============================================================================

echo.
echo %INFO% 检查NAS环境...
ssh -p %NAS_PORT% %NAS_USER%@%NAS_HOST% "docker --version" >nul 2>&1
if errorlevel 1 (
    echo %ERROR% NAS上未安装Docker
    echo 请先在飞牛OS应用中心安装Docker
    pause
    exit /b 1
)
echo %SUCCESS% Docker已安装

REM ============================================================================
REM 创建部署脚本
REM ============================================================================

echo.
echo %INFO% 生成部署脚本...

set "REMOTE_SCRIPT=/tmp/claude-webui-deploy-$$-$RANDOM.sh"

ssh -p %NAS_PORT% %NAS_USER%@%NAS_HOST% "cat > %REMOTE_SCRIPT%" << 'EOFSCRIPT'
#!/bin/bash
set -e

INSTALL_DIR="$HOME/claude-webui"
DATA_DIR="$INSTALL_DIR/data"
WEB_PORT=3000
CONTAINER_NAME="claude-webui"

echo "创建目录..."
mkdir -p "$INSTALL_DIR"
mkdir -p "$DATA_DIR"

echo "生成配置文件..."
cat > "$INSTALL_DIR/docker-compose.yml" << 'EOF'
version: '3.8'
services:
  open-webui:
    image: ghcr.io/open-webui/open-webui:main
    container_name: claude-webui
    restart: unless-stopped
    ports:
      - "3000:8080"
    environment:
      - ANTHROPIC_API_KEY=API_KEY_PLACEHOLDER
      - ENABLE_OLLAMA=false
      - ENABLE_OPENAI_API=true
      - WEBUI_NAME=Claude WebUI
    volumes:
      - ./data:/app/backend/data
    extra_hosts:
      - "host.docker.internal:host-gateway"
    networks:
      - claude-network

networks:
  claude-network:
    driver: bridge
EOF

echo "启动服务..."
cd "$INSTALL_DIR"
docker compose up -d

echo "等待服务启动..."
sleep 5

echo "检查状态..."
docker ps | grep claude-webui

echo "获取本机IP..."
hostname -I | awk '{print $1}'
EOFSCRIPT

REM ============================================================================
REM 执行部署
REM ============================================================================

echo.
echo %INFO% 开始远程部署...
echo %WARNING% 这可能需要几分钟，请耐心等待...
echo.

ssh -p %NAS_PORT% %NAS_USER%@%NAS_HOST% "bash %REMOTE_SCRIPT" 2>&1
if errorlevel 1 (
    echo %ERROR% 部署失败
    pause
    exit /b 1
)

REM ============================================================================
REM 显示结果
REM ============================================================================

echo.
echo ========================================
echo   %SUCCESS% 部署完成！
echo ========================================
echo.
echo 访问地址：
echo   http://%NAS_HOST%:3000
echo.
echo 管理命令（在NAS SSH中执行）：
echo   查看日志: cd ~/claude-webui && docker compose logs -f
echo   停止服务: cd ~/claude-webui && docker compose down
echo   重启服务: cd ~/claude-webui && docker compose restart
echo.
echo 首次访问需要设置管理员账号密码
echo.
echo ========================================

REM ============================================================================
REM 询问是否测试访问
REM ============================================================================

echo.
set /p OPEN_BROWSER="是否在浏览器中打开? (y/n): "
if /i "%OPEN_BROWSER%"=="y" (
    start http://%NAS_HOST%:3000
)

echo.
echo %SUCCESS% 完成！
echo.
pause
