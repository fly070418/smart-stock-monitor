#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
通知工具模块
提供统一的Server酱通知功能
"""

import requests
from datetime import datetime
from typing import Optional
from config_loader import get_config
from utils.logger import get_logger

logger = get_logger("Notification")


def send_notification(title: str, content: str, sendkey: Optional[str] = None) -> bool:
    """
    发送Server酱通知

    Args:
        title: 通知标题
        content: 通知内容
        sendkey: Server酱SendKey (可选，默认从配置读取)

    Returns:
        是否发送成功
    """
    try:
        # 从配置获取SendKey
        if sendkey is None:
            sendkey = get_config().get_sendkey()

        if not sendkey:
            logger.warning("Server酱SendKey未配置，跳过通知")
            return False

        url = f"https://sctapi.ftqq.com/{sendkey}.send"
        resp = requests.post(url, data={"title": title, "desp": content}, timeout=10)
        result = resp.json()

        if result.get("code") == 0:
            logger.info(f"通知已发送: {title}")
            return True
        else:
            logger.error(f"通知失败: {result}")

    except Exception as e:
        logger.error(f"通知异常: {e}")

    return False


def send_error_notification(error_msg: str, context: str = "") -> bool:
    """
    发送错误通知

    Args:
        error_msg: 错误信息
        context: 上下文信息

    Returns:
        是否发送成功
    """
    title = "❌ 系统错误通知"
    content = f"""
时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
{context}

错误信息:
{error_msg}
"""

    return send_notification(title, content)


def send_success_notification(message: str) -> bool:
    """
    发送成功通知

    Args:
        message: 成功消息

    Returns:
        是否发送成功
    """
    title = "✅ 任务执行成功"
    return send_notification(title, message)
