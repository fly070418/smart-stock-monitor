#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
启动Redis并运行监控
自动检测WSL IP，启动Redis服务
"""

import subprocess
import time
import sys

def get_wsl_ip():
    """获取WSL IP地址"""
    try:
        result = subprocess.run(
            ["wsl", "-d", "Ubuntu-22.04", "-e", "hostname", "-I"],
            capture_output=True,
            text=True,
            timeout=10
        )
        if result.returncode == 0:
            ip = result.stdout.strip().split()[0]
            return ip
    except:
        pass
    return None

def start_redis():
    """启动Redis服务"""
    print("[启动] Redis服务...")
    try:
        result = subprocess.run(
            ["wsl", "-d", "Ubuntu-22.04", "-e", "sudo", "service", "redis-server", "start"],
            capture_output=True,
            text=True,
            timeout=10
        )
        print(f"[Redis] {result.stdout}")
    except Exception as e:
        print(f"[错误] {e}")

def test_redis(ip):
    """测试Redis连接"""
    try:
        result = subprocess.run(
            ["wsl", "-d", "Ubuntu-22.04", "-e", "sudo", "redis-cli", "ping"],
            capture_output=True,
            text=True,
            timeout=5
        )
        return "PONG" in result.stdout
    except:
        return False

def update_config(ip):
    """更新配置文件中的IP"""
    config_file = "stock_monitor_redis.py"
    try:
        with open(config_file, "r", encoding="utf-8") as f:
            content = f.read()

        # 替换IP
        import re
        new_content = re.sub(
            r'REDIS_HOST = "[\d.]+"',
            f'REDIS_HOST = "{ip}"',
            content
        )

        with open(config_file, "w", encoding="utf-8") as f:
            f.write(new_content)
        print(f"[配置] 已更新Redis IP: {ip}")
    except Exception as e:
        print(f"[错误] 更新配置失败: {e}")

def main():
    print("=" * 50)
    print(" Redis监控启动器 ".center(40))
    print("=" * 50)
    print()

    # 获取WSL IP
    ip = get_wsl_ip()
    if not ip:
        print("[错误] 无法获取WSL IP")
        return

    print(f"[WSL] IP地址: {ip}")

    # 启动Redis
    start_redis()
    time.sleep(1)

    # 测试连接
    if test_redis(ip):
        print("[Redis] 服务运行正常")
    else:
        print("[警告] Redis可能未正常启动")

    # 更新配置
    update_config(ip)

    print()
    print("[准备] 启动监控程序...")
    print()

    # 启动监控
    import stock_monitor_redis
    monitor = stock_monitor_redis.StockMonitorWithRedis()
    monitor.run()

if __name__ == "__main__":
    main()
