#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""检查监控状态"""

import requests
import datetime
import subprocess
import psutil
import os

def check_monitor():
    """检查监控状态"""

    lines = ["【监控状态检查】", ""]
    now = datetime.datetime.now()
    lines.append(f"时间: {now.strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append("")

    # 检查监控进程
    lines.append("【进程状态】")
    monitor_running = False
    for proc in psutil.process_iter(['name', 'cmdline']):
        try:
            cmdline = proc.info['cmdline']
            if cmdline and any('stock_monitor_redis' in str(cmd) for cmd in cmdline):
                monitor_running = True
                lines.append(f"监控脚本: 运行中 (PID: {proc.pid})")
                break
        except:
            pass
    if not monitor_running:
        lines.append("监控脚本: 未运行")
    lines.append("")

    # 检查Redis
    lines.append("【Redis状态】")
    try:
        result = subprocess.run(
            ["wsl", "-d", "Ubuntu-22.04", "-e", "sudo", "redis-cli", "ping"],
            capture_output=True,
            text=True,
            timeout=5,
            encoding='utf-8',
            errors='ignore'
        )
        if 'PONG' in result.stdout:
            lines.append("Redis服务: 运行中")
        else:
            lines.append("Redis服务: 未运行")
    except:
        lines.append("Redis服务: 无法连接")
    lines.append("")

    # 检查交易时间
    lines.append("【交易时间】")
    hour_min = now.hour * 100 + now.minute
    weekday = now.weekday()
    trading = weekday < 5 and (930 <= hour_min <= 1130 or 1300 <= hour_min <= 1500)
    lines.append(f"当前状态: {'交易中' if trading else '闭市'}")
    lines.append(f"星期: {'一二三四五六日'[weekday]}")
    lines.append(f"时间: {now.strftime('%H:%M')}")
    if trading:
        next_report = 600 - (int(now.timestamp()) % 600)
        lines.append(f"下次报告: {next_report}秒后")
    else:
        lines.append("下次报告: 交易时间开始后")
    lines.append("")

    # 快捷操作提示
    lines.append("【快捷操作】")
    lines.append("启动: pythonw stock_monitor_redis.py")
    lines.append("停止: taskkill /f /im pythonw.exe")
    lines.append("重启Redis: wsl -d Ubuntu-22.04 -e sudo service redis-server restart")

    return "\n".join(lines)

if __name__ == "__main__":
    status = check_monitor()
    print(status)
    print("\n是否发送到微信? (y/n): ", end="")
    # 自动发送
    SERVERCHAN_KEY = "SCT312720TSyFZFAeFffNqDoyTwXgLEDJB"
    url = f"https://sctapi.ftqq.com/{SERVERCHAN_KEY}.send"
    try:
        resp = requests.post(url, data={"title": "【监控状态】", "desp": status}, timeout=10)
        if resp.json().get("code") == 0:
            print("已发送到微信")
    except:
        pass
