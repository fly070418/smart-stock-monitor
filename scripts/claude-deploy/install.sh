#!/bin/bash
###############################################################################
# Open WebUI 一键部署脚本 - 飞牛OS/NAS 专用
# 功能：自动检测环境并部署 Open WebUI
###############################################################################

set -e  # 遇到错误立即退出

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 配置变量
INSTALL_DIR="$HOME/claude-webui"
DOCKER_COMPOSE_FILE="$INSTALL_DIR/docker-compose.yml"
DATA_DIR="$INSTALL_DIR/data"
WEB_PORT=3000
CONTAINER_NAME="claude-webui"

###############################################################################
# 打印带颜色的消息
###############################################################################
print_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

print_header() {
    echo -e "${BLUE}========================================${NC}"
    echo -e "${BLUE}$1${NC}"
    echo -e "${BLUE}========================================${NC}"
}

###############################################################################
# 检查系统环境
###############################################################################
check_environment() {
    print_header "检查系统环境"

    # 检查是否为root用户
    if [ "$EUID" -eq 0 ]; then
        print_warning "不建议使用root用户运行此脚本"
        read -p "是否继续? (y/n) " -n 1 -r
        echo
        if [[ ! $REPLY =~ ^[Yy]$ ]]; then
            exit 1
        fi
    fi

    # 检查Docker是否安装
    if ! command -v docker &> /dev/null; then
        print_error "Docker 未安装！"
        print_info "请先在飞牛OS应用中心安装 Docker"
        exit 1
    fi
    print_success "Docker 已安装: $(docker --version)"

    # 检查Docker Compose是否安装
    if ! command -v docker-compose &> /dev/null && ! docker compose version &> /dev/null; then
        print_error "Docker Compose 未安装！"
        exit 1
    fi
    print_success "Docker Compose 已安装"

    # 检查端口是否被占用
    if netstat -tuln 2>/dev/null | grep -q ":$WEB_PORT "; then
        print_warning "端口 $WEB_PORT 已被占用"
        read -p "是否使用其他端口? (y/n，默认n) " -n 1 -r
        echo
        if [[ $REPLY =~ ^[Yy]$ ]]; then
            read -p "请输入新端口号 (1024-65535): " NEW_PORT
            if [[ "$NEW_PORT" =~ ^[0-9]+$ ]] && [ "$NEW_PORT" -ge 1024 ] && [ "$NEW_PORT" -le 65535 ]; then
                WEB_PORT=$NEW_PORT
                print_success "使用端口: $WEB_PORT"
            else
                print_error "无效的端口号"
                exit 1
            fi
        else
            print_error "端口冲突，部署终止"
            exit 1
        fi
    fi
    print_success "端口 $WEB_PORT 可用"

    # 检查磁盘空间（至少需要2GB）
    available_space=$(df -h "$HOME" | awk 'NR==2 {print $4}' | sed 's/G//')
    if (( $(echo "$available_space < 2" | bc -l) )); then
        print_warning "磁盘空间不足2GB，当前可用: ${available_space}G"
    fi
}

###############################################################################
# 获取API Key
###############################################################################
get_api_key() {
    print_header "配置 Anthropic API Key"

    print_info "如需申请API Key，请访问: https://console.anthropic.com/"
    print_info "新用户通常有免费额度"

    while true; do
        read -p "请输入您的 Anthropic API Key (sk-ant-xxx): " API_KEY

        if [[ -z "$API_KEY" ]]; then
            print_error "API Key 不能为空"
            continue
        fi

        # 验证格式
        if [[ ! "$API_KEY" =~ ^sk-ant-[a-zA-Z0-9_-]+$ ]]; then
            print_warning "API Key 格式可能不正确（应以 sk-ant- 开头）"
            read -p "是否继续? (y/n) " -n 1 -r
            echo
            if [[ ! $REPLY =~ ^[Yy]$ ]]; then
                continue
            fi
        fi

        print_success "API Key 已设置"
        break
    done
}

###############################################################################
# 创建目录结构
###############################################################################
create_directories() {
    print_header "创建目录结构"

    if [ -d "$INSTALL_DIR" ]; then
        print_warning "目录 $INSTALL_DIR 已存在"
        read -p "是否删除旧数据并重新部署? (y/n) " -n 1 -r
        echo
        if [[ $REPLY =~ ^[Yy]$ ]]; then
            print_info "删除旧目录..."
            rm -rf "$INSTALL_DIR"
        else
            print_info "保留现有目录"
        fi
    fi

    mkdir -p "$INSTALL_DIR"
    mkdir -p "$DATA_DIR"
    print_success "目录创建完成: $INSTALL_DIR"
}

###############################################################################
# 生成配置文件
###############################################################################
generate_config() {
    print_header "生成配置文件"

    cat > "$DOCKER_COMPOSE_FILE" << EOF
version: '3.8'
services:
  open-webui:
    image: ghcr.io/open-webui/open-webui:main
    container_name: $CONTAINER_NAME
    restart: unless-stopped
    ports:
      - "$WEB_PORT:8080"
    environment:
      - ANTHROPIC_API_KEY=$API_KEY
      - ENABLE_OLLAMA=false
      - ENABLE_OPENAI_API=true
      - WEBUI_NAME=Claude WebUI
      - DEFAULT_MODELS=claude-sonnet-4-20250514,claude-3-5-sonnet-20241022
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

    print_success "配置文件生成完成: $DOCKER_COMPOSE_FILE"

    # 显示配置
    print_info "配置摘要："
    echo "  - 安装目录: $INSTALL_DIR"
    echo "  - 数据目录: $DATA_DIR"
    echo "  - 访问端口: $WEB_PORT"
    echo "  - 容器名称: $CONTAINER_NAME"
}

###############################################################################
# 拉取镜像
###############################################################################
pull_image() {
    print_header "拉取 Docker 镜像"

    print_info "正在下载 Open WebUI 镜像..."
    print_warning "这可能需要几分钟，请耐心等待..."

    cd "$INSTALL_DIR"
    if docker compose pull; then
        print_success "镜像下载完成"
    else
        print_error "镜像下载失败"
        print_info "请检查网络连接或使用代理"
        exit 1
    fi
}

###############################################################################
# 启动容器
###############################################################################
start_container() {
    print_header "启动容器"

    cd "$INSTALL_DIR"

    print_info "启动 Open WebUI..."
    if docker compose up -d; then
        print_success "容器启动成功"
    else
        print_error "容器启动失败"
        print_info "查看日志: cd $INSTALL_DIR && docker compose logs"
        exit 1
    fi

    # 等待服务就绪
    print_info "等待服务启动..."
    sleep 5

    # 检查容器状态
    if docker ps | grep -q "$CONTAINER_NAME"; then
        print_success "容器运行正常"
    else
        print_error "容器未正常运行"
        docker compose logs
        exit 1
    fi
}

###############################################################################
# 显示访问信息
###############################################################################
show_access_info() {
    print_header "部署完成！"

    echo ""
    print_success "============================================"
    print_success "Open WebUI 已成功部署！"
    print_success "============================================"
    echo ""
    print_info "访问地址："
    echo -e "  ${GREEN}本地访问:${NC}         http://localhost:$WEB_PORT"
    echo -e "  ${GREEN}局域网访问:${NC}       http://$(hostname -I | awk '{print $1}'):$WEB_PORT"
    echo ""
    print_info "管理命令："
    echo "  查看日志:    cd $INSTALL_DIR && docker compose logs -f"
    echo "  停止服务:    cd $INSTALL_DIR && docker compose down"
    echo "  重启服务:    cd $INSTALL_DIR && docker compose restart"
    echo ""
    print_info "首次访问需要设置管理员账号密码"
    print_info "建议选择模型: Claude Sonnet 3.5"
    echo ""
    print_warning "请妥善保管 API Key，不要泄露给他人"
    echo ""
}

###############################################################################
# 主流程
###############################################################################
main() {
    clear
    echo -e "${GREEN}"
    cat << "EOF"
╔═══════════════════════════════════════════════════════════╗
║                                                           ║
║        Open WebUI 一键部署脚本 - 飞牛OS专用               ║
║                                                           ║
║        在NAS上快速部署Claude Web界面                      ║
║                                                           ║
╚═══════════════════════════════════════════════════════════╝
EOF
    echo -e "${NC}"

    check_environment
    get_api_key
    create_directories
    generate_config
    pull_image
    start_container
    show_access_info

    # 保存访问信息到文件
    cat > "$INSTALL_DIR/access-info.txt" << EOF
Open WebUI 访问信息
==================

本地访问: http://localhost:$WEB_PORT
局域网访问: http://$(hostname -I | awk '{print $1}'):$WEB_PORT

安装目录: $INSTALL_DIR
数据目录: $DATA_DIR
容器名称: $CONTAINER_NAME

管理命令:
  查看日志: cd $INSTALL_DIR && docker compose logs -f
  停止服务: cd $INSTALL_DIR && docker compose down
  启动服务: cd $INSTALL_DIR && docker compose up -d
  重启服务: cd $INSTALL_DIR && docker compose restart

API Key: $API_KEY (请勿泄露)

部署时间: $(date)
EOF

    print_success "访问信息已保存到: $INSTALL_DIR/access-info.txt"
}

# 运行主流程
main
