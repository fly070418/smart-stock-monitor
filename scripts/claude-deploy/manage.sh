#!/bin/bash
###############################################################################
# Open WebUI 容器管理脚本
# 功能：启动、停止、重启、更新、查看日志等
###############################################################################

set -e

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

# 配置
INSTALL_DIR="$HOME/claude-webui"
DOCKER_COMPOSE_FILE="$INSTALL_DIR/docker-compose.yml"
CONTAINER_NAME="claude-webui"

###############################################################################
# 辅助函数
###############################################################################
print_info() { echo -e "${BLUE}[INFO]${NC} $1"; }
print_success() { echo -e "${GREEN}[SUCCESS]${NC} $1"; }
print_warning() { echo -e "${YELLOW}[WARNING]${NC} $1"; }
print_error() { echo -e "${RED}[ERROR]${NC} $1"; }

check_install_dir() {
    if [ ! -d "$INSTALL_DIR" ]; then
        print_error "未找到安装目录: $INSTALL_DIR"
        print_info "请先运行 install.sh 进行安装"
        exit 1
    fi
}

###############################################################################
# 启动服务
###############################################################################
start() {
    print_info "启动 Open WebUI..."
    cd "$INSTALL_DIR"
    docker compose up -d
    print_success "服务已启动"

    sleep 2
    show_status
    show_access
}

###############################################################################
# 停止服务
###############################################################################
stop() {
    print_info "停止 Open WebUI..."
    cd "$INSTALL_DIR"
    docker compose down
    print_success "服务已停止"
}

###############################################################################
# 重启服务
###############################################################################
restart() {
    print_info "重启 Open WebUI..."
    cd "$INSTALL_DIR"
    docker compose restart
    sleep 2
    print_success "服务已重启"

    show_status
    show_access
}

###############################################################################
# 查看状态
###############################################################################
status() {
    print_info "容器状态："
    echo ""

    if docker ps | grep -q "$CONTAINER_NAME"; then
        docker ps -a | grep "$CONTAINER_NAME"
        echo ""

        # 显示资源使用
        print_info "资源使用："
        docker stats "$CONTAINER_NAME" --no-stream --format "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.NetIO}}"
    else
        print_warning "容器未运行"
        if docker ps -a | grep -q "$CONTAINER_NAME"; then
            echo ""
            docker ps -a | grep "$CONTAINER_NAME"
        fi
    fi
}

###############################################################################
# 查看日志
###############################################################################
logs() {
    print_info "查看日志 (Ctrl+C 退出)..."
    cd "$INSTALL_DIR"
    docker compose logs -f
}

###############################################################################
# 更新服务
###############################################################################
update() {
    print_info "更新 Open WebUI..."
    cd "$INSTALL_DIR"

    # 备份当前配置
    print_info "备份当前配置..."
    cp "$DOCKER_COMPOSE_FILE" "${DOCKER_COMPOSE_FILE}.backup.$(date +%Y%m%d_%H%M%S)"

    # 拉取最新镜像
    print_info "拉取最新镜像..."
    docker compose pull

    # 重启容器
    print_info "重启容器..."
    docker compose up -d

    print_success "更新完成"

    # 清理旧镜像
    print_warning "是否清理旧镜像? (y/n)"
    read -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        docker image prune -f
        print_success "清理完成"
    fi

    show_status
}

###############################################################################
# 修改端口
###############################################################################
change_port() {
    print_info "当前配置："
    grep "ports:" -A 1 "$DOCKER_COMPOSE_FILE"

    echo ""
    read -p "请输入新端口号: " NEW_PORT

    if [[ ! "$NEW_PORT" =~ ^[0-9]+$ ]] || [ "$NEW_PORT" -lt 1024 ] || [ "$NEW_PORT" -gt 65535 ]; then
        print_error "无效的端口号"
        exit 1
    fi

    # 修改配置
    sed -i "s/- \"[0-9]\+:8080\"/- \"$NEW_PORT:8080\"/" "$DOCKER_COMPOSE_FILE"

    print_success "端口已修改为: $NEW_PORT"
    print_info "请运行 restart 重启服务"
}

###############################################################################
# 修改API Key
###############################################################################
change_apikey() {
    print_info "当前API Key: ${GREEN}已配置${NC}"
    echo ""
    read -p "请输入新的 API Key: " NEW_KEY

    if [[ -z "$NEW_KEY" ]]; then
        print_error "API Key 不能为空"
        exit 1
    fi

    # 修改配置
    sed -i "s/ANTHROPIC_API_KEY=.*/ANTHROPIC_API_KEY=$NEW_KEY/" "$DOCKER_COMPOSE_FILE"

    print_success "API Key 已更新"
    print_info "请运行 restart 重启服务"
}

###############################################################################
# 查看访问地址
###############################################################################
show_access() {
    PORT=$(grep "ports:" -A 1 "$DOCKER_COMPOSE_FILE" | grep -oP '[0-9]+(?=:8080)')

    echo ""
    print_info "访问地址："
    echo -e "  ${GREEN}本地访问:${NC}         http://localhost:$PORT"
    echo -e "  ${GREEN}局域网访问:${NC}       http://$(hostname -I | awk '{print $1}'):$PORT"
    echo ""
}

###############################################################################
# 进入容器
###############################################################################
enter() {
    print_info "进入容器 (exit 退出)..."
    docker exec -it "$CONTAINER_NAME" /bin/bash
}

###############################################################################
# 清理数据
###############################################################################
clean() {
    print_warning "此操作将删除所有数据（对话历史、设置等）"
    read -p "确认清理? (yes/no): " CONFIRM

    if [ "$CONFIRM" != "yes" ]; then
        print_info "已取消"
        exit 0
    fi

    print_info "停止服务..."
    stop

    print_info "删除数据目录..."
    rm -rf "$INSTALL_DIR/data"

    print_info "删除容器..."
    cd "$INSTALL_DIR"
    docker compose down -v

    print_success "清理完成"
    print_info "如需重新部署，请运行 install.sh"
}

###############################################################################
# 备份数据
###############################################################################
backup() {
    BACKUP_DIR="$HOME/claude-webui-backups"
    BACKUP_FILE="$BACKUP_DIR/backup-$(date +%Y%m%d_%H%M%S).tar.gz"

    print_info "备份数据到: $BACKUP_FILE"

    mkdir -p "$BACKUP_DIR"

    # 停止容器（确保数据一致性）
    if docker ps | grep -q "$CONTAINER_NAME"; then
        print_info "停止容器..."
        docker compose down
    fi

    # 打包数据
    tar -czf "$BACKUP_FILE" -C "$INSTALL_DIR" data

    # 重启容器
    if [ -f "$DOCKER_COMPOSE_FILE" ]; then
        print_info "重启容器..."
        docker compose up -d
    fi

    print_success "备份完成: $BACKUP_FILE"

    # 显示备份列表
    echo ""
    print_info "现有备份："
    ls -lh "$BACKUP_DIR" | tail -n +2
}

###############################################################################
# 恢复数据
###############################################################################
restore() {
    BACKUP_DIR="$HOME/claude-webui-backups"

    if [ ! -d "$BACKUP_DIR" ]; then
        print_error "未找到备份目录"
        exit 1
    fi

    print_info "可用备份："
    ls -lh "$BACKUP_DIR" | tail -n +2
    echo ""

    read -p "请输入备份文件名: " BACKUP_FILE

    if [ ! -f "$BACKUP_DIR/$BACKUP_FILE" ]; then
        print_error "备份文件不存在"
        exit 1
    fi

    print_warning "恢复将覆盖当前数据"
    read -p "确认恢复? (yes/no): " CONFIRM

    if [ "$CONFIRM" != "yes" ]; then
        print_info "已取消"
        exit 0
    fi

    # 停止容器
    print_info "停止容器..."
    cd "$INSTALL_DIR"
    docker compose down

    # 删除旧数据
    print_info "删除旧数据..."
    rm -rf "$INSTALL_DIR/data"

    # 恢复备份
    print_info "恢复备份..."
    tar -xzf "$BACKUP_DIR/$BACKUP_FILE" -C "$INSTALL_DIR"

    # 启动容器
    print_info "启动容器..."
    docker compose up -d

    print_success "恢复完成"
}

###############################################################################
# 显示帮助
###############################################################################
show_help() {
    cat << EOF
Open WebUI 管理脚本
==================

用法: $0 [命令]

命令:
  start       启动服务
  stop        停止服务
  restart     重启服务
  status      查看运行状态
  logs        查看日志 (实时)
  update      更新到最新版本
  port        修改访问端口
  apikey      修改 API Key
  access      显示访问地址
  enter       进入容器命令行
  backup      备份数据
  restore     恢复数据
  clean       清理所有数据
  help        显示此帮助信息

示例:
  $0 start              # 启动服务
  $0 logs               # 查看日志
  $0 backup             # 备份数据
  $0 port               # 修改端口

安装目录: $INSTALL_DIR
容器名称: $CONTAINER_NAME

EOF
}

###############################################################################
# 显示状态（简化版）
###############################################################################
show_status() {
    if docker ps | grep -q "$CONTAINER_NAME"; then
        print_success "● 运行中"
    else
        print_warning "○ 已停止"
    fi
}

###############################################################################
# 主流程
###############################################################################
main() {
    case "${1:-help}" in
        start)
            check_install_dir
            start
            ;;
        stop)
            check_install_dir
            stop
            ;;
        restart)
            check_install_dir
            restart
            ;;
        status)
            check_install_dir
            status
            ;;
        logs)
            check_install_dir
            logs
            ;;
        update)
            check_install_dir
            update
            ;;
        port)
            check_install_dir
            change_port
            ;;
        apikey)
            check_install_dir
            change_apikey
            ;;
        access)
            check_install_dir
            show_access
            ;;
        enter)
            check_install_dir
            enter
            ;;
        backup)
            check_install_dir
            backup
            ;;
        restore)
            check_install_dir
            restore
            ;;
        clean)
            check_install_dir
            clean
            ;;
        help|--help|-h)
            show_help
            ;;
        *)
            print_error "未知命令: $1"
            echo ""
            show_help
            exit 1
            ;;
    esac
}

main "$@"
